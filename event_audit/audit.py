import argparse
import json
import os
from pathlib import Path
import sys

from event_audit.input import Event, Expected, read_rows


DIRECTORY = Path(__file__).resolve().parent
DEFAULT_DSN = "postgresql://portfolio:portfolio@127.0.0.1:55432/portfolio"


def initialize(connection):
    connection.execute((DIRECTORY / "schema.sql").read_text(encoding="utf-8"))


def replace_run(connection, run_id, expected, observed):
    connection.execute(
        "INSERT INTO qa_runs VALUES (%s) ON CONFLICT (run_id) DO UPDATE SET run_id = EXCLUDED.run_id",
        (run_id,),
    )
    connection.execute("DELETE FROM qa_expected WHERE run_id = %s", (run_id,))
    connection.execute("DELETE FROM qa_events WHERE run_id = %s", (run_id,))
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO qa_expected VALUES (%s, %s, %s)",
            [(run_id, row.case_id, row.action) for row in expected],
        )
        cursor.executemany(
            "INSERT INTO qa_events VALUES (%s, %s, %s, %s)",
            [(run_id, row.event_id, row.case_id, row.action) for row in observed],
        )


def report(connection, run_id):
    if connection.execute("SELECT 1 FROM qa_runs WHERE run_id = %s", (run_id,)).fetchone() is None:
        raise ValueError(f"unknown run: {run_id}")
    rows = connection.execute(
        (DIRECTORY / "report.sql").read_text(encoding="utf-8"), {"run_id": run_id},
    ).fetchall()
    return [
        dict(case_id=case, expected_action=expected, observed_actions=observed, issues=issues)
        for case, expected, observed, issues in rows
    ]


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    load = commands.add_parser("load")
    show = commands.add_parser("report")
    for command in (load, show):
        command.add_argument("run_id")
    load.add_argument("expected", type=Path)
    load.add_argument("observed", type=Path)
    args = parser.parse_args()
    try:
        import psycopg
    except ModuleNotFoundError:
        parser.exit(1, 'Install psycopg[binary] first\n')
    try:
        if args.command in {"load", "report"} and (not args.run_id.strip() or "\0" in args.run_id):
            raise ValueError("run_id must be a non-empty string without NUL")
        if args.command == "load":
            expected = read_rows(args.expected, Expected, "case_id")
            observed = read_rows(args.observed, Event, "event_id")
        with psycopg.connect(os.environ.get("NGFW_DSN", DEFAULT_DSN), connect_timeout=5) as connection:
            if args.command == "init":
                initialize(connection)
            elif args.command == "load":
                replace_run(connection, args.run_id, expected, observed)
            else:
                rows = report(connection, args.run_id)
                print(json.dumps(rows, ensure_ascii=False, indent=2))
                return 2 if any(row["issues"] for row in rows) else 0
    except (OSError, ValueError, psycopg.Error) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
