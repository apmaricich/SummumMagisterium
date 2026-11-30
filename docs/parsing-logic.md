# Parsing logic (fixed pipeline)

This document describes how the Catechism source text is turned into
article files and how `catechism.db` is built. It reflects the current (fixed) code.

## Source layout

`Original_Texts/catechism_usccb.txt` is the raw USCCB text. Its structure, top to
bottom:

- Front matter: title pages, "How to Use This Edition", Contents,
  Apostolic Letter, prologue front matter (roughly lines 1-1912).
- `PROLOGUE` (bare line ~1913), then prologue content: paragraphs 1-25
  ("I. The Life of Man …" etc.) and a "Notes" footnote block.
- `PART ONE` (~2154), `PART TWO` (~16041), `PART THREE` (~23390), `PART FOUR`
  (~32214) followed by a title line each.
- `SECTION Nx` / `SECTION Nx:` (bare lines) then a title line.
- `CHAPTER NN` then a title line (e.g. `CHAPTER 1` / `MAN'S CAPACITY FOR GOD`).
- `ARTICLE N` (bare line) then an article title line.
- Paragraphs: lines starting with a 1-4 digit number followed by prose, e.g.
  `51 “It pleased God, in his goodness and wisdom, to reveal himself...”`.
  Paragraph text wraps across lines; the paragraph number only ever appears at
  the start of the first line of a paragraph.
- `IN BRIEF` and `Paragraph N.` subsection headings appear inside articles and
  are content-ish markers, never paragraphs.
- `Notes` (bare line, 57 occurrences) marks a footnote block: citation-like
  lines ("1 Cf. GS 19-21; Mt 13:22..."), with wrapped continuations. They are
  never paragraphs.
- After `2865` the `INDEX OF CITATIONS`/glossary begins; parsing stops there.

The real numbered content region is lines 1913 through ~35554 (paragraph 2865
at line 35554), with `INDEX OF CITATIONS` appearing around line 35936.

## Preprocess step (`preprocess_text.py`)

`preprocess_text.py` reads the raw file and writes
`Original_Texts/catechism_preprocessed.txt`. It is deliberately minimal:

```python
def preprocess(content):
    lines = content.split("\n")
    return "\n".join(raw.rstrip("\r").rstrip() for raw in lines)
```

It only normalizes line endings and trims trailing whitespace. It does NOT:

- wrap real paragraph lines in `[FOOTNOTE]` markers (the old version did this
  and silently dropped real paragraphs shorter than 100 chars), or
- split inline numbers like "1985" out of prose (the old version turned
  "In 1985 I was able" into two lines starting with "1" and "985", creating a
  bogus paragraph 985).

Paragraph detection, footnote exclusion and in-sequence validation are all
done by `parse_catechism.py`, which reads the preprocessed file.

## Paragraph detection

`is_candidate_paragraph()` (parse_catechism.py:108) matches a line against
`^(\d{1,4})\s+(.+)$` and requires:

- number in range `1..2865` (`MAX_PARA`, parse_catechism.py:44),
- body length `>= MIN_TEXT_LEN` (30 chars, parse_catechism.py:45),
- body is not citation-like (`is_citation_line()`, parse_catechism.py:63):
  starts with "cf."/"cf "/"Cf."/"Cf ", is short and ends with `.` (<6 words),
  or is a short `Surname ... DS NNN` style citation (< 130 chars).

The number comes from the first line of the paragraph; continuation lines
("friendship by grace. ...") are non-candidate content and are appended to the
current article. Footnote lines are excluded structurally, not by regex: the
parser enters "footnote mode" at a bare `Notes` line (NOTES_RE, line 55) and
stays there, skipping everything, until it sees a bare `[FOOTNOTE]`-style line
(skipped), a structural marker, a subsection/IN BRIEF heading, or a valid
paragraph candidate that passes the normal filters. That is what stops footnote
blocks from being mistaken for paragraphs.

## In-sequence validation

Paragraph numbers are global and strictly increasing (1..2865). The parser
keeps a single `last_para` counter (parse_catechism.py ~line 245) and accepts
a candidate only if:

- `num > last_para` (strictly greater), and
- the gap `num - last_para` is at most `MAX_GAP` (5, parse_catechism.py:46).

With a gap of 2..5, the parser logs the missing numbers and continues
(e.g. `[GAP] line 5026: paragraph 278 (missing paragraph(s): [277])`). A gap
larger than 5 is logged as a dropped candidate and nothing is written.

Drops are logged with the source line number and reason, e.g.:

```
[DROP] line 7177: paragraph 431 not in sequence (last accepted 466); skipped
[DROP] line 12041: paragraph 111 not in sequence (last accepted 772); skipped
```

Both current drops are legitimate OCR artifacts (a wrapped paragraph line and a
duplicated paragraph with a wrong number), not missing Catechism content.

Because paragraphs are globally monotonic, the in-sequence check is also
per-article: an article never contains two out-of-order paragraphs, and the
log records the exact file and line of any line that fails validation.

## Metadata headers and file naming

At flush time (`flush_article()`, parse_catechism.py ~line 200), the article
is written to `{PART_DIR}/Article{n}-{start}-{end}.txt`:

- `{PART_DIR}` is `Part_One`/`Part_Two`/`Part_Three`/`Part_Four` for parts 1-4
  (`PART_DIR_NAMES`, line 36) or `Prologue/` for the prologue (`PROLOGUE_DIR`,
  line 37). The prologue (paragraphs 1-25) has no structural `PART` marker, so
  it is written to `Prologue/Article0-1-25.txt`.
- `n` is the article number (`ARTICLE N` marker); `0` for the prologue or a
  chapter/section intro with no article marker.
- `start` / `end` are the first and last accepted paragraph numbers.

Headers written per file: `PART`, `SECTION`, `CHAPTER`, `ARTICLE`,
`PARAGRAPH_START`, `PARAGRAPH_END`, then a 70-char `-` separator and the
article content.

Structural markers handled by the parser loop (parse_catechism.py ~lines
288-336):

- `PART <word>` (PROLOGUE skips front matter first, parse_catechism.py
  line 49) — flushes the current article, resets section/chapter/article,
  sets the part.
- `SECTION <word>[:]` (SECTION_RE, line 50) — flushes, sets section number and
  name.
- `CHAPTER <word>` (CHAPTER_RE, line 51) — flushes, sets chapter.
- `ARTICLE <digits>` (ARTICLE_RE, line 52) — flushes, sets article number and
  title.
- `Notes` (NOTES_RE, line 55) — enters footnote mode.
- `IN BRIEF` (IN_BRIEF_RE, line 53) and `Paragraph N.` subsection headings
  (SUBSECTION_RE, line 54) — skipped, never paragraphs.
- `INDEX ...` (INDEX_RE, line 56) — parsing stops before the analytical index.

Every article file is also verified to have at least one paragraph before it is
written; empty shells are skipped with a warning.

## Index building (`build_index.py`)

`build_index.py` reads the `Article*.txt` files in Part_One/../Prologue/
(`PART_DIRS`, line 24) and creates `catechism.db` from scratch. It never reuses
or merges old databases.

Schema (init_database, line 58):

- `articles` — `file_path`, `part`, `section`, `chapter`, `article`,
  `paragraph_start`, `paragraph_end`.
- `article_content` — full article text.
- `articles` is joined to `article_content`; `article_fts` is FTS5 over it.
- `paragraphs` — `paragraph_num`, `content` per paragraph, joined to
  `articles`.
- `paragraph_fts` — FTS5 over paragraph content.

Per file, the indexer:

1. parses the metadata headers (parse_article_metadata, line 104);
2. inserts the article + full content + FTS row;
3. re-splits the content into paragraphs with the same rules as the parser
   (split_article_into_paragraphs, line 137): paragraph start = number in
   `1..MAX_PARA` (line 27) that is strictly greater than the previous accepted
   number in the file, body `>= MIN_TEXT_LEN` (30, line 28), not citation-like
   (is_paragraph_start / is_citation_line, lines 33-56);
4. inserts each paragraph row and its FTS row.

Dropped candidates are logged with the file, line number and reason — the same
way as the parser. No cross-file global dedup: paragraphs are globally unique
by design, so a number appearing in a second file is logged, not silently
skipped. The per-file check (line 267) guards against out-of-order or
duplicated numbers within a single file.

After indexing, the summary is printed (total articles / total paragraphs) and
a small FTS search test runs (test_search, line 295).

## Verified result

As of the fix, the pipeline produces 97 article files and a database with
2,865 paragraphs (all numbers 1-2865) and 97 articles. The only genuinely
missing paragraph in the source was 277, whose number line was lost in the OCR
(the text was present, unnumbered). It was restored by adding the missing
`277 ` marker at the start of that line in
`Original_Texts/catechism_usccb.txt` (line 5022); the content was not modified.
