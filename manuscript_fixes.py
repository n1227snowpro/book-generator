"""
manuscript_fixes.py — formatting slips the AI writer makes in day-by-day books,
and the code that repairs them. Wording is never changed.

Used by book_generator_2.py (every build) and mcp_tools.py (qc, rebuild).
"""
from __future__ import annotations
import re
from copy import deepcopy

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DAY_TITLE_RE = re.compile(rf"^\s*({MONTHS})\s+(\d{{1,2}})\s*:\s*\S")
CHAPTER_STYLES = {"heading 1", "title"}

# A verse line opened with * but never closed:  *"Quote" — Ruth 4:15 (WEB)
# The generator then treats the body as part of the verse. (With the reference on
# its own line the generator closes the quote by itself, so that is not a fault.)
OPEN_STAR_VERSE_RE = re.compile(
    r'^(\s*)\*(["“][^*\n]*["”\'’])([ \t]*[—–-][^*\n]*\([A-Z]{2,5}\)[ \t]*)$', re.M)
# The quoted part of a verse line, up to the end or the dash before the reference
_VERSE_QUOTE_RE = re.compile(r'^(\s*\*?)("[^\n]*?")(?=\*?\s*(?:[—–-]|$))', re.M)


def is_chapter_style(para) -> bool:
    return (para.style.name or "").lower().strip() in CHAPTER_STYLES


def has_open_star_verse(text: str) -> bool:
    return bool(OPEN_STAR_VERSE_RE.search(text or ""))


def fix_doubled_quote(text: str) -> str:
    """'"...Jehovah.""' -> '"...Jehovah."' and '""Can a woman...' -> '"Can a woman...'
    — only when the extra mark has no partner (a quote inside a quote legitimately
    opens or closes with two)."""
    def one(m):
        q = m[2]
        # Two doubled marks in one verse: which one is extra is a judgement call
        if q.count('"') % 2 == 0 or q.count('""') > 1:
            return m[0]
        if q.endswith('""'):
            return m[1] + q[:-1]
        return m[1] + q[1:] if q.startswith('""') else m[0]
    return _VERSE_QUOTE_RE.sub(one, text or "")


def has_unbalanced_quote(text: str) -> bool:
    """A verse with a doubled mark that does not pair up, fixable or not."""
    return any('""' in m[2] and m[2].count('"') % 2 for m in _VERSE_QUOTE_RE.finditer(text or ""))


def tidy_manuscript(doc) -> list[str]:
    """Repair the document in place; return a line per repair."""
    fixes: list[str] = []
    paras = doc.paragraphs
    titles = [(p, m) for p in paras
              for m in [DAY_TITLE_RE.match(p.text)]
              if m and len(p.text) < 120 and "\n" not in p.text.strip()]
    styled = [(p, m) for p, m in titles if is_chapter_style(p)]

    # 1. Day titles that lost their heading style would run on from the day before.
    #    Needs a styled day to copy from, and skips days that already have a
    #    styled title (e.g. a typed table of contents).
    if styled:
        have = {(m[1], int(m[2])) for _, m in styled}
        sample = styled[0][0]
        for p, m in titles:
            key = (m[1], int(m[2]))
            if key in have:
                continue
            have.add(key)
            el = p._element
            if el.pPr is not None:
                el.remove(el.pPr)
            if sample._element.pPr is not None:
                el.insert(0, deepcopy(sample._element.pPr))
            src = next((r._element.rPr for r in sample.runs if r.text.strip()), None)
            for r in p.runs:
                if r._element.rPr is not None:
                    r._element.remove(r._element.rPr)
                if src is not None:
                    r._element.insert(0, deepcopy(src))
            fixes.append(f"{m[1]} {int(m[2])}: starts on its own page")

    # 2 + 3. Unclosed * before a verse, and a doubled closing quotation mark
    day = "Front matter"
    for p in paras:
        m = DAY_TITLE_RE.match(p.text)
        if m:
            day = f"{m[1]} {int(m[2])}"
            continue
        for r in p.runs:
            t = r.text
            if '"' not in t and "“" not in t:
                continue
            new = OPEN_STAR_VERSE_RE.sub(r"\1*\2*\3", t)
            if new != t:
                fixes.append(f"{day}: verse separated from the body text")
            new2 = fix_doubled_quote(new)
            if new2 != new:
                fixes.append(f"{day}: doubled quotation mark")
            if new2 != t:
                r.text = new2
    return fixes
