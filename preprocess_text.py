#!/usr/bin/env python3
"""
Preprocess the Catechism text to make parsing more reliable.
Wraps footnote references in markers so they're distinguishable from actual paragraphs.
"""
import os
import re

INPUT = "Original_Texts/catechism_usccb.txt"
OUTPUT = "Original_Texts/catechism_preprocessed.txt"

# Known footnote patterns that get split onto their own lines
FOOTNOTES = [
    r'^(\d+)\s+(Cf\..+)$',
    r'^(\d+)\s+([A-Z][a-z]+ \d+:\d+.+)$',
    r'^(\d+)\s+(DS \d+.+)$',
    r'^(\d+)\s+(PG \d+,.+)$',
    r'^(\d+)\s+(PL \d+,.+)$',
    r'^(\d+)\s+(St\. .+)$',
    r'^(\d+)\s+(Council of .+)$',
    r'^(\d+)\s+([A-Z][a-z]+, .+)$',
    r'^(\d+)\s+(\(\d+\))\s*$',
]

def preprocess(content):
    """Wrap footnote references in markers to distinguish them from paragraph starts."""
    lines = content.split('\n')
    result = []
    for line in lines:
        stripped = line.strip()
        # Check if it's a footnote pattern (short lines that are clearly references)
        if len(stripped) < 100 and re.match(r'^\d+\s+([A-Z][a-z]+|\w+)', stripped):
            # Likely a footnote reference - wrap it
            result.append(f"[FOOTNOTE] {stripped}")
        else:
            # Insert newlines around inline paragraph numbers
            # Paragraph numbers appear inline in the text
            processed_line = re.sub(r'(?<!\s)(\d{2,4})\s+([A-Z])', r'\n\1 \2', line)
            result.append(processed_line)
    return '\n'.join(result)

if __name__ == "__main__":
    with open(INPUT, 'r', encoding='utf-8') as f:
        content = f.read()
    
    preprocessed = preprocess(content)
    
    with open(OUTPUT, 'w', encoding='utf-8') as f:
        f.write(preprocessed)
    
    print(f"Preprocessed text written to {OUTPUT}")
    print(f"Original lines: {content.count(chr(10))}")
    print(f"Preprocessed lines: {preprocessed.count(chr(10))}")
