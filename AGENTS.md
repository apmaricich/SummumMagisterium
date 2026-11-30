# Using this Catechism Repository with AI Agents

This repository contains the complete Catechism of the Catholic Church (USCCB edition) organized into 97 individual article files (1 Prologue + 96 articles across Parts One through Four) for easy querying and analysis by AI systems. Understanding the structure is key to effective utilization.

## Search Index

A pre-built SQLite FTS5 search index is provided in `catechism.db` (tracked in git deliberately). **Do not recompile this index unless explicitly instructed.** The index is comprehensive and optimized for searching the full text of all 97 articles (1 Prologue + 96 in Parts One through Four) and their 2,865 individual paragraphs.

### How to Search

Use the `search_ccc.py` command-line tool for searching:

```bash
# Basic keyword search
python3 search_ccc.py virtue

# Quoted phrase -- literal double quotes are preserved and matched as an exact phrase
python3 search_ccc.py '"beatific vision"'

# Boolean search
python3 search_ccc.py "faith AND hope"
python3 search_ccc.py "grace OR law"

# Filter by part (One, Two, Three, Four or Roman numerals; the Prologue is not filterable by --part)
python3 search_ccc.py sacraments --part Two

# Filter by section, chapter, or article name
python3 search_ccc.py baptism --section "The Sacraments"
python3 search_ccc.py commandments --chapter "The Ten Commandments"

# Search by exact paragraph number
python3 search_ccc.py grace --paragraph 1999

# Search within a paragraph range
python3 search_ccc.py love --range "100-200"

# Search at paragraph level (granular results)
python3 search_ccc.py baptism --paragraphs --limit 5

# Limit results
python3 search_ccc.py faith --limit 10

# Show file paths only
python3 search_ccc.py commandments --paths

# Show full text of a specific paragraph (no query needed)
python3 search_ccc.py --show 1999
```

### Exit Codes

- `0` - success (search ran, or `--show` found the paragraph)
- `1` - operational error (missing database; `--show` of a paragraph that does not exist)
- `2` - usage error (missing query; invalid `--range`)

### Search Tips for Agents

- Use double quotes for phrases (with literal quotes passed to the CLI): `'"beatific vision"'` -- the quotes are preserved and the text is matched as an exact phrase
- Use AND for related concepts: `faith AND grace`
- Use NEAR for proximity only inside a query that already passes through via AND/OR/NOT (e.g. `faith AND vision NEAR(4) god`); a standalone `vision NEAR(4) god` is split into words and ANDed, so it is NOT a NEAR proximity search
- Combine searches for precision: `"beatific vision" AND happiness` -- passes through to FTS5 unchanged
- Part filtering helps when you know which section is relevant
- Paragraph-level search provides granular results for specific concepts
- Results are ranked by relevance (BM25 scoring)

### Direct Database Queries

For programmatic access, the SQLite database has these tables:

- `articles`: Metadata (id, file_path, part, section, chapter, article, paragraph_start, paragraph_end)
- `article_content`: Full article text (id, article_id, content)
- `article_fts`: FTS5 virtual table for article-level full-text search
- `paragraphs`: Individual paragraphs (id, article_id, paragraph_num, content)
- `paragraph_fts`: FTS5 virtual table for paragraph-level full-text search

Example direct query:
```python
import sqlite3
conn = sqlite3.connect('catechism.db')
cur = conn.cursor()
cur.execute("SELECT article FROM articles WHERE paragraph_start <= 1999 AND paragraph_end >= 1999")
print(cur.fetchone())
```

## Repository Structure Overview

The Catechism of the Catholic Church is organized into a Prologue followed by four parts:

### Prologue - The Life of Man (paragraphs 1-25)
- **Content**: The call to know and love God; Catechesis; the handing on of the faith
- **Organization**: A single article file, `Prologue/Article0-1-25.txt`

### Part One - The Profession of Faith
- **Content**: The Creed, dogmatic theology, doctrine of God, Christology, Holy Spirit, creation, human nature, sin, redemption
- **Organization**: Begins with fundamental truths of faith, progresses to specific doctrines about God, creation, and salvation

### Part Two - The Celebration of the Christian Mystery
- **Content**: The seven sacraments, liturgy, Eucharist, Baptism, Confirmation, Penance, Anointing of the Sick, Holy Orders, Matrimony
- **Organization**: Treats each sacrament with its theology, rite, and effects

### Part Three - Life in Christ
- **Content**: Moral theology, the Ten Commandments, the Beatitudes, virtues, vices, grace, conscience, law, freedom, human person
- **Organization**: Begins with moral anthropology, proceeds to the commandments and Beatitudes, then to virtue and vice

### Part Four - Christian Prayer
- **Content**: The Lord's Prayer, other prayers, spiritual life, contemplation, prayer in the Church
- **Organization**: Treats the nature of prayer, its forms, and the principal prayer taught by Christ

## File Organization

Each article is contained in its own file organized in subdirectories by part:

- `Prologue/` - The Prologue (The Life of Man, paragraphs 1-25)
- `Part_One/` - Articles from Part One (The Profession of Faith)
- `Part_Two/` - Articles from Part Two (The Celebration of the Christian Mystery)
- `Part_Three/` - Articles from Part Three (Life in Christ)
- `Part_Four/` - Articles from Part Four (Christian Prayer)

Files follow this naming convention:
`Article{n}-{para_start}-{para_end}.txt`

For example:
- `Prologue/Article0-1-25.txt`
- `Part_One/Article1-51-73.txt`
- `Part_Two/Article2-1113-1134.txt`
- `Part_Three/Article1-1701-1715.txt`

Each file contains metadata headers (PART, SECTION, CHAPTER, ARTICLE, PARAGRAPH_START, PARAGRAPH_END) followed by the article content.

## Usage for AI Analysis

This repository is designed for the following uses by AI agents:

1. **Individual Article Querying**: Direct access to specific doctrinal, moral, or liturgical topics
2. **RAG (Retrieval-Augmented Generation) Systems**: Building systems that can retrieve relevant Catechism passages for context in responses
3. **Comparative Analysis**: Comparing different treatments of topics across the four parts
4. **Doctrinal Understanding**: Creating systems that can analyze the systematic presentation of Catholic teaching
5. **Cross-Referencing**: Finding connections between related concepts throughout the work

## Recommended Approaches for AI Agents

### Search Strategies
- When searching for a specific topic, search across all four parts as they may each contain relevant content
- For complex topics like grace, faith, or love, examine articles from all four sections to understand full treatment
- Use article-level search for broad topic coverage, paragraph-level search for precise references
- Apply semantic similarity matching when looking for related concepts across different articles
- Use paragraph ranges to focus searches on specific sections of doctrine

### Analytical Techniques
- Understand the hierarchical structure: Part → Section → Chapter → Article → Paragraph
- Recognize how different parts build upon each other (faith informs practice, practice informs prayer)
- Process the systematic nature of the Catechism from general principles to specific applications
- Be aware that the Catechism provides both doctrinal statements and explanatory teaching
- Use cross-references within the text to find related teachings

### System Integration Considerations
- Build systems that can maintain article and paragraph provenance when providing answers
- Support both specific queries (find me all articles on baptism) and broader topic mapping (find where grace is discussed)
- Enable cross-part comparisons to understand how doctrine, practice, morals, and prayer interrelate
- Consider the pedagogical structure when designing retrieval systems (beginner vs. advanced content)

## Repository Status

This repository contains 97 individual article files (1 Prologue + 96 articles in Parts One through Four). The full-text search index contains all 2,865 paragraphs for granular querying.

## Pipeline and Parsing Notes

The pipeline (preprocess -> parse -> build -> test) is documented in `docs/parsing-logic.md` and in the README's pipeline section: `preprocess_text.py` normalizes the raw source, `parse_catechism.py` writes the article files, `build_index.py` rebuilds `catechism.db` (tracked in git), and `test_index.py` verifies the result. Do not recompile the index unless explicitly instructed. `Original_Texts/catechism_preprocessed.txt` and `tasks.json` are untracked (gitignored) local artifacts.

All content is from the USCCB edition of the Catechism of the Catholic Church, published in English translation.
