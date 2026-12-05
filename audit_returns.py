"""Audit reported simple returns against a panel of adjusted closing prices."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext


REQUIRED_COLUMNS = {"asset", "date", "adjusted_close", "reported_return"}
DEFAULT_TOLERANCE = Decimal("0.0001")


@dataclass(frozen=True)
class Observation:
    line: int
    close: Decimal | None
    reported: Decimal | None
    reported_is_invalid: bool


def parse_decimal(value):
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def add_issue(issues, kind, line, asset, day, **details):
    issues.append({"kind": kind, "line": line, "asset": asset, "date": day, **details})


def read_observations(file, issues):
    reader = csv.DictReader(file, strict=True)
    headers = reader.fieldnames or []
    if len(headers) != len(set(headers)):
        raise ValueError("CSV contains duplicate column names")
    missing = REQUIRED_COLUMNS.difference(headers)
    if missing:
        raise ValueError(f"missing CSV columns: {', '.join(sorted(missing))}")

    assets = defaultdict(lambda: defaultdict(list))
    for row in reader:
        line = reader.line_num
        asset = (row.get("asset") or "").strip()
        day_text = (row.get("date") or "").strip()
        try:
            day = date.fromisoformat(day_text)
            if day.isoformat() != day_text:
                raise ValueError
        except ValueError:
            add_issue(issues, "invalid_date", line, asset, day_text)
            continue
        if not asset:
            add_issue(issues, "missing_asset", line, asset, day_text)
            continue

        if None in row or any(row[key] is None for key in REQUIRED_COLUMNS):
            add_issue(issues, "invalid_column_count", line, asset, day_text)
            assets[asset][day].append(Observation(line, None, None, False))
            continue

        close = parse_decimal(row["adjusted_close"].strip())
        if close is None or close <= 0:
            add_issue(issues, "invalid_adjusted_close", line, asset, day_text)
            close = None

        reported_text = row["reported_return"].strip()
        reported = parse_decimal(reported_text) if reported_text else None
        reported_is_invalid = bool(reported_text) and reported is None
        if reported_is_invalid:
            add_issue(issues, "invalid_reported_return", line, asset, day_text)
        assets[asset][day].append(Observation(line, close, reported, reported_is_invalid))
    return assets


def audit(file, tolerance):
    issues = []
    assets = read_observations(file, issues)
    comparisons = 0
    with localcontext() as context:
        context.prec = 40
        for asset, daily in sorted(assets.items()):
            previous_close = None
            for day, matches in sorted(daily.items()):
                day_text = day.isoformat()
                if len(matches) > 1:
                    add_issue(issues, "duplicate_asset_date", matches[0].line, asset,
                              day_text, lines=[match.line for match in matches])
                    previous_close = None
                    continue

                observation = matches[0]
                close = observation.close
                if close is not None and previous_close is not None:
                    if observation.reported is not None:
                        comparisons += 1
                        expected = close / previous_close - 1
                        error = abs(observation.reported - expected)
                        if error > tolerance:
                            add_issue(issues, "return_mismatch", observation.line, asset,
                                      day_text, expected=str(expected),
                                      reported=str(observation.reported),
                                      absolute_error=str(error))
                    elif not observation.reported_is_invalid:
                        add_issue(issues, "missing_reported_return", observation.line,
                                  asset, day_text)
                previous_close = close

    issues.sort(key=lambda issue: (issue["line"], issue["kind"]))
    return {"assets": len(assets), "comparisons": comparisons,
            "tolerance": str(tolerance), "issues": issues}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", help="input CSV (UTF-8)")
    parser.add_argument("--tolerance", default=str(DEFAULT_TOLERANCE),
                        help="absolute error allowed in decimal return units (default: 0.0001)")
    args = parser.parse_args(argv)
    tolerance = parse_decimal(args.tolerance)
    if tolerance is None or tolerance < 0:
        parser.error("--tolerance must be a finite nonnegative decimal")

    try:
        with open(args.csv_file, newline="", encoding="utf-8-sig") as file:
            result = audit(file, tolerance)
    except (OSError, UnicodeError, csv.Error, ValueError, ArithmeticError) as error:
        print(f"Input could not be audited: {error}", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
    return int(bool(result["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
