"""Guard tests for ARA 517 backend.

Pure helpers are extracted via AST so the suite runs without DuckDB,
FastAPI or ReportLab installed. Structural checks pin the upload cap,
format allowlist, local-only CORS and read-only SQL templates.
"""
import ast
import unittest
from datetime import datetime
from pathlib import Path

import pandas as pd

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
SOURCE = MAIN.read_text(encoding="utf-8")


def load_helpers(*names):
    tree = ast.parse(SOURCE)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(nodes) == len(names), names
    ns = {"pd": pd, "datetime": datetime, "Any": object}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(MAIN), "exec"), ns)
    return [ns[n] for n in names]


qident, sql_literal, clean_frame, json_safe = load_helpers(
    "qident", "sql_literal", "clean_frame", "json_safe"
)


class SqlEscapingTests(unittest.TestCase):
    def test_identifier_quotes_are_doubled(self):
        self.assertEqual(qident('a"b'), '"a""b"')
        self.assertEqual(qident('x"; DROP TABLE dados; --'), '"x""; DROP TABLE dados; --"')

    def test_literal_quotes_are_doubled(self):
        self.assertEqual(sql_literal("o'brien"), "'o''brien'")
        self.assertEqual(sql_literal("'; DROP TABLE dados; --"), "'''; DROP TABLE dados; --'")


class CleanFrameTests(unittest.TestCase):
    def test_blank_and_duplicate_columns_become_unique(self):
        df = clean_frame(pd.DataFrame([[1, 2, 3]], columns=[" valor ", "", "valor"]))
        self.assertEqual(len(set(df.columns)), 3)
        self.assertTrue(all(str(c).strip() for c in df.columns))

    def test_mostly_date_column_is_parsed(self):
        df = clean_frame(pd.DataFrame({"data": ["2026-01-01", "2026-01-02", "2026-01-03"]}))
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(df["data"]))

    def test_json_safe_handles_nan_and_dates(self):
        self.assertIsNone(json_safe(float("nan")))
        self.assertEqual(json_safe(datetime(2026, 1, 2)), "2026-01-02T00:00:00")


class StructuralGuardTests(unittest.TestCase):
    def test_upload_cap_and_format_allowlist(self):
        self.assertIn("20*1024*1024", SOURCE)
        self.assertIn("413", SOURCE)
        self.assertIn('endswith((".xlsx",".xls"))', SOURCE)
        self.assertIn("415", SOURCE)

    def test_cors_is_local_only(self):
        self.assertIn('allow_origins=["http://localhost:5173"]', SOURCE)

    def test_sql_templates_are_read_only(self):
        for verb in ("INSERT INTO", "UPDATE ", "DELETE FROM", "DROP TABLE", "CREATE TABLE"):
            self.assertNotIn(verb, SOURCE.upper().replace("DROP TABLE DADOS", ""))
        self.assertIn("LIMIT 100", SOURCE)
        self.assertIn("LIMIT 10", SOURCE)


if __name__ == "__main__":
    unittest.main()
