"""Exercise both the local policy and the metadata-only PR close path."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pr_scope


class ScopeTest(unittest.TestCase):
    def test_allowed(self):
        for paths in [
            ["scripts/gufo/start.sh"],
            ["scripts/paoai/entrypoint.sh", "scripts/paoai/single.sh"],
            ["scripts/common/score_kld.py"],
            ["scripts/common/benchmark.py", "scripts/libosmos/speed.py"],
        ]:
            self.assertIsNone(pr_scope.check([(p, "modified") for p in paths]))

    def test_rejected(self):
        for paths in [
            [],
            ["results/run.json"],
            ["data/quality.jsonl"],
            ["README.md"],
            ["scripts/loom/archive/ciru-v6.0/start.sh"],
            ["scripts/common/env.sh"],
            ["scripts/gufo/start.sh", "scripts/paoai/start.sh"],
            ["scripts/mbufo/start.sh"],
            ["scripts/mbufo/archive/0.48.0/start.sh"],
            ["scripts/loom/start.sh", "scripts/loom/bench.py"],
            ["scripts/loom/bench.py", "scripts/libosmos/speed.py"],
            ["scripts/gufo/start.sh", "results/gufo/run.json"],
            ["scripts/gufo/start.sh\nresults/x"],
        ]:
            self.assertIsNotNone(pr_scope.check([(p, "modified") for p in paths]))
        for status in ("added", "removed", "renamed", "deleted"):
            self.assertIsNotNone(pr_scope.check([("scripts/gufo/start.sh", status)]))

    def test_close_only_current_invalid_pr(self):
        with tempfile.TemporaryDirectory() as d:
            event = Path(d) / "event"
            event.write_text(
                '{"number":7,"pull_request":{"head":{"sha":"a"},"base":{"sha":"b"}}}'
            )
            with patch.dict(
                os.environ,
                GITHUB_EVENT_PATH=str(event),
                GITHUB_REPOSITORY="sample/test",
            ):
                for path, sha in (
                    ("results/x", "a"),
                    ("scripts/gufo/start.sh", "a"),
                    ("results/x", "new"),
                ):
                    replies = [
                        f'[[{{"filename":"{path}","status":"modified"}}]]',
                        '{"state":"open","head":{"sha":"'
                        + sha
                        + '"},"base":{"sha":"b"},"changed_files":1}',
                        "{}",
                    ]
                    with patch("subprocess.check_output", side_effect=replies) as api:
                        if sha == "new":
                            with self.assertRaises(SystemExit):
                                pr_scope.remote()
                        else:
                            pr_scope.remote()
                        self.assertEqual(
                            api.call_count,
                            3 if sha == "a" and path == "results/x" else 2,
                        )
                        if api.call_count == 3:
                            self.assertEqual(
                                api.call_args.args[0][-3:],
                                ["repos/sample/test/pulls/7", "-f", "state=closed"],
                            )
