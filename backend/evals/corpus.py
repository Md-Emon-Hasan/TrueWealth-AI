"""Resolves retrieval goldens against the live Chroma corpus.

Gold chunks are never stored as Chroma row ids. A row id goes stale the moment the
index is rebuilt, and a stale gold set silently inflates or deflates recall. Instead a
golden case stores an ``anchor`` - a verbatim phrase from the book - and the gold set is
resolved at run time to the sha1 of every chunk containing that phrase. Rebuild the
index and the goldens still resolve to the same passages.
"""

import hashlib
import os
import re
import sqlite3

from app.core.config import DB_DIR

_WHITESPACE = re.compile(r"\s+")


def chunk_key(text):
    """Stable identity for a chunk, independent of Chroma row ids and of whitespace noise."""
    normalised = _WHITESPACE.sub(" ", (text or "")).strip().lower()
    return hashlib.sha1(normalised.encode("utf-8")).hexdigest()[:16]


def load_corpus(db_dir=None):
    """Every book chunk in the 'langchain' collection, as {chunk_key: text}.

    Conversation-memory rows live in the same sqlite file, so they are excluded by
    requiring the 'page' metadata key that only PDF-derived chunks carry.
    """
    db_dir = db_dir or DB_DIR
    path = os.path.join(db_dir, "chroma.sqlite3")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Chroma store not found at {path}")

    conn = sqlite3.connect(path)
    try:
        paged = {r[0] for r in conn.execute(
            "SELECT id FROM embedding_metadata WHERE key='page'"
        )}
        corpus = {}
        for row_id, text in conn.execute(
            "SELECT id, string_value FROM embedding_metadata WHERE key='chroma:document'"
        ):
            if row_id in paged and text:
                corpus[chunk_key(text)] = text
    finally:
        conn.close()
    return corpus


def resolve_gold(anchor, corpus):
    """Chunk keys whose text contains the anchor phrase, compared case-insensitively."""
    needle = _WHITESPACE.sub(" ", anchor).strip().lower()
    return {
        key for key, text in corpus.items()
        if needle in _WHITESPACE.sub(" ", text).strip().lower()
    }
