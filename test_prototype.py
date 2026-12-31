import unittest

from prototype import select, spans


def batch(rate, *events):
    return {
        "fps": rate,
        "offset": 0,
        "plays": [
            {
                "event": t,
                "start": t - 3,
                "end": t + 2,
                "kind": kind,
                "confidence": "medium",
            }
            for t, kind in events
        ],
    }


class ClipTests(unittest.TestCase):
    def test_corroboration(self):
        rows = [
            batch(3, (10, "highlight"), (10.5, "highlight")),
            batch(6, (11, "highlight"), (11, "lowlight")),
        ]
        plays = select(rows, 0, 30)
        self.assertEqual(len(plays), 2)
        self.assertEqual(plays[0]["rates"], [6, 3])
        self.assertTrue(plays[0]["selected"])
        self.assertFalse(plays[1]["selected"])

    def test_bounds(self):
        plays = select(
            [batch(6, (1, "highlight"), (29.9, "lowlight"), (30, "highlight"))], 0, 30
        )
        self.assertEqual(len(plays), 2)
        self.assertEqual(plays[0]["start"], 0)
        self.assertEqual(plays[1]["end"], 32)

    def test_one_vote_per_rate(self):
        plays = select([batch(3, (4, "highlight"), (4.5, "highlight"))], 0, 30)
        self.assertFalse(plays[0]["selected"])

    def test_merge(self):
        events = [(4, "highlight"), (10, "highlight"), (20, "lowlight")]
        plays = select([batch(f, *events) for f in (1, 3)], 0, 30)
        self.assertEqual(spans(plays, "highlight"), [[0, 14.5]])
        self.assertEqual(spans(plays, "lowlight"), [[16, 24.5]])


class FullSetTests(unittest.TestCase):
    def test_keep_approved_and_require_verification(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import full

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(full, "base", Path(tmp)),
            patch.object(full, "end", 1200),
            patch.object(full, "bench_start", 0),
            patch.object(full, "bench_end", 390),
        ):
            original = batch(3, (120, "highlight"))["plays"][0]
            original["selected"] = True
            (Path(tmp) / "analysis.json").write_text(json.dumps({"plays": [original]}))
            proposals = batch(
                3, (420, "highlight"), (502, "lowlight"), (600, "highlight")
            )["plays"]
            checked = batch(
                6, (421, "highlight"), (502, "lowlight"), (650, "highlight")
            )["plays"]
            checked[1]["confidence"] = "low"
            result = full.combine(proposals, checked)
            self.assertEqual([p["event"] for p in result], [120, 421])
            self.assertEqual(result[1]["start"], 416)
