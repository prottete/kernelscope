"""A read-only Linux sampler with a deterministic replay mode."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time


def counters(stat, meminfo):
    """Return non-guest CPU counters and memory in KiB."""
    fields = stat.splitlines()[0].split() if stat else []
    if len(fields) < 9 or fields[0] != "cpu":
        raise ValueError("Expected an aggregate cpu line with eight counters")
    ticks = [int(value) for value in fields[1:9]]
    memory = {}
    for line in meminfo.splitlines():
        if line.startswith(("MemTotal:", "MemAvailable:")):
            key, value, units = line.split()
            if units != "kB":
                raise ValueError("Expected kB memory counters")
            memory[key[:-1]] = int(value)
    total, available = memory.get("MemTotal", 0), memory.get("MemAvailable", -1)
    if min(ticks) < 0 or total <= 0 or not 0 <= available <= total:
        raise ValueError("Missing or invalid counters")
    return ticks, 100 * (total - available) / total


def sample(before, after):
    current, memory = after
    delta = [b - a for a, b in zip(before[0], current, strict=True)]
    elapsed = sum(delta)
    if min(delta) < 0 or elapsed <= 0:
        raise ValueError("Counters reset or stalled. Start a new capture.")
    busy = elapsed - delta[3] - delta[4]  # idle and I/O wait
    return {"cpu": round(100 * busy / elapsed, 2), "memory": round(memory, 2)}


def capture(count, interval, root=Path("/proc")):
    def read():
        return counters((root / "stat").read_text(), (root / "meminfo").read_text())

    previous = read()
    for _ in range(count):
        time.sleep(interval)
        current = read()
        yield sample(previous, current)
        previous = current


def validate(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 3600:
        raise ValueError("Expected between 1 and 3600 measurements")
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"cpu", "memory"}:
            raise ValueError("Each measurement needs cpu and memory")
        if any(type(v) not in (int, float) or not 0 <= v <= 100 for v in row.values()):
            raise ValueError("Measurements must be percentages")
    return rows


def incidents(rows, limit=85, duration=3, series="demo"):
    """Emit one finding per sustained run, including a run ending at EOF."""
    validate(rows)
    if not 0 < limit <= 100 or duration < 1:
        raise ValueError("Invalid limit or duration")
    result = []
    for key in ("cpu", "memory"):
        start = None
        for i in range(len(rows) + 1):
            if i < len(rows) and rows[i][key] >= limit:
                if start is None:
                    start = i
            elif start is not None:
                if i - start >= duration:
                    peak = max(r[key] for r in rows[start:i])
                    result.append({
                        "id": f"{series}-{key}-{start}",
                        "source": "kernelscope",
                        "severity": "high" if peak >= 95 else "medium",
                        "summary": f"{key.upper()} above or at {limit:g}% for {i-start} samples. Peak {peak:g}%.",
                    })
                start = None
    return result


def report(rows, limit):
    """A portable, self-contained chart with an accessible text summary."""
    validate(rows)
    out = ['<!doctype html><html lang="en"><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<title>KernelScope • Capture</title><style>body{background:#101923;color:#e4f2ff;',
           'font:16px system-ui;margin:6vw auto;width:min(920px,90%)}svg{width:100%;',
           'background:#152536;border-radius:14px}p{color:#bed1e0}</style>',
           '<h1>KernelScope / Capture</h1>',
           f'<p>{len(rows)} samples · Dashed threshold at {limit:g}% · Scale 0–100%</p>']
    for key, color in (("cpu", "#65e0c4"), ("memory", "#b2a0ff")):
        values = [row[key] for row in rows]
        percentile = sorted(values)[math.ceil(0.95 * len(values)) - 1]
        out.append(f'<h2>{key.upper()}</h2><p>Peak {max(values):g}% · p95 {percentile:g}%</p>')
        out.append(f'<svg viewBox="0 0 900 210" role="img" aria-label="{key} by sample index">')
        out.append(f'<path d="M10 {200-1.9*limit}h880" stroke="#ffd492" stroke-dasharray="6 6"/>')
        step = 880 / len(values)
        for i, v in enumerate(values):
            out.append(f'<rect x="{10+i*step}" y="{200-1.9*v}" width="{step*.88}" '
                       f'height="{1.9*v}" fill="{color}"><title>#{i} · {v:g}%</title></rect>')
        out.append('</svg>')
    return "\n".join(out) + "</html>\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="read a saved JSON array instead of /proc")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--interval", type=float, default=1)
    parser.add_argument("--limit", type=float, default=85)
    parser.add_argument("--duration", type=int, default=3, help="consecutive samples")
    parser.add_argument("--save", type=Path, help="new capture file")
    parser.add_argument("--report", type=Path, help="new HTML report")
    args = parser.parse_args()
    if not (1 <= args.count <= 3600 and .05 <= args.interval <= 60):
        parser.error("Use 1–3600 samples at 0.05–60 seconds")
    try:
        if args.replay:
            rows = validate(json.loads(args.replay.read_text(encoding="utf-8")))
        else:
            rows = list(capture(args.count, args.interval))
        content = json.dumps(rows, sort_keys=True, indent=2)
        series = hashlib.sha256(content.encode()).hexdigest()[:16]
        findings = incidents(rows, args.limit, args.duration, series)
        for path, data in [(args.save, content), (args.report, report(rows, args.limit))]:
            if path:
                with path.open("x", encoding="utf-8") as output:
                    output.write(data)
        print(json.dumps(findings, indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
