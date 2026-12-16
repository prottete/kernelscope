import unittest

from kernelscope import counters, incidents, report, sample, validate

MEM = "MemTotal: 800 kB\nMemAvailable: 200 kB"


class CounterTests(unittest.TestCase):
    def test_guest_time_is_not_counted_twice(self):
        a = counters("cpu 0 0 0 0 0 0 0 0 0", MEM)
        b = counters("cpu 40 0 10 30 20 0 0 0 40", MEM)
        self.assertEqual(sample(a, b), {"cpu": 50, "memory": 75})

    def test_reset_rejected(self):
        data = counters("cpu 1 1 1 1 1 1 1 1", MEM)
        with self.assertRaises(ValueError):
            sample(data, data)

    def test_missing_available(self):
        with self.assertRaises(ValueError):
            counters("cpu 1 2 3 4 5 6 7 8", "MemTotal: 100 kB")

    def test_runs_and_final_window(self):
        rows = [{"cpu": x, "memory": 5} for x in [95, 0, 85, 85, 85, 2, 90, 95, 99]]
        self.assertEqual([r["severity"] for r in incidents(rows)], ["medium", "high"])

    def test_replay_validation(self):
        for value in (True, -1, float("nan"), 100.1, "80"):
            with self.assertRaises(ValueError):
                validate([{"cpu": value, "memory": 0}])

    def test_nearest_rank(self):
        html = report([{"cpu": i, "memory": 0} for i in range(1, 21)], 85)
        self.assertIn("p95 19%", html)
