# Summum Magisterium

This repository contains the complete Catechism of the Catholic Church (USCCB edition), organized into 97 article-level text files (1 Prologue + 96 articles across four parts) for efficient querying and analysis by AI systems.

> I believe in one God, the Father Almighty, Creator of heaven and earth, of all things visible and invisible. And in one Lord, Jesus Christ, the Son of God, the Only-Begotten, born of the Father before all ages.

## Structure

The Catechism is organized into a Prologue followed by four parts:

- **Prologue** - The Life of Man (paragraphs 1-25)
- **Part One** - The Profession of Faith
- **Part Two** - The Celebration of the Christian Mystery (Sacraments)
- **Part Three** - Life in Christ (Morals)
- **Part Four** - Christian Prayer

## File Organization

Each article is contained in its own file organized in subdirectories by part:

- `Prologue/` - The Life of Man (paragraphs 1-25)
- `Part_One/` - The Profession of Faith
- `Part_Two/` - The Celebration of the Christian Mystery
- `Part_Three/` - Life in Christ
- `Part_Four/` - Christian Prayer

Files follow the naming convention:
`Article{n}-{para_start}-{para_end}.txt`

For example:
- `Prologue/Article0-1-25.txt`
- `Part_One/Article1-51-73.txt`
- `Part_Two/Article2-1113-1134.txt`
- `Part_Three/Article1-1701-1715.txt`

Each file contains embedded metadata headers:
```
PART: Prologue
SECTION: 
CHAPTER: 
ARTICLE: PROLOGUE
PARAGRAPH_START: 1
PARAGRAPH_END: 25
```

## Usage for AI Analysis

These files can be used to:
1. Query individual articles directly
2. Create RAG (Retrieval-Augmented Generation) systems
3. Perform deep analysis of specific theological or doctrinal points
4. Compare different treatments of topics across the four parts
5. Search by paragraph range for precise references

## Note on Content

All content is from the USCCB edition of the Catechism of the Catholic Church, published in English translation. The text contains 2,865 paragraphs organized hierarchically into parts, sections, chapters, and articles.

## Search Index

A full-text search index is provided for efficient querying of the Catechism.

### Pipeline

The repository is built through a four-stage pipeline (see `docs/parsing-logic.md` for details):

```bash
python3 preprocess_text.py   # normalize line endings/whitespace -> Original_Texts/catechism_preprocessed.txt
python3 parse_catechism.py   # source text -> Article*.txt files (Prologue/ + Part_One..Part_Four)
python3 build_index.py       # article files -> catechism.db (SQLite FTS5)
python3 test_index.py        # verify the index (completeness, schema, FTS, CLI)
```

Notes:

- `catechism.db` is **tracked in git** deliberately: it is the pre-built index consumers and agents rely on without recompiling. Do not recompile it unless explicitly instructed.
- `Original_Texts/catechism_preprocessed.txt` and `tasks.json` are **untracked** (gitignored) — they are derived/local artifacts, not source.
- Tests are the source of truth for the pipeline's correctness; `test_index.py` checks completeness (97 articles / 2,865 paragraphs, min=1, max=2865) directly against the database.

### Building the Index

```bash
python3 build_index.py
```

This creates `catechism.db`, a SQLite database with FTS5 (full-text search) capabilities. The index contains all 97 articles with their metadata (part, section, chapter, article, paragraph range) and 2,865 individual paragraphs for granular search.

### Exit Codes

`search_ccc.py` uses three exit codes:

| Code | Meaning | Examples |
|------|---------|----------|
| `0` | Success (search ran, or `--show` found the paragraph) | `python3 search_ccc.py virtue` |
| `1` | Operational error | Missing database (`-d PATH` nonexistent); `--show NUM` where the paragraph does not exist |
| `2` | Usage error | Missing query; invalid `--range` (e.g. `--range bogus`) |

### Showing a Paragraph

```bash
# Display the full text of a specific paragraph (no query needed)
python3 search_ccc.py --show 1999
```

### Searching the Index

```bash
# Basic keyword search
python3 search_ccc.py virtue

# Quoted phrase -- literal double quotes are preserved and treated as an exact phrase
python3 search_ccc.py '"beatific vision"'

# Boolean search
python3 search_ccc.py "faith AND hope"
python3 search_ccc.py "grace OR law"

# Search with part filter
python3 search_ccc.py virtue --part One
python3 search_ccc.py "sacraments" --part Two
python3 search_ccc.py "prayer" --part Four

# Search with paragraph range
python3 search_ccc.py love --range "100-200"

# Search at paragraph level
python3 search_ccc.py baptism --paragraphs --limit 5

# Limit results
python3 search_ccc.py faith --limit 10

# Show file paths instead of scores
python3 search_ccc.py commandments --paths
```

### Command-Line Options

| Option | Description |
|--------|-------------|
| `-d, --database PATH` | Path to SQLite index (default: `catechism.db`) |
| `-p, --part N` | Filter by part (One, Two, Three, Four or Roman numerals) |
| `-s, --section NAME` | Filter by section name |
| `-c, --chapter NAME` | Filter by chapter name |
| `-a, --article NAME` | Filter by article name |
| `-q, --paragraph NUM` | Exact paragraph number |
| `-r, --range START-END` | Paragraph range (e.g., "100-200") |
| `-l, --limit N` | Maximum number of results (default: 20) |
| `--paths` | Show file paths instead of scores |
| `--paragraphs` | Search at paragraph level instead of article level |
| `--show NUM` | Display the full text of paragraph NUM (no query required) |

### Part Aliases

The `--part` option accepts several formats:
- `One`, `Two`, `Three`, `Four` - English words
- `I`, `II`, `III`, `IV` - Roman numerals
- `1`, `2`, `3`, `4` - Arabic numerals
- `Part One`, `Part Two`, etc. - Full names

### Search Syntax

The search uses SQLite's FTS5 engine, which supports:

- **Single keywords**: `grace` (direct term match)
- **Multi-word queries**: `beatific vision` (AND semantics -- each word must appear)
- **Quoted phrases**: `'"beatific vision"'` (exact phrase match -- the literal quotes are preserved and passed to FTS5)
- **Boolean operators**: `AND`, `OR`, `NOT` (queries containing them are passed through to FTS5 unchanged, e.g. `faith AND grace`)
- **Wildcard**: `*` (e.g., `faith*` matches faith, faithful, faithfulness)
- **NEAR proximity**: only meaningful inside a query that passes through to FTS5 via `AND`/`OR`/`NOT`, e.g. `faith AND vision NEAR(4) god`; a standalone `vision NEAR(4) god` is split into words and ANDed, so it is NOT a NEAR proximity search

### Programmatic Search

You can also search programmatically using Python:

```python
import sqlite3

conn = sqlite3.connect('catechism.db')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# Search for articles about virtue and read their metadata
cur.execute("""
    SELECT a.id, a.file_path, a.part, a.section, a.chapter, a.article,
           a.paragraph_start, a.paragraph_end
    FROM article_fts
    JOIN article_content ac ON ac.id = article_fts.rowid
    JOIN articles a ON a.id = ac.article_id
    WHERE article_fts MATCH 'virtue'
    ORDER BY bm25(article_fts) LIMIT 10
""")
for row in cur.fetchall():
    print(row['article'], row['paragraph_start'], '-', row['paragraph_end'])

conn.close()
```

The database schema (`articles`, `article_content`, `article_fts`, `paragraphs`, `paragraph_fts`) is described in `AGENTS.md` and `docs/parsing-logic.md`.

## Repository Status

This repository contains 97 individual article files (1 Prologue + 96 articles in Parts One through Four). The full-text search index contains all 2,865 paragraphs for granular querying.
