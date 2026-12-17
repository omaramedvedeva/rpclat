import tempfile
import unittest
from pathlib import Path

import rpclat_probe as probe
import rpclat_store as store


def fake_fetch(head="0x2a", fail_urls=()):
    calls = []

    def fetch(url, payload, timeout=5.0):
        calls.append((url, payload["id"]))
        if url in fail_urls:
            raise probe.ProbeError("connection refused")
        return {"jsonrpc": "2.0", "id": payload["id"], "result": head}

    fetch.calls = calls
    return fetch


class LoadEndpointsTest(unittest.TestCase):
    def write(self, text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        handle.write(text)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_name_only_line_uses_url(self):
        path = self.write("# comment\nlocal\n")
        self.assertEqual(probe.load_endpoints(path), [("local", "local")])

    def test_name_and_url(self):
        path = self.write("eu http://localhost:8545\n")
        self.assertEqual(probe.load_endpoints(path)[0][0], "eu")

    def test_empty_file_rejected(self):
        with self.assertRaises(probe.ProbeError):
            probe.load_endpoints(self.write("\n\n"))


class PercentileTest(unittest.TestCase):
    def test_empty_is_zero(self):
        self.assertEqual(probe._percentile([], 0.95), 0.0)

    def test_nearest_rank(self):
        values = [1.0, 2.0, 3.0, 4.0, 100.0]
        self.assertEqual(probe._percentile(values, 0.95), 100.0)


class MeasureTest(unittest.TestCase):
    def test_counts_and_head(self):
        fetch = fake_fetch(head="0x2a")
        run = probe.measure(fetch, "local", samples=3)
        self.assertEqual(len(run["latencies_ms"]), 3)
        self.assertEqual(run["head"], 42)
        self.assertEqual([call[1] for call in fetch.calls], [1, 2, 3])

    def test_failures_recorded(self):
        fetch = fake_fetch(fail_urls=("dead",))
        run = probe.measure(fetch, "dead", samples=2)
        self.assertEqual(run["latencies_ms"], [])
        self.assertEqual(len(run["errors"]), 2)

    def test_summary_lag(self):
        run = {"samples": 2, "latencies_ms": [4.0, 6.0], "errors": [], "head": 40}
        summary = probe.summarize(run, reference_head=42)
        self.assertEqual(summary["lag"], 2)
        self.assertEqual(summary["p50_ms"], 5.0)
        self.assertEqual(summary["ok"], 2)


class StoreTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = store.connect(Path(tmp) / "runs.db")
            summary = {
                "ok": 2,
                "errors": 0,
                "min_ms": 1.0,
                "p50_ms": 2.0,
                "p95_ms": 3.0,
                "head": 10,
                "lag": 0,
            }
            store.record_run(
                conn,
                "2024-01-01T00:00:00+00:00",
                "local",
                summary,
                url="http://localhost:8545",
                samples=2,
            )
            rows = store.recent_runs(conn)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["endpoint"], "local")
            conn.close()


if __name__ == "__main__":
    unittest.main()
