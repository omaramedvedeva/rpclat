import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import rpclat_cli as cli
import rpclat_probe as probe


def fetch(url, payload, timeout=5.0):
    if url == "dead":
        raise probe.ProbeError("connection refused")
    return {"jsonrpc": "2.0", "id": payload["id"], "result": "0x64"}


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.endpoints = self.root / "endpoints.txt"
        self.endpoints.write_text(
            "local http://localhost:8545\ndead\n", encoding="utf-8"
        )

    def run_cli(self, *extra):
        argv = [str(self.endpoints), "--db", str(self.root / "runs.db")] + list(extra)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(argv, fetch=fetch)
        return code, out.getvalue()

    def test_table_run_exits_one_on_total_failure(self):
        code, out = self.run_cli("--samples", "2")
        self.assertEqual(code, 1)
        self.assertIn("local", out)
        self.assertIn("100", out)

    def test_json_output(self):
        code, out = self.run_cli("--samples", "1", "--json")
        payload = json.loads(out)
        self.assertEqual(payload["local"]["ok"], 1)

    def test_bad_sample_count(self):
        code, _ = self.run_cli("--samples", "0")
        self.assertEqual(code, 2)

    def test_history_after_run(self):
        self.run_cli("--samples", "1")
        code, out = self.run_cli("--history")
        self.assertEqual(code, 0)
        self.assertIn("p50=", out)


if __name__ == "__main__":
    unittest.main()
