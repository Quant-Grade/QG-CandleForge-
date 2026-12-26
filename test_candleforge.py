import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from candleforge import HERE, MINUTE, load, audit, backfill, minute
from build_demo import frames, START, SCOPE, SYMBOL


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.book = load(HERE / "sample/observed.csv")
        self.supply = load(HERE / "sample/recovery.csv")

    def test_internal_and_shared_gaps(self):
        r = audit(self.book, *SCOPE)
        self.assertEqual((r["total"], r["present"], r["missing"]), (48, 41, 7))
        offsets = [(v, (a-START)//MINUTE, (b-START)//MINUTE) for v, a, b in r["gaps"]]
        self.assertEqual(offsets, [("North",4,7), ("North",16,17), ("South",5,6), ("South",11,13)])

    def test_entire_feed_missing_and_half_open_end(self):
        end = START + 4 * MINUTE
        r = audit(self.book, ["North","West"], SYMBOL, START, end)
        self.assertEqual(r["gaps"], [("West", START, end)])
        self.assertEqual(r["present"], 4)

    def test_leading_and_trailing_holes(self):
        a, b = START - MINUTE, START + 25 * MINUTE
        gaps = audit(self.book, ["North"], SYMBOL, a, b)["gaps"]
        self.assertEqual(gaps[0], ("North", a, START))
        self.assertEqual(gaps[-1], ("North", b - MINUTE, b))

    def test_conflicts_and_repeats_stay_distinct(self):
        r = audit(self.book, *SCOPE)
        self.assertEqual(r["repeats"], 1)
        self.assertEqual(len(r["conflicts"]), 1)
        versions = r["conflicts"]["South", SYMBOL, START+18*MINUTE]
        self.assertEqual([int(row[3]) for row in versions], [126,123])

    def test_backfill_preserves_original_and_conflicts(self):
        repaired = backfill(self.book, self.supply, *SCOPE)
        self.assertEqual(audit(self.book, *SCOPE)["missing"], 7)
        self.assertEqual(audit(repaired, *SCOPE)["missing"], 0)
        self.assertEqual(audit(repaired, *SCOPE)["conflicts"], audit(self.book, *SCOPE)["conflicts"])
        self.assertEqual(backfill(repaired, self.supply, *SCOPE), repaired)

    def test_incomplete_supply(self):
        self.supply.pop(("North", SYMBOL, START+5*MINUTE))
        repaired = backfill(self.book, self.supply, *SCOPE)
        self.assertEqual(audit(repaired, *SCOPE)["gaps"], [("North", START+5*MINUTE, START+6*MINUTE)])

    def test_another_symbol_cannot_fill_a_hole(self):
        data = backfill(self.book, self.supply, ["North"], "OTHER", START, START+MINUTE)
        self.assertEqual(audit(data, ["North"], "OTHER", START, START+MINUTE)["missing"], 1)

    def test_offsets(self):
        self.assertEqual(minute("2026-01-01T10:00+01:00"), START)
        for invalid in ["2026-01-01T09:00", "2026-01-01T09:00:01Z"]:
            with self.assertRaises(ValueError):
                minute(invalid)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            audit({}, ["A","A"], SYMBOL, START, START+MINUTE)
        with self.assertRaises(ValueError):
            audit({}, ["A"], SYMBOL, START, START)
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / "invalid.csv"
            for price in ["NaN", "Infinity", "-1", "128"]:
                sample.write_text("venue,symbol,time,open,high,low,close,volume\n"
                                  f"North,X,2026-01-01T09:00Z,123,127,121,{price},36\n")
                with self.assertRaises(ValueError):
                    load(sample)

    def test_walkthrough_matches_engine(self):
        states = frames()
        self.assertEqual([s["missing"] for s in states], [7, 4, 3, 2, 0, 0])
        self.assertEqual(states[-1]["charts"], states[-2]["charts"])
        for state in states:
            for svg in state["charts"]:
                ElementTree.fromstring(svg)


if __name__ == "__main__":
    unittest.main()
