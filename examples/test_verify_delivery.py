"""Offline checks for the four example deliveries and the complete note permutation set."""
from collections import Counter
from io import StringIO
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verify_delivery import HEADER, Hold, Row, compare, read_rows, rewrite, verify


HERE = Path(__file__).resolve().parent
PREFIX = ",".join(HEADER) + "\n"


def parse(text):
    return read_rows(StringIO(text, newline=""))


class HandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
        with (HERE / "delivery.csv").open(encoding="utf-8", newline="") as stream:
            cls.rows = read_rows(stream)

    def test_expected_values_are_independent_of_the_reader(self):
        self.assertEqual(self.rows, [
            Row("0007", 2, "0.125", 'Gate 4,\nask for "Lin"', ""),
            Row("0007", 2, "0.125", None, "Hold upright"),
            Row("007", 1, "1.230", "", None),
            Row("0007", 1, "0.010", "North", "E2"),
        ])
        self.assertEqual([row.amount for row in self.rows], [250, 250, 1230, 10])

    def test_changed_quoting_is_harmless(self):
        for name in ("delivery.csv", "requoted.csv"):
            with self.subTest(name=name):
                self.assertEqual(verify(HERE / name), {
                    "decision": "RELEASE", "records": 4, "units": 6,
                    "total_thousandths": 1740, "total": "1.740", "issues": [],
                })

    def test_short_row_has_no_invented_fifth_field(self):
        result = verify(HERE / "short.csv")
        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(result["issues"], ["R1 (physical lines 2-3): expected 5 cells, received 4"])

    def test_balanced_swap_has_two_location_specific_failures(self):
        result = verify(HERE / "swapped.csv")
        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(result["total"], "1.740")
        self.assertEqual(result["issues"], ["R1: arrival_note differs", "R2: arrival_note differs"])

    def test_every_arrival_permutation_keeps_all_marginals(self):
        original = tuple(row.arrival_note for row in self.rows)
        decisions = Counter()
        for assignment in permutations(original):
            modified = [row._replace(arrival_note=note) for row, note in zip(self.rows, assignment)]
            checked = parse(rewrite(modified))
            for before, after in zip(zip(*self.rows), zip(*checked)):
                self.assertEqual(Counter(before), Counter(after))
            result = compare(checked, self.reference)
            self.assertEqual((result["units"], result["total_thousandths"]), (6, 1740))
            self.assertEqual(result["decision"], "RELEASE" if assignment == original else "HOLD")
            decisions[result["decision"]] += 1
        self.assertEqual(decisions, Counter(RELEASE=1, HOLD=23))

    def test_empty_null_and_space_are_distinct(self):
        rows = parse(PREFIX + '1,1,0.010,"",\\N\n1,1,0.010, ,\n')
        self.assertEqual([row[3:] for row in rows], [("", None), (" ", "")])
        self.assertEqual(parse(rewrite(rows)), rows)

    def test_notes_with_mixed_line_endings_round_trip(self):
        rows = [Row("007", 1, "0.010", 'a\r\n"b",c', "d\re\nf")]
        self.assertEqual(parse(rewrite(rows)), rows)

    def test_header_must_be_the_exact_sequence(self):
        for header in ("", "sku,units,unit_price,note", "\ufeff" + PREFIX,
                       "sku,price,units,note,note", PREFIX.rstrip() + ",note"):
            with self.subTest(header=header), self.assertRaises(Hold):
                parse(header)

    def test_reject_malformed_records(self):
        for record in ("\n", "1,1,0.000,,,\n", '1,1,0.000,"unfinished', '1,1,0.000,"a"x,b'):
            with self.subTest(record=record), self.assertRaises(Hold):
                parse(PREFIX + record)

    def test_numeric_fields_cannot_be_normalized_silently(self):
        for field, bad_values in [
            (0, ["", " 7", "+7", "７", "7.0"]),
            (1, ["", "0", "01", "-1", "1.0", "1000000", "２"]),
            (2, ["", "0", "1.23", "0.9999", "00.123", "1e-3", "NaN", "1000000000.000"]),
        ]:
            for value in bad_values:
                cells = ["007", "1", "1.230", "", ""]
                cells[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(Hold):
                    parse(PREFIX + ",".join(cells))

    def test_large_integer_product_keeps_all_digits(self):
        row = parse(PREFIX + "0,999999,999999999.999,,")[0]
        self.assertEqual(row.amount, 999_998_999_999_000_001)

    def test_count_order_and_product_identity_matter(self):
        changes = [
            self.rows[:-1],
            self.rows + self.rows[:1],
            [self.rows[1], self.rows[0], *self.rows[2:]],
            [self.rows[0]._replace(sku="007"), *self.rows[1:]],
            [self.rows[0]._replace(arrival_note=None), *self.rows[1:]],
        ]
        for changed in changes:
            self.assertEqual(compare(changed, self.reference)["decision"], "HOLD")

    def test_reference_totals_are_checked(self):
        for change in ({"units": 7}, {"total_thousandths": 1741}):
            result = compare(self.rows, dict(self.reference, **change))
            self.assertEqual(result["decision"], "HOLD")

    def test_missing_or_non_utf8_input_fails_closed(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.csv"
            self.assertEqual(verify(path)["decision"], "HOLD")
            path.write_bytes(b"\xff")
            self.assertEqual(verify(path)["decision"], "HOLD")


if __name__ == "__main__":
    unittest.main()
