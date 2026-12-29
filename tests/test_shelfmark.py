import csv
import io
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import shelfmark

ROOT = Path(__file__).resolve().parents[1]


class ShelfmarkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "library.db")

    def tearDown(self):
        self.tmp.cleanup()

    def shelfmark(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "shelfmark", "--db", self.db, *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_add_search_export_and_missing_title(self):
        first = self.shelfmark(
            "add",
            "--title",
            "Neuromancer",
            "--author",
            "William Gibson",
            "--year",
            "1984",
            "--isbn",
            "0441569595",
            "--notes",
            "owned, signed",
        )
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, "1\n")

        second = self.shelfmark(
            "add",
            "--title",
            "Snow Crash",
            "--author",
            "Neal Stephenson",
            "--shelf",
            "SF",
        )
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(second.stdout, "2\n")

        by_author = self.shelfmark("search", "gibson")
        self.assertEqual(by_author.returncode, 0, by_author.stderr)
        self.assertEqual(
            by_author.stdout,
            "1\tNeuromancer\tWilliam Gibson\t1984\t\n",
        )

        by_title = self.shelfmark("search", "SNOW")
        self.assertEqual(by_title.returncode, 0, by_title.stderr)
        self.assertEqual(
            by_title.stdout,
            "2\tSnow Crash\tNeal Stephenson\t\tSF\n",
        )

        exported = self.shelfmark("export")
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertIn("Neuromancer", exported.stdout)
        self.assertIn("Snow Crash", exported.stdout)
        self.assertIn('"owned, signed"', exported.stdout)
        rows = list(csv.reader(io.StringIO(exported.stdout)))
        self.assertEqual(
            rows[0],
            ["id", "title", "author", "year", "isbn", "shelf", "notes"],
        )
        self.assertEqual(
            rows[1],
            [
                "1",
                "Neuromancer",
                "William Gibson",
                "1984",
                "0441569595",
                "",
                "owned, signed",
            ],
        )
        self.assertEqual(
            rows[2],
            ["2", "Snow Crash", "Neal Stephenson", "", "", "SF", ""],
        )

        missing = self.shelfmark("add", "--author", "Nobody")
        self.assertEqual(missing.returncode, 2)

    def test_search_sorts_by_title_then_id(self):
        self.assertEqual(
            self.shelfmark("add", "--title", "Zebra", "--author", "Same").returncode,
            0,
        )
        self.assertEqual(
            self.shelfmark("add", "--title", "Alpha", "--author", "Same").returncode,
            0,
        )
        self.assertEqual(
            self.shelfmark("add", "--title", "Alpha", "--author", "Other").returncode,
            0,
        )
        found = self.shelfmark("search", "a")
        self.assertEqual(found.returncode, 0, found.stderr)
        self.assertEqual(
            found.stdout.splitlines(),
            [
                "2\tAlpha\tSame\t\t",
                "3\tAlpha\tOther\t\t",
                "1\tZebra\tSame\t\t",
            ],
        )

    def test_export_on_first_use_creates_empty_database(self):
        exported = self.shelfmark("export")

        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertEqual(exported.stdout, "id,title,author,year,isbn,shelf,notes\n")
        self.assertEqual(exported.stderr, "")
        self.assertTrue(Path(self.db).is_file())

    def test_non_integer_year_is_rejected_without_creating_database(self):
        added = self.shelfmark(
            "add",
            "--title",
            "Bad Year",
            "--author",
            "Author",
            "--year",
            "nineteen eighty-four",
        )

        self.assertEqual(added.returncode, 2)
        self.assertEqual(added.stdout, "")
        self.assertIn("year must be an integer", added.stderr)
        self.assertFalse(Path(self.db).exists())

    def test_year_must_be_in_range(self):
        low = self.shelfmark(
            "add", "--title", "Bad", "--author", "C", "--year", "-1"
        )
        self.assertEqual(low.returncode, 2)
        high = self.shelfmark(
            "add", "--title", "Bad", "--author", "C", "--year", "2101"
        )
        self.assertEqual(high.returncode, 2)
        floor = self.shelfmark(
            "add", "--title", "Year Zero", "--author", "A", "--year", "0"
        )
        self.assertEqual(floor.returncode, 0, floor.stderr)
        ceiling = self.shelfmark(
            "add", "--title", "Far", "--author", "B", "--year", "2100"
        )
        self.assertEqual(ceiling.returncode, 0, ceiling.stderr)
        listed = self.shelfmark("search", "year")
        self.assertEqual(listed.stdout, "1\tYear Zero\tA\t0\t\n")

    def test_export_quotes_comma_and_double_quote(self):
        self.assertEqual(
            self.shelfmark("add", "--title", "A, B", "--author", "X").returncode,
            0,
        )
        self.assertEqual(
            self.shelfmark(
                "add", "--title", 'She said "Hi"', "--author", "Y"
            ).returncode,
            0,
        )
        exported = self.shelfmark("export")
        self.assertEqual(exported.returncode, 0, exported.stderr)
        rows = list(csv.reader(io.StringIO(exported.stdout)))
        self.assertEqual(
            rows[0],
            ["id", "title", "author", "year", "isbn", "shelf", "notes"],
        )
        self.assertEqual(rows[1], ["1", "A, B", "X", "", "", "", ""])
        self.assertEqual(rows[2], ["2", 'She said "Hi"', "Y", "", "", "", ""])

    def test_notes_newline_round_trips_through_export(self):
        self.assertEqual(
            self.shelfmark(
                "add",
                "--title",
                "Notes Book",
                "--author",
                "Z",
                "--notes",
                "line one\nline two",
            ).returncode,
            0,
        )
        exported = self.shelfmark("export")
        self.assertEqual(exported.returncode, 0, exported.stderr)
        rows = list(csv.reader(io.StringIO(exported.stdout)))
        self.assertEqual(rows[1], ["1", "Notes Book", "Z", "", "", "", "line one\nline two"])

    def test_search_case_insensitive_author_and_title(self):
        self.assertEqual(
            self.shelfmark(
                "add", "--title", "Barefoot", "--author", "Ursula K. Le Guin"
            ).returncode,
            0,
        )
        by_author = self.shelfmark("search", "LE GUIN")
        self.assertEqual(by_author.returncode, 0, by_author.stderr)
        self.assertEqual(
            by_author.stdout,
            "1\tBarefoot\tUrsula K. Le Guin\t\t\n",
        )
        by_title = self.shelfmark("search", "BAREFOOT")
        self.assertEqual(by_title.returncode, 0, by_title.stderr)
        self.assertEqual(
            by_title.stdout,
            "1\tBarefoot\tUrsula K. Le Guin\t\t\n",
        )

    def test_search_is_case_insensitive_for_non_ascii_text(self):
        added = self.shelfmark(
            "add", "--title", "Ärger", "--author", "Łukasz"
        )
        self.assertEqual(added.returncode, 0, added.stderr)

        by_title = self.shelfmark("search", "är")
        self.assertEqual(by_title.returncode, 0, by_title.stderr)
        self.assertEqual(by_title.stdout, "1\tÄrger\tŁukasz\t\t\n")

        by_author = self.shelfmark("search", "łUK")
        self.assertEqual(by_author.returncode, 0, by_author.stderr)
        self.assertEqual(by_author.stdout, "1\tÄrger\tŁukasz\t\t\n")

    def test_search_uses_full_unicode_case_folding(self):
        added = self.shelfmark(
            "add", "--title", "Straße", "--author", "Author"
        )
        self.assertEqual(added.returncode, 0, added.stderr)

        found = self.shelfmark("search", "STRASSE")
        self.assertEqual(found.returncode, 0, found.stderr)
        self.assertEqual(found.stdout, "1\tStraße\tAuthor\t\t\n")

    def test_search_treats_like_wildcards_and_escape_as_literal(self):
        books = [
            ("100% Real", "Percent Author"),
            ("100 Percent", "Percent Author"),
            ("Under_score", "Underscore Author"),
            ("UnderXscore", "Underscore Author"),
            ("Slash\\Book", "Slash Author"),
            ("SlashBook", "Slash Author"),
        ]
        for title, author in books:
            with self.subTest(action="add", title=title):
                added = self.shelfmark("add", "--title", title, "--author", author)
                self.assertEqual(added.returncode, 0, added.stderr)

        searches = [
            ("100%", "1\t100% Real\tPercent Author\t\t\n"),
            ("under_", "3\tUnder_score\tUnderscore Author\t\t\n"),
            ("slash\\", "5\tSlash\\Book\tSlash Author\t\t\n"),
        ]
        for query, expected in searches:
            with self.subTest(action="search", query=query):
                found = self.shelfmark("search", query)
                self.assertEqual(found.returncode, 0, found.stderr)
                self.assertEqual(found.stdout, expected)

    def test_search_no_match_prints_nothing_and_exits_0(self):
        self.assertEqual(
            self.shelfmark("add", "--title", "Book", "--author", "A").returncode,
            0,
        )
        found = self.shelfmark("search", "zzzz-nothing")
        self.assertEqual(found.returncode, 0, found.stderr)
        self.assertEqual(found.stdout, "")

    @mock.patch("shelfmark.connect")
    def test_main_reports_database_connection_errors(self, connect):
        connect.side_effect = sqlite3.OperationalError("database unavailable")
        stderr = io.StringIO()

        with mock.patch("sys.stderr", stderr):
            result = shelfmark.main(["--db", self.db, "export"])

        self.assertEqual(result, 1)
        self.assertEqual(stderr.getvalue(), "shelfmark: database unavailable\n")
        connect.assert_called_once_with(self.db)

    @mock.patch("shelfmark.connect")
    def test_main_closes_connection_after_command_database_error(self, connect):
        connection = mock.Mock()
        connection.execute.side_effect = sqlite3.DatabaseError("write failed")
        connect.return_value = connection
        stdout = io.StringIO()
        stderr = io.StringIO()

        with mock.patch("sys.stdout", stdout), mock.patch("sys.stderr", stderr):
            result = shelfmark.main(
                ["--db", self.db, "add", "--title", "Book", "--author", "Author"]
            )

        self.assertEqual(result, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "shelfmark: write failed\n")
        connection.commit.assert_not_called()
        connection.close.assert_called_once_with()

    @mock.patch("shelfmark.sqlite3.connect")
    def test_connect_closes_database_when_function_registration_fails(self, connect):
        connection = mock.Mock()
        connect.return_value = connection
        connection.create_function.side_effect = sqlite3.DatabaseError(
            "registration failed"
        )

        with self.assertRaisesRegex(sqlite3.DatabaseError, "registration failed"):
            shelfmark.connect(self.db)

        connection.close.assert_called_once_with()

    @mock.patch("shelfmark.sqlite3.connect")
    def test_connect_closes_database_when_schema_setup_fails(self, connect):
        connection = mock.Mock()
        connect.return_value = connection
        connection.execute.side_effect = sqlite3.DatabaseError("invalid schema")

        with self.assertRaises(sqlite3.DatabaseError):
            shelfmark.connect(self.db)

        connection.close.assert_called_once_with()

    def test_no_year_or_shelf_export_and_search(self):
        self.assertEqual(
            self.shelfmark("add", "--title", "Bare", "--author", "B").returncode,
            0,
        )
        exported = self.shelfmark("export")
        self.assertEqual(exported.returncode, 0, exported.stderr)
        rows = list(csv.reader(io.StringIO(exported.stdout)))
        self.assertEqual(rows[1], ["1", "Bare", "B", "", "", "", ""])
        found = self.shelfmark("search", "bare")
        self.assertEqual(found.returncode, 0, found.stderr)
        self.assertEqual(found.stdout, "1\tBare\tB\t\t\n")
