"""Local personal library stored in SQLite."""

from __future__ import annotations

import argparse
import csv
import sqlite3
import sys

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    year INTEGER,
    isbn TEXT,
    shelf TEXT,
    notes TEXT
)
"""

SEARCH_SQL = (
    "SELECT id, title, author, year, shelf FROM books "
    "WHERE LOWER(title) LIKE ? ESCAPE '\\' "
    "OR LOWER(author) LIKE ? ESCAPE '\\' "
    "ORDER BY title, id"
)

EXPORT_SQL = (
    "SELECT id, title, author, year, isbn, shelf, notes FROM books ORDER BY id"
)

EXPORT_HEADER = ["id", "title", "author", "year", "isbn", "shelf", "notes"]


def parse_year(value: str) -> int:
    try:
        year = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("year must be an integer") from exc
    if year < 0 or year > 2100:
        raise argparse.ArgumentTypeError("year must be from 0 through 2100")
    return year


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shelfmark")
    parser.add_argument("--db", required=True, help="path to the SQLite database")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="add a book")
    add.add_argument("--title", required=True)
    add.add_argument("--author", required=True)
    add.add_argument("--year", type=parse_year)
    add.add_argument("--isbn")
    add.add_argument("--shelf")
    add.add_argument("--notes")

    search = commands.add_parser("search", help="search title or author")
    search.add_argument("query")

    commands.add_parser("export", help="write CSV to stdout")
    return parser


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    try:
        conn.create_function(
            "LOWER", 1, lambda value: value.casefold() if value is not None else None
        )
        conn.execute(SCHEMA)
    except Exception:
        conn.close()
        raise
    return conn


def like_pattern(query: str) -> str:
    escaped = (
        query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    return f"%{escaped.casefold()}%"


def blank(value: object) -> str:
    if value is None:
        return ""
    return str(value)


def cmd_add(conn: sqlite3.Connection, args: argparse.Namespace) -> int:
    cur = conn.execute(
        """
        INSERT INTO books (title, author, year, isbn, shelf, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (args.title, args.author, args.year, args.isbn, args.shelf, args.notes),
    )
    conn.commit()
    print(cur.lastrowid)
    return 0


def cmd_search(conn: sqlite3.Connection, args: argparse.Namespace) -> int:
    pattern = like_pattern(args.query)
    rows = conn.execute(SEARCH_SQL, (pattern, pattern))
    for row in rows:
        print(
            f"{row[0]}\t{row[1]}\t{row[2]}\t{blank(row[3])}\t{blank(row[4])}"
        )
    return 0


def cmd_export(conn: sqlite3.Connection, args: argparse.Namespace) -> int:
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(EXPORT_HEADER)
    for row in conn.execute(EXPORT_SQL):
        writer.writerow(["" if value is None else value for value in row])
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        conn = connect(args.db)
    except sqlite3.Error as exc:
        print(f"shelfmark: {exc}", file=sys.stderr)
        return 1
    try:
        if args.command == "add":
            return cmd_add(conn, args)
        if args.command == "search":
            return cmd_search(conn, args)
        if args.command == "export":
            return cmd_export(conn, args)
    except sqlite3.Error as exc:
        print(f"shelfmark: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    print(f"shelfmark: unknown command {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
