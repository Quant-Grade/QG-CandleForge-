"""Audit one-minute OHLCV coverage. All operations are local and read-only."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

MINUTE = timedelta(minutes=1)
HERE = Path(__file__).resolve().parent
FIELDS = "venue symbol time open high low close volume".split()


def minute(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None or t.second or t.microsecond:
        raise ValueError("expected an offset-aware minute boundary")
    return t.astimezone(timezone.utc)


def load(path):
    book = defaultdict(list)
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError("expected columns " + ",".join(FIELDS))
        for row in reader:
            try:
                if None in row or not all(v and v.strip() for v in row.values()):
                    raise ValueError("missing or extra field")
                key = row["venue"].strip(), row["symbol"].strip(), minute(row["time"])
                values = tuple(Decimal(row[k]) for k in FIELDS[3:])
                if not all(x.is_finite() for x in values):
                    raise ValueError("non-finite number")
                o, h, low, c, v = values
                if not 0 < low <= min(o, c) <= max(o, c) <= h or v < 0:
                    raise ValueError("invalid price bounds or negative volume")
                book[key].append(values)
            except (ValueError, InvalidOperation, OverflowError) as e:
                raise ValueError(f"{path} line {reader.line_num}: {e}") from e
    return dict(book)


def audit(book, venues, symbol, start, end):
    """Check each requested feed independently, even when a whole feed is absent."""
    if not venues or len(set(venues)) != len(venues) or end <= start:
        raise ValueError("use distinct venues and a positive time window")
    gaps, conflicts, repeats = [], {}, 0
    for venue in venues:
        first = None
        t = start
        while t < end:
            key = venue, symbol, t
            rows = book.get(key, ())
            if not rows:
                if first is None:
                    first = t
            else:
                if first is not None:
                    gaps.append((venue, first, t))
                    first = None
                variants = list(dict.fromkeys(rows))
                repeats += len(rows) - len(variants)
                if len(variants) > 1:
                    conflicts[key] = variants
            t += MINUTE
        if first is not None:
            gaps.append((venue, first, end))
    total = len(venues) * ((end - start) // MINUTE)
    missing = sum((b - a) // MINUTE for _, a, b in gaps)
    return dict(total=total, present=total - missing, missing=missing, gaps=gaps,
                conflicts=conflicts, repeats=repeats)


def backfill(book, supply, venues, symbol, start, end):
    """Only look up absent keys. Existing rows and input files remain unchanged."""
    result = dict(book)
    for venue, a, b in audit(book, venues, symbol, start, end)["gaps"]:
        while a < b:
            key = venue, symbol, a
            if key in supply:
                result[key] = list(supply[key])
            a += MINUTE
    return result


def report(title, summary):
    print(f"{title} | {summary['present']}/{summary['total']} present | "
          f"ranges {len(summary['gaps'])} | conflicts {len(summary['conflicts'])} | "
          f"repeats {summary['repeats']}")
    for venue, a, b in summary["gaps"]:
        print(f"  {venue} [{a.isoformat()}, {b.isoformat()})")
    for (venue, symbol, t), variants in summary["conflicts"].items():
        print(f"  Check {venue} {symbol} {t.isoformat()}  {len(variants)} versions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path)
    parser.add_argument("--supply", type=Path)
    parser.add_argument("--venues", nargs="+")
    parser.add_argument("--symbol")
    parser.add_argument("--start", type=minute)
    parser.add_argument("--end", type=minute)
    args = parser.parse_args()
    if args.csv is None:
        if any(vars(args).values()):
            parser.error("pass the observed CSV before custom settings")
        args.csv = HERE / "sample/observed.csv"
        args.supply = HERE / "sample/recovery.csv"
        args.venues, args.symbol = ["North", "South"], "DEMO-USD"
        args.start, args.end = minute("2026-01-01T09:00Z"), minute("2026-01-01T09:24Z")
    if not all((args.venues, args.symbol, args.start, args.end)):
        parser.error("custom CSV needs --venues, --symbol, --start and --end")
    scope = args.venues, args.symbol, args.start, args.end
    try:
        book = load(args.csv)
        report("Original", audit(book, *scope))
        if args.supply:
            supply = load(args.supply)
            for label in ("After repair", "Repeat"):
                book = backfill(book, supply, *scope)
                report(label, audit(book, *scope))
    except (ValueError, OSError, csv.Error) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
