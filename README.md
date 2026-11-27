# Summum Magisterium

This repository contains the complete Catechism of the Catholic Church (USCCB edition), organized into 95 article-level text files for efficient querying and analysis by AI systems.

> I believe in one God, the Father Almighty, Creator of heaven and earth, of all things visible and invisible. And in one Lord, Jesus Christ, the Son of God, the Only-Begotten, born of the Father before all ages.

## Structure

The Catechism is organized into four parts:

1. **Part One** - The Profession of Faith
2. **Part Two** - The Celebration of the Christian Mystery (Sacraments)
3. **Part Three** - Life in Christ (Morals)
4. **Part Four** - Christian Prayer

## File Organization

Each article is contained in its own file organized in subdirectories by part:

- `Part_One/` - The Profession of Faith
- `Part_Two/` - The Celebration of the Christian Mystery
- `Part_Three/` - Life in Christ
- `Part_Four/` - Christian Prayer

Files follow the naming convention:
`Article{n}-{para_start}-{para_end}.txt`

For example:
- `Part_One/Article1-1-11.txt`
- `Part_Two/Article2-12-29.txt`
- `Part_Three/Article50-100-200.txt`

Each file contains embedded metadata headers:
```
PART: One
SECTION: The Creed
CHAPTER: I Believe in God the Father Almighty
ARTICLE: Man's Capacity for God
PARAGRAPH_START: 1
PARAGRAPH_END: 11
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

### Building the Index

```bash
python3 build_index.py
```

This creates `catechism.db`, a SQLite database with FTS5 (full-text search) capabilities. The index contains all 95 articles with their metadata (part, section, chapter, article, paragraph range) and 2,865 individual paragraphs for granular search.

### Searching the Index

```bash
# Basic keyword search
python3 search_ccc.py virtue

# Phrase search (exact match)
python3 search_ccc.py "beatific vision"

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

### Part Aliases

The `--part` option accepts several formats:
- `One`, `Two`, `Three`, `Four` - English words
- `I`, `II`, `III`, `IV` - Roman numerals
- `1`, `2`, `3`, `4` - Arabic numerals
- `Part One`, `Part Two`, etc. - Full names

### Search Syntax

The search uses SQLite's FTS5 engine, which supports:

- **Single keywords**: `grace`
- **Phrase search**: `"beatific vision"` (must match exact phrase)
- **Boolean operators**: `AND`, `OR`, `NOT`
- **Wildcard**: `*` (e.g., `faith*` matches faith, faithful, faithfulness)
- **NEAR proximity**: `vision NEAR(4) god` (within 4 words)

### Programmatic Search

You can also search programmatically using Python:

```python
import sqlite3

conn = sqlite3.connect('catechism.db')
cur = conn.cursor()

# Search for articles about virtue
cur.execute("SELECT rowid, content FROM article_fts WHERE article_fts MATCH 'virtue' ORDER BY bm25(article_fts) LIMIT 10")
for row in cur.fetchall():
    rowid, content = row
    # Parse metadata from content
    if content.startswith('PART:'):
        print(f"Found article (rowid={rowid})")
        # ... extract metadata and display

conn.close()
```

## Repository Status

This repository contains 95 individual article files, covering all articles in the Catechism of the Catholic Church (Parts One through Four). The full-text search index contains all 2,865 paragraphs for granular querying.
