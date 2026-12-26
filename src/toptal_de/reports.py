"""Preview report rows and stream full results to local CSVs."""

import argparse
import csv
from datetime import UTC, date, datetime
from pathlib import Path

from .database import warehouse_connection

REPORTS = Path("sql/reports")
OUTPUT = Path("data/reports")


def query(conn, number, as_of):
    path, = REPORTS.glob(f"{number:02}_*.sql")
    sql = path.read_text(encoding="utf-8")
    params = {"as_of": as_of} if "$as_of" in sql else {}
    return path.stem, conn.execute(sql, params)


def export(conn, number, as_of, output):
    name, result = query(conn, number, as_of)
    path = output / f"{name}.csv"
    columns = [field[0] for field in result.description]
    print(f"\n{name}")
    print(" | ".join(columns))
    count = 0
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        while rows := result.fetchmany(1000):
            for row in rows[:max(0, 5 - count)]:
                print(" | ".join(map(str, row)))
            writer.writerows(rows)
            count += len(rows)
    print(f"{count} rows exported to {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=int, choices=range(1, 7))
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(UTC).date())
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with warehouse_connection() as conn:
        print(f"UTC cutoff for reports 3 and 6: {args.as_of}")
        for number in [args.report] if args.report else range(1, 7):
            export(conn, number, args.as_of, OUTPUT)


if __name__ == "__main__":
    main()
