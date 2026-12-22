"""Deterministic, offline sentence segmentation.

Neural MT models translate best one sentence at a time. Argos Translate's
own splitters (Stanza, spaCy, MiniSBD) require PyTorch or may fetch data from
the network, so TypoGrammar Translate uses this rule-based splitter that
covers the supported languages (Latin, Cyrillic, Arabic, Japanese and
Chinese punctuation).
"""

from __future__ import annotations

import re

_TERMINATORS = ".!?…。！？؟۔"
_CJK_TERMINATORS = "。！？"
_CLOSERS = "\"'”’»)]}」』）】"

_CANDIDATE = re.compile(f"[{re.escape(_TERMINATORS)}]+[{re.escape(_CLOSERS)}]*")

ABBREVIATIONS = {
    # English
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc", "e.g", "i.e", "inc",
    "ltd", "co", "corp", "no", "fig", "approx", "dept", "est", "u.s", "u.k", "jan", "feb",
    "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "mt", "ft",
    # French / Spanish / Portuguese / Italian / German
    "mme", "mlle", "sra", "srta", "dra", "sig", "sgra", "z.b", "bzw", "usw", "ca", "nr",
    "s.a", "p.ex", "av", "pág", "pag", "art", "cap",
    # Russian
    "г", "гг", "т.е", "т.д", "т.п", "см", "др", "ул", "им",
}

MAX_SENTENCE_CHARS = 400


def _prev_word(text: str, end: int) -> str:
    start = end
    while start > 0 and not text[start - 1].isspace():
        start -= 1
    return text[start:end].rstrip(_TERMINATORS + _CLOSERS).lower()


def split_sentences(text: str) -> list[str]:
    """Split one paragraph into sentences. Whitespace-only input -> []."""
    if not text or not text.strip():
        return []
    sentences: list[str] = []
    start = 0
    n = len(text)
    for m in _CANDIDATE.finditer(text):
        end = m.end()
        token = m.group()
        if any(c in _CJK_TERMINATORS for c in token):
            boundary = True
        else:
            if end < n and not text[end].isspace():
                continue  # e.g. "3.14", "example.com", "a.b"
            j = end
            while j < n and text[j].isspace():
                j += 1
            if j < n and text[j].islower():
                continue
            boundary = True
            if token[0] == "." and len(token.rstrip(_CLOSERS)) == 1:
                word = _prev_word(text, m.start())
                if word in ABBREVIATIONS or (len(word) == 1 and word.isalpha()):
                    boundary = False
        if boundary:
            piece = text[start:end].strip()
            if piece:
                sentences.append(piece)
            start = end
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    out: list[str] = []
    for s in sentences:
        out.extend(_split_long(s))
    return out


def _split_long(sentence: str, limit: int = MAX_SENTENCE_CHARS) -> list[str]:
    """Break very long sentences at clause boundaries so nothing is truncated."""
    if len(sentence) <= limit:
        return [sentence]
    parts: list[str] = []
    rest = sentence
    while len(rest) > limit:
        window = rest[:limit]
        cut = -1
        for sep in ("; ", "؛ ", "；", ": ", "：", ", ", "，", "、", "، ", " "):
            idx = window.rfind(sep)
            if idx > limit // 3:
                cut = idx + len(sep)
                break
        if cut <= 0:
            cut = limit
        parts.append(rest[:cut].strip())
        rest = rest[cut:].lstrip()
    if rest.strip():
        parts.append(rest.strip())
    return [p for p in parts if p]
