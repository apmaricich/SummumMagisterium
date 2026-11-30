#!/usr/bin/env python3
"""
Index all parsed article files from the Catechism into a SQLite database
with FTS5 full-text search support.

Input: Part_One/, Part_Two/, Part_Three/, Part_Four/ directories with Article{n}-{range}.txt
Output: catechism.db - SQLite database with FTS5 indexes

Database schema:
- articles: metadata (file_path, part, section, chapter, article, paragraph range)
- article_content: full article text linked to article_id
- paragraphs: individual paragraphs for granular search
- article_fts: FTS5 index for articles
- paragraph_fts: FTS5 index for paragraphs
"""

import os
import re
import sqlite3
import sys


DB_FILE = "catechism.db"
PART_DIRS = ["Part_One", "Part_Two", "Part_Three", "Part_Four", "Prologue"]

# Known non-paragraph patterns (footnotes, cross-references, etc.)
MAX_PARA = 2865
MIN_TEXT_LEN = 30
PARA_RE = re.compile(r'^(\d{1,4})\s+(.+)$')
SHORT_CITATION_RE = re.compile(r"^[A-Z][a-z]+\s+.+\bDS\s+\d+")


def is_citation_line(text):
    """Heuristic: is this line citation/reference text rather than prose?"""
    low = text.lower()
    if low.startswith("cf.") or low.startswith("cf ") or low.startswith("cf."):
        return True
    if text.endswith(".") and len(text.split()) < 6:
        return True
    if SHORT_CITATION_RE.match(text) and len(text) < 130:
        return True
    return False


def is_paragraph_start(text):
    """Check if a line starting with a number is an actual paragraph."""
    # Exclude preprocessed footnote markers
    if text.startswith('[FOOTNOTE]'):
        return False
    # Very short lines (likely citations)
    if len(text) < MIN_TEXT_LEN:
        return False
    if is_citation_line(text):
        return False
    return True


def init_database(db_path):
    """Initialize the SQLite database and create tables."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    cur.executescript("""
        DROP TABLE IF EXISTS article_fts;
        DROP TABLE IF EXISTS paragraph_fts;
        DROP TABLE IF EXISTS articles;
        DROP TABLE IF EXISTS article_content;
        DROP TABLE IF EXISTS paragraphs;
        
        CREATE TABLE articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_path TEXT UNIQUE NOT NULL,
            part TEXT,
            section TEXT,
            chapter TEXT,
            article TEXT,
            paragraph_start INTEGER,
            paragraph_end INTEGER
        );
        
        CREATE TABLE article_content (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id INTEGER REFERENCES articles(id),
            content TEXT
        );
        
        CREATE TABLE paragraphs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id INTEGER REFERENCES articles(id),
            paragraph_num INTEGER,
            content TEXT
        );
        
        CREATE VIRTUAL TABLE article_fts USING fts5(content, content_rowid='id');
        CREATE VIRTUAL TABLE paragraph_fts USING fts5(content, content_rowid='id');
        
        CREATE INDEX IF NOT EXISTS idx_paragraphs_num ON paragraphs(paragraph_num);
    """)
    
    conn.commit()
    return conn


def parse_article_metadata(filepath):
    """Parse the metadata headers from an article file."""
    metadata = {
        'part': None,
        'section': None,
        'chapter': None,
        'article': None,
        'paragraph_start': None,
        'paragraph_end': None
    }
    
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('PART:'):
                metadata['part'] = line.split('PART:', 1)[1].strip()
            elif line.startswith('SECTION:'):
                metadata['section'] = line.split('SECTION:', 1)[1].strip()
            elif line.startswith('CHAPTER:'):
                metadata['chapter'] = line.split('CHAPTER:', 1)[1].strip()
            elif line.startswith('ARTICLE:'):
                metadata['article'] = line.split('ARTICLE:', 1)[1].strip()
            elif line.startswith('PARAGRAPH_START:'):
                metadata['paragraph_start'] = int(line.split('PARAGRAPH_START:', 1)[1].strip())
            elif line.startswith('PARAGRAPH_END:'):
                metadata['paragraph_end'] = int(line.split('PARAGRAPH_END:', 1)[1].strip())
            
            if all(v is not None for v in metadata.values()):
                break
    
    return metadata


def split_article_into_paragraphs(content, last_para_num=0, filename="<file>"):
    """Split article content into individual numbered paragraphs.

    A line starts a new paragraph only if the number is strictly greater than
    the previously accepted paragraph and the body is prose-like (not a
    citation/footnote line). Dropped candidates (out of sequence, junk) are
    logged with their line number inside the file.
    """
    paragraphs = []
    last_num = last_para_num
    current_para_num = None
    current_content = []
    n_line = 0

    for raw_line in content.split('\n'):
        n_line += 1
        stripped = raw_line.strip()
        if not stripped:
            if current_content and current_para_num is not None:
                paragraphs.append((current_para_num, ' '.join(current_content).strip()))
                last_num = current_para_num
                current_content = []
                current_para_num = None
            continue

        m = PARA_RE.match(stripped)
        if m and is_paragraph_start(m.group(2)):
            proposed_num = int(m.group(1))
            if 1 <= proposed_num <= MAX_PARA and proposed_num > last_num:
                if current_content and current_para_num is not None:
                    paragraphs.append((current_para_num, ' '.join(current_content).strip()))
                    last_num = current_para_num
                current_para_num = proposed_num
                current_content = [m.group(2)]
                continue
            # Dropped candidate: out of sequence / junk number.
            print(f"  [DROP] {filename} line {n_line}: paragraph {proposed_num} "
                  f"not in sequence (last accepted {last_num}); skipped")
            if current_para_num is not None:
                current_content.append(stripped)
            continue

        # Continuation of current paragraph or non-paragraph content
        current_content.append(stripped)

    # Flush last paragraph
    if current_content and current_para_num is not None:
        paragraphs.append((current_para_num, ' '.join(current_content).strip()))

    return paragraphs, current_para_num if current_para_num else last_num


def index_articles(conn, base_path):
    """Index all article files into the database."""
    cur = conn.cursor()
    
    total_articles = 0
    total_paragraphs = 0
    errors = []
    
    for part_dir_name in PART_DIRS:
        part_dir = os.path.join(base_path, part_dir_name)
        if not os.path.exists(part_dir):
            print(f"Warning: {part_dir} not found, skipping")
            continue
        
        print(f"Indexing {part_dir}...")
        files = sorted(os.listdir(part_dir))
        
        for filename in files:
            if not filename.endswith('.txt'):
                continue
            
            filepath = os.path.join(part_dir, filename)
            try:
                # Parse metadata
                metadata = parse_article_metadata(filepath)
                
                # Skip if metadata not fully parsed
                if metadata['part'] is None:
                    print(f"  Skipping {filename}: incomplete metadata")
                    errors.append(f"Incomplete metadata: {filename}")
                    continue
                
                # Insert into articles table
                cur.execute("""
                    INSERT OR REPLACE INTO articles 
                    (file_path, part, section, chapter, article, paragraph_start, paragraph_end)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    filepath,
                    metadata['part'],
                    metadata['section'],
                    metadata['chapter'],
                    metadata['article'],
                    metadata['paragraph_start'],
                    metadata['paragraph_end']
                ))
                article_id = cur.lastrowid
                
                # Read full content
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Remove metadata headers from content
                content_start = content.find('-' * 50)
                if content_start > 0:
                    content = content[content_start + 50:]
                    content = content.lstrip('\n')
                
                # Insert into article_content table
                cur.execute("""
                    INSERT INTO article_content (article_id, content)
                    VALUES (?, ?)
                """, (article_id, content))
                content_id = cur.lastrowid
                
                # Insert into FTS table
                cur.execute("""
                    INSERT INTO article_fts (rowid, content)
                    VALUES (?, ?)
                """, (content_id, content))
                
                # Split into paragraphs and index individually
                # Paragraphs are globally unique and contiguous by design,
                # so no cross-file dedup is applied: each file is indexed as-is.
                article_paragraphs, _ = split_article_into_paragraphs(content, 0, filename)
                last_indexed_para = None
                for para_num, para_content in article_paragraphs:
                    # Guard against duplicated numbers within a single file
                    if last_indexed_para is not None and para_num <= last_indexed_para:
                        print(f"  [DROP] {filename}: duplicate/out-of-order paragraph {para_num}; skipped")
                        continue
                    last_indexed_para = para_num
                    cur.execute("""
                        INSERT INTO paragraphs (article_id, paragraph_num, content)
                        VALUES (?, ?, ?)
                    """, (article_id, para_num, para_content))
                    para_id = cur.lastrowid

                    cur.execute("""
                        INSERT INTO paragraph_fts (rowid, content)
                        VALUES (?, ?)
                    """, (para_id, para_content))
                    total_paragraphs += 1
                
                total_articles += 1
                
            except Exception as e:
                print(f"  Error indexing {filename}: {e}")
                errors.append(f"{filename}: {str(e)}")
                continue
    
    conn.commit()
    
    return total_articles, total_paragraphs, errors


def test_search(conn):
    """Test the FTS search functionality."""
    cur = conn.cursor()
    
    print("\n=== FTS Search Tests ===")
    
    # Test article search
    cur.execute("""
        SELECT articles.id, articles.article, articles.paragraph_start, articles.paragraph_end
        FROM article_fts
        JOIN article_content ON article_content.id = article_fts.rowid
        JOIN articles ON articles.id = article_content.article_id
        WHERE article_fts MATCH 'love'
        LIMIT 3
    """)
    results = cur.fetchall()
    print(f"\nSearch 'love' in articles: {len(results)} results")
    for r in results[:3]:
        print(f"  Article #{r[0]}: {r[1]} (paras {r[2]}-{r[3]})")
    
    # Test paragraph search
    cur.execute("""
        SELECT paragraphs.paragraph_num, substr(paragraphs.content, 1, 100) as preview
        FROM paragraph_fts
        JOIN paragraphs ON paragraphs.id = paragraph_fts.rowid
        WHERE paragraph_fts MATCH 'grace'
        LIMIT 3
    """)
    results = cur.fetchall()
    print(f"\nSearch 'grace' in paragraphs: {len(results)} results")
    for r in results[:3]:
        print(f"  Para {r[0]}: {r[1]}...")


def main():
    if os.path.exists(DB_FILE):
        print(f"Removing existing {DB_FILE}")
        os.remove(DB_FILE)
    
    base_path = os.path.dirname(os.path.abspath(__file__))
    
    print(f"Initializing database: {DB_FILE}")
    conn = init_database(DB_FILE)
    
    print("Indexing articles...")
    total_articles, total_paragraphs, errors = index_articles(conn, base_path)
    
    conn.close()
    
    print(f"\n=== Indexing Complete ===")
    print(f"Total articles indexed: {total_articles}")
    print(f"Total paragraphs indexed: {total_paragraphs}")
    print(f"Database file size: {os.path.getsize(DB_FILE)} bytes ({os.path.getsize(DB_FILE) / 1024 / 1024:.2f} MB)")
    
    if errors:
        print(f"\nErrors encountered: {len(errors)}")
        for error in errors[:10]:
            print(f"  {error}")
        if len(errors) > 10:
            print(f"  ... and {len(errors) - 10} more")
    
    # Test FTS search
    print("\nTesting FTS search...")
    conn = sqlite3.connect(DB_FILE)
    test_search(conn)
    conn.close()


if __name__ == '__main__':
    main()
