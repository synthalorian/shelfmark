# shelfmark

Python 3 stdlib only (`sqlite3`, `argparse`, `csv`). No network.

## Test command

`python -m unittest discover -s tests`

## Command

All commands take `--db PATH`.

- `shelfmark --db PATH add --title TITLE --author AUTHOR [--year YEAR] [--isbn ISBN] [--shelf SHELF] [--notes NOTES]`
- `shelfmark --db PATH search QUERY`
- `shelfmark --db PATH export`

`add` prints the new integer id. Title and author are required. Year, if present, is 0..=2100.

`search` matches title or author, case-insensitive substring. Print matching rows as `id\ttitle\tauthor\tyear\tshelf`, year and shelf empty if null. Sort by title, then id.

`export` writes CSV to stdout with header `id,title,author,year,isbn,shelf,notes`. Quote fields that need it.

Create the schema on first use. Tests must use a temp database, never a fixed path in the repo.

## Tests

Add two books, search finds one, export contains both titles, missing title exits 2.
