import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from event_audit.audit import initialize, replace_run, report
from event_audit.input import Event, Expected, read_rows


DSN = os.getenv("NGFW_TEST_DSN")


class InputChecks(unittest.TestCase):
    def read(self, value, record=Expected, key="case_id"):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "data.jsonl"
            path.write_text(value, encoding="utf-8")
            return read_rows(path, record, key)

    def test_reads_json_lines(self):
        rows = self.read('\n{"event_id":"1","case_id":"tcp","action":"drop"}\n', Event, "event_id")
        self.assertEqual(rows, [Event("1", "tcp", "drop")])

    def test_rejects_duplicate_identifier(self):
        with self.assertRaisesRegex(ValueError, r":2: duplicate case_id"):
            self.read('{"case_id":"tcp","action":"drop"}\n{"case_id":"tcp","action":"allow"}')

    def test_rejects_invalid_action(self):
        with self.assertRaisesRegex(ValueError, r":1: action must"):
            self.read('{"case_id":"tcp","action":"unknown"}')

    def test_rejects_malformed_json(self):
        with self.assertRaisesRegex(ValueError, r":1:"):
            self.read('{"case_id":')

    def test_rejects_unexpected_fields(self):
        with self.assertRaisesRegex(ValueError, r":1:.*unexpected keyword"):
            self.read('{"case_id":"tcp","action":"drop","extra":"x"}')


@unittest.skipUnless(DSN, "set NGFW_TEST_DSN to run the PostgreSQL checks")
class DatabaseChecks(unittest.TestCase):
    def setUp(self):
        import psycopg
        from psycopg import sql

        self.connection = psycopg.connect(DSN, connect_timeout=5)
        self.addCleanup(self.connection.close)
        self.addCleanup(self.connection.rollback)
        schema = sql.Identifier(f"qa_{uuid4().hex}")
        self.connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        self.connection.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
        initialize(self.connection)

    def test_reports_all_issue_types(self):
        replace_run(
            self.connection, "suite",
            [Expected(case, "drop") for case in ("good", "wrong", "missing", "duplicate")],
            [
                Event("1", "good", "drop"), Event("2", "wrong", "allow"),
                Event("3", "duplicate", "drop"), Event("4", "duplicate", "allow"),
                Event("5", "extra", "allow"),
            ],
        )
        rows = {row["case_id"]: row["issues"] for row in report(self.connection, "suite")}
        self.assertEqual(rows, {
            "good": [], "wrong": ["wrong_action"], "missing": ["missing"],
            "duplicate": ["duplicate", "wrong_action"], "extra": ["unexpected"],
        })

    def test_reimport_replaces_one_run_without_affecting_others(self):
        expected = [Expected("tcp", "drop")]
        for run_id in ("repeat", "other", "repeat"):
            replace_run(self.connection, run_id, expected, [Event("1", "tcp", "drop")])
        self.assertEqual(report(self.connection, "repeat")[0]["observed_actions"], ["drop"])
        replace_run(self.connection, "repeat", expected, [])
        self.assertEqual(report(self.connection, "repeat")[0]["issues"], ["missing"])
        self.assertEqual(report(self.connection, "other")[0]["issues"], [])

    def test_unknown_run_is_error(self):
        with self.assertRaisesRegex(ValueError, "unknown run"):
            report(self.connection, "missing")
