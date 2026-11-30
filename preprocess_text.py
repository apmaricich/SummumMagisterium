#!/usr/bin/env python3
"""
Preprocess the Catechism text to make parsing more reliable.

Input:  Original_Texts/catechism_usccb.txt
Output: Original_Texts/catechism_preprocessed.txt

This step is deliberately minimal and safe:

- Normalizes line endings and trims trailing whitespace.
- Preserves the original line structure — it does NOT wrap real paragraph lines
  in [FOOTNOTE] markers (the previous version did this, which silently dropped
  real paragraphs) and does NOT split inline numbers such as "1985" out of prose
  (the previous version inserted spurious paragraph boundaries, e.g. turning
  "In 1985 I was able" into two lines starting with "1" and "985").

Paragraph detection, footnote exclusion and in-sequence validation are done
by parse_catechism.py, which reads this file directly.
"""

INPUT = "Original_Texts/catechism_usccb.txt"
OUTPUT = "Original_Texts/catechism_preprocessed.txt"


def preprocess(content):
    """Apply the preprocessing transform to the raw Catechism text."""
    lines = content.split("\n")
    result = []
    for raw in lines:
        result.append(raw.rstrip("\r").rstrip())
    return "\n".join(result)


def main():
    with open(INPUT, "r", encoding="utf-8") as f:
        content = f.read()

    preprocessed = preprocess(content)

    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(preprocessed)

    print(f"Preprocessed text written to {OUTPUT}")
    print(f"Original lines: {content.count(chr(10))}")
    print(f"Preprocessed lines: {preprocessed.count(chr(10))}")


if __name__ == "__main__":
    main()
