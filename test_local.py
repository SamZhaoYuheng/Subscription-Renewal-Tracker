import unittest
from datetime import date
from pathlib import Path
import tempfile
from unittest.mock import patch
from detector import parse, detect, advance


class LocalTests(unittest.TestCase):
    def test_demo(self):
        rows, errors = parse(Path("demo.csv").read_bytes())
        self.assertEqual((len(rows), errors), (7, 0))
        found = list(detect(rows + rows))
        self.assertEqual(sorted(len(r["evidence"]) for r in found), [1, 2, 3])
        self.assertEqual(
            next(r for r in found if r["name"] == "Netflix")["due"], date(2026, 12, 31)
        )

    def test_csv(self):
        data = "交易日期,摘要,金额,币种\n13/10/2026,X,-5,HKD\n13/11/2026,X,-5,USD\n14/12/2026,X,5,HKD\n14/10/2026,退款,-30,HKD".encode()
        rows, _ = parse(data)
        self.assertEqual(len(rows), 2)
        self.assertEqual(list(detect(rows)), [])
        self.assertEqual(len(parse(data, positive=True)[0]), 1)

    def test_calendar(self):
        self.assertEqual(advance(date(2024, 2, 29), "Yearly", 29), date(2025, 2, 28))
        self.assertEqual(advance(date(2026, 1, 31), "Quarterly", 31), date(2026, 4, 30))

    def test_weekly(self):
        rows, _ = parse(
            b"Date,Merchant,Debit\n2026-03-01,X,5\n2026-03-08,X,5\n2026-03-15,X,5"
        )
        self.assertEqual(list(detect(rows[:2])), [])
        self.assertEqual(list(detect(rows))[0]["cycle"], "Weekly")

    def test_app(self):
        import sqlite3
        from streamlit.testing.v1 import AppTest
        from db import get_all_sub

        connect = sqlite3.connect
        with tempfile.TemporaryDirectory() as folder, patch(
            "db.sqlite3.connect", lambda *args, **kw: connect(folder + "/test.db")
        ):
            a = AppTest.from_file("app.py", default_timeout=12).run()
            a.file_uploader[0].upload(
                "demo.csv", Path("demo.csv").read_bytes(), "text/csv"
            ).run()
            self.assertEqual([x.value for x in a.metric], ["7", "3", "2"])
            self.assertFalse(get_all_sub())
            for _ in range(2):
                a.button[2].click().run()
                self.assertFalse(a.exception)
                self.assertEqual(len(get_all_sub()), 1)
            a.button[1].click().run()
            self.assertFalse(a.metric)
            self.assertEqual(len(get_all_sub()), 1)
            a.checkbox[0].check().run()
            a.button[-1].click().run()
            self.assertFalse(get_all_sub())
