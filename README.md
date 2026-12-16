![KernelScope CPU and memory charts for 48 synthetic measurements](overview.svg)

# KernelScope

[![Tests](https://github.com/prottete/kernelscope/actions/workflows/test.yml/badge.svg)](https://github.com/prottete/kernelscope/actions/workflows/test.yml)  ·  **Python 3.12+**  ·  [Project collection](https://github.com/prottete)

A short CPU spike and a long busy period can have the same peak. KernelScope reads Linux counters, identifies consecutive high samples and writes a portable HTML report with a chart for each metric.

## Replay the sample

Use Python 3.12+ on any platform. The fixture contains synthetic readings.

```sh
python kernelscope.py --replay capture.json --report my-report.html
python -m unittest -v
```

Open the generated HTML locally. Hover over a bar to inspect its value. The script prints a JSON array of findings to standard output.

| Series | Sample indices, inclusive | Peak | Result |
| --- | --- | --- | --- |
| CPU | 8–12 | 98% | High |
| CPU | 21 | 98% | Below the three-sample duration |
| CPU | 29–31 | 92% | Medium |
| Memory | 41–47 | 95% | High |

[Input](capture.json) · [Expected findings](findings.json) · [Example HTML source](example.html)

## Capture on Linux

```sh
python kernelscope.py --count 60 --interval 1 --limit 85 --duration 3 --save local.json --report local.html
```

No root access or background service is required. Choose fresh output filenames. A capture reads aggregate counters from `/proc/stat` and `/proc/meminfo`. The sampler stores CPU and memory percentages only. A replay uses sample indices, so keep the configured interval with your experiment notes.

## How to interpret the chart

- CPU is the change in busy ticks divided by the change in total ticks. The first eight counters include guest time already. Idle and I/O wait are excluded from busy time.
- Memory is 100 × (1 − MemAvailable / MemTotal). The report uses the nearest-rank 95th percentile.
- A run starts at or above the configured limit. Any lower sample ends it. A qualifying run with a peak of at least 95% gets high priority. An open run closes at the end of input.
- Counter regressions and stalled counters stop the capture. Linux I/O wait can decrease. Restart the sample if that happens.

An interval is a requested sleep, so scheduler delays affect elapsed time. In containers, procfs can expose host-wide values. Use these as observations for further investigation. No process attribution is attempted.

The output feeds [RelayCrew](https://github.com/prottete/relaycrew) or [Switchyard](https://github.com/prottete/switchyard-n8n). The series identifier is derived from the capture, so replaying the same data produces the same IDs.

## Design references

[btop](https://github.com/aristocratos/btop) inspired the paired resource views. See the [Linux procfs documentation](https://docs.kernel.org/filesystems/proc.html) for the underlying counters.
