# shelfmark

Local personal library. SQLite on disk. No accounts.

Author: synthalorian

Python 3 standard library only. No install and no network.

## Build

```
python -m compileall -q shelfmark.py
```

## Test

```
python -m unittest discover -s tests
```

## Usage

Run from this directory:

```
python -m shelfmark --db PATH add --title TITLE --author AUTHOR [--year YEAR] [--isbn ISBN] [--shelf SHELF] [--notes NOTES]
python -m shelfmark --db PATH search QUERY
python -m shelfmark --db PATH export
```

`add` prints the new integer id. Title and author are required. Year, if given, must be from 0 through 2100.

`search` matches title or author, case-insensitive substring. Matching rows print as `id`, `title`, `author`, `year`, `shelf` separated by tabs. Year and shelf are empty when unset. Rows are sorted by title, then id.

`export` writes CSV to stdout with the header `id,title,author,year,isbn,shelf,notes`. Fields that need quoting are quoted.

The database file and schema are created on first use.
