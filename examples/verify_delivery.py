"""Check a handoff against a separately approved, synthetic dispatch record."""
import argparse
import csv
import io
import json
from pathlib import Path
import re
from typing import NamedTuple, Optional


HERE = Path(__file__).resolve().parent
HEADER = ("sku", "units", "unit_price", "note", "note")
NO_READING = r"\N"


class Hold(ValueError):
    """The received data cannot be released as submitted."""


class Row(NamedTuple):
    sku: str
    units: int
    unit_price: str
    dispatch_note: Optional[str]
    arrival_note: Optional[str]

    @property
    def amount(self):
        whole, fraction = self.unit_price.split(".")
        return self.units * (1000 * int(whole) + int(fraction))


def read_rows(stream):
    """Keep repeated columns and repeated identifiers in positional order."""
    reader = csv.reader(stream, strict=True)
    rows = []
    try:
        if tuple(next(reader, ())) != HEADER:
            raise Hold("header does not match the agreed column sequence")
        while True:
            start = reader.line_num + 1
            fields = next(reader, None)
            if fields is None:
                break
            span = str(start) if start == reader.line_num else f"{start}-{reader.line_num}"
            where = f"R{len(rows) + 1} (physical lines {span})"
            if len(fields) != len(HEADER):
                raise Hold(f"{where}: expected 5 cells, received {len(fields)}")
            sku, units, price, sent, received = fields
            if not re.fullmatch(r"[0-9]+", sku):
                raise Hold(f"{where}: invalid sku")
            if not re.fullmatch(r"[1-9][0-9]{0,5}", units):
                raise Hold(f"{where}: invalid units")
            if not re.fullmatch(r"(?:0|[1-9][0-9]{0,8})\.[0-9]{3}", price):
                raise Hold(f"{where}: invalid unit_price")
            rows.append(Row(sku, int(units), price,
                            None if sent == NO_READING else sent,
                            None if received == NO_READING else received))
    except csv.Error as exc:
        raise Hold(f"CSV error near physical line {reader.line_num}: {exc}") from exc
    return rows


def rewrite(rows):
    """Serialize accepted field values. Quoting may change."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(HEADER)
    for row in rows:
        writer.writerow([NO_READING if value is None else value for value in row])
    return buffer.getvalue()


def compare(rows, reference):
    """Report differences without copying note contents into the report."""
    expected = [Row(**record) for record in reference["records"]]
    problems = []
    if tuple(reference["header"]) != HEADER:
        problems.append("reference uses another column sequence")
    if len(rows) != len(expected):
        problems.append(f"expected {len(expected)} records, received {len(rows)}")
    for index, (actual, target) in enumerate(zip(rows, expected), start=1):
        for name, value, wanted in zip(Row._fields, actual, target):
            if value != wanted:
                problems.append(f"R{index}: {name} differs")
    units = sum(row.units for row in rows)
    amount = sum(row.amount for row in rows)
    if units != reference["units"]:
        problems.append("unit total differs")
    if amount != reference["total_thousandths"]:
        problems.append("amount differs")
    if read_rows(io.StringIO(rewrite(rows), newline="")) != rows:
        problems.append("CSV rewrite changed the records")
    return {
        "decision": "HOLD" if problems else "RELEASE",
        "records": len(rows),
        "units": units,
        "total_thousandths": amount,
        "total": f"{amount // 1000}.{amount % 1000:03d}",
        "issues": problems,
    }


def verify(path):
    try:
        with Path(path).open("r", encoding="utf-8", newline="") as stream:
            rows = read_rows(stream)
        reference = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
        return compare(rows, reference)
    except Hold as exc:
        return {"decision": "HOLD", "issues": [str(exc)]}
    except UnicodeDecodeError:
        return {"decision": "HOLD", "issues": ["input must be UTF-8"]}
    except (OSError, KeyError, TypeError, ValueError):
        return {"decision": "HOLD", "issues": ["cannot read input or approved reference"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=HERE / "delivery.csv")
    report = verify(parser.parse_args().csv)
    print(json.dumps(report, indent=2))
    return 0 if report["decision"] == "RELEASE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
