"""
NLP: turns every book into a "meaning vector" with a small language model that
runs on this computer (BAAI/bge-small-en-v1.5). Book text = title, authors,
genres, description and a few public reviews. Close vectors mean books that
feel alike, which powers search by feeling, "more like this", theme tags,
the chatbot and the taste model.

Vectors live in PostgreSQL (book_embedding) and are cached in memory as one
matrix, so a search over the whole catalogue is a single multiplication.
"""
import hashlib
import threading
import time

import numpy as np
from psycopg2.extras import execute_values

from app.database import db

MODEL_NAME = "BAAI/bge-small-en-v1.5"
DIM = 384
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

# theme name -> how a book with that theme is described
THEMES = {
    "Slow burn": "a novel where two characters fall in love very gradually as the tension between them slowly builds",
    "Found family": "lonely outsiders who become a chosen family and look after each other",
    "Growing up": "a young person growing up and discovering who they are",
    "Revenge": "a character consumed by revenge against those who wronged them",
    "War and survival": "people struggling to survive during a war",
    "Love and loss": "a story about grief, mourning and losing someone you love",
    "Forbidden love": "two people in love who are not allowed to be together",
    "Magic school": "students learning magic at a school for witches and wizards",
    "Political intrigue": "scheming, betrayal and struggles for political power",
    "Space exploration": "voyages through outer space and encounters with other worlds",
    "Dystopian society": "life under an oppressive government in a bleak future society",
    "Murder investigation": "a detective investigating a murder and uncovering the killer",
    "Family secrets": "long-buried family secrets that come to light across generations",
    "Self-discovery": "a personal journey of finding meaning and changing one's life",
    "Dark atmosphere": "a dark, brooding and unsettling atmosphere full of dread",
    "Light and uplifting": "a light, warm and uplifting feel-good read",
}
THEME_SHARE = 0.04     # a theme goes to roughly the closest 4% of the catalogue
MAX_THEMES_PER_BOOK = 3
# Most themes describe a story, so non-fiction only gets the ones below
NONFICTION_THEMES = {"War and survival", "Love and loss", "Political intrigue", "Self-discovery",
                     "Family secrets", "Space exploration"}
NONFICTION_GENRES = ["Biography", "Memoir", "Self-Help", "Business", "Psychology", "Science", "Popular Science",
                     "Technology", "History", "Philosophy", "Politics", "Economics", "Society", "Essays",
                     "Religion", "Spirituality", "Health", "True Crime", "Food", "Travel", "Art", "Music", "Film",
                     "Nature", "Sports"]
FICTION_GENRES = ["Fantasy", "Science Fiction", "Romance", "Mystery", "Thriller", "Horror", "Historical Fiction",
                  "Literary Fiction", "Dystopian", "Young Adult", "Adventure", "Detective Fiction", "Classic",
                  "Children's", "Magical Realism", "Gothic", "Paranormal", "Space Opera", "Crime"]

_model = None
_model_lock = threading.Lock()
_cache_lock = threading.Lock()
_cache = {}


def reset_cache():
    _cache.update(stamp=None, checked=0.0, ids=np.empty(0, dtype=int),
                  matrix=np.empty((0, DIM), np.float32), index={})


reset_cache()


def model():
    global _model
    with _model_lock:
        if _model is None:
            from fastembed import TextEmbedding
            _model = TextEmbedding(MODEL_NAME)
        return _model


def _unit(v):
    return v / np.clip(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9, None)


def embed(texts, batch_size=32):
    return _unit(np.array(list(model().embed(list(texts), batch_size=batch_size)), dtype=np.float32))


def embed_query(text):
    return embed([QUERY_PREFIX + text])[0]


# ---------------------------------------------------------------------
# Building vectors
# ---------------------------------------------------------------------
# Reviews: public accounts only. Demo accounts are skipped because their
# review text is preset and says nothing about the particular book.
BOOK_TEXT_SQL = """
    SELECT bs.book_id, bs.title, bs.authors, bs.genres, bs.description,
           ARRAY(SELECT left(d.review_text, 300) FROM diary_entry d JOIN users u USING (user_id)
                 WHERE d.book_id = bs.book_id AND length(d.review_text) > 40
                   AND NOT u.is_private AND left(u.firebase_uid, 5) <> 'demo_'
                 ORDER BY d.created_at DESC LIMIT 3) AS reviews
    FROM book_summary bs WHERE bs.book_id = ANY(%s) ORDER BY bs.book_id
"""


def book_text(row):
    parts = [f"{row['title']} by {', '.join(row['authors'])}.", f"Genres: {', '.join(row['genres'])}.",
             (row["description"] or "")[:1000]]
    if row["reviews"]:
        parts.append("Readers say: " + " ".join(row["reviews"]))
    return " ".join(p for p in parts if p)


def embed_books(book_ids):
    """(Re)builds vectors for these books; unchanged text is skipped. Returns how many were written."""
    if not book_ids:
        return 0
    with db.cursor(system=True) as cur:
        cur.execute(BOOK_TEXT_SQL, (list(book_ids),))
        rows = cur.fetchall()
        cur.execute("SELECT book_id, text_hash FROM book_embedding WHERE book_id = ANY(%s)", (list(book_ids),))
        old = {r["book_id"]: r["text_hash"] for r in cur.fetchall()}
    todo = []
    for r in rows:
        text = book_text(r)
        digest = hashlib.sha1(text.encode()).hexdigest()
        if old.get(r["book_id"]) != digest:
            todo.append((r["book_id"], text, digest))
    if not todo:
        return 0
    vecs = embed([t[1] for t in todo])
    with db.cursor(system=True) as cur:
        for (book_id, _, digest), v in zip(todo, vecs):
            cur.execute(
                """INSERT INTO book_embedding (book_id, vector, text_hash)
                   SELECT book_id, %s, %s FROM book WHERE book_id = %s
                   ON CONFLICT (book_id) DO UPDATE
                   SET vector = EXCLUDED.vector, text_hash = EXCLUDED.text_hash, updated_at = now()""",
                (v.tobytes(), digest, book_id),
            )
    _cache["checked"] = 0.0
    tag_themes([t[0] for t in todo], vecs)
    return len(todo)


def process_queue(limit=32):
    """Re-embeds books whose description or reviews changed."""
    with db.cursor(system=True) as cur:
        # until the first full build (scripts/build_nlp.py) there is nothing to keep up to date
        cur.execute("SELECT EXISTS (SELECT 1 FROM book_embedding) AS ready")
        if not cur.fetchone()["ready"]:
            return 0
        # taken off the queue first: a change that arrives while embedding queues the book again
        cur.execute("""DELETE FROM nlp_queue WHERE book_id IN (SELECT book_id FROM nlp_queue LIMIT %s)
                       RETURNING book_id""", (limit,))
        ids = [r["book_id"] for r in cur.fetchall()]
    if not ids:
        return 0
    try:
        embed_books(ids)
    except Exception:
        with db.cursor(system=True) as cur:
            cur.execute("INSERT INTO nlp_queue SELECT book_id FROM book WHERE book_id = ANY(%s) ON CONFLICT DO NOTHING",
                        (ids,))
        raise
    return len(ids)


# ---------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------
def build_themes():
    """Sets a cut-off per theme from the whole catalogue, then tags every book."""
    reset_cache()
    ids, matrix, _ = vectors()
    if not len(ids):
        return 0
    prompts = embed([QUERY_PREFIX + p for p in THEMES.values()])
    cut = np.quantile(matrix @ prompts.T, 1 - THEME_SHARE, axis=0)
    with db.cursor(system=True) as cur:
        for (name, prompt), threshold in zip(THEMES.items(), cut):
            cur.execute("""INSERT INTO tag (name, tag_type) VALUES (%s, 'theme')
                           ON CONFLICT (name, tag_type) DO UPDATE SET name = EXCLUDED.name RETURNING tag_id""", (name,))
            cur.execute("""INSERT INTO theme_rule VALUES (%s, %s, %s) ON CONFLICT (tag_id)
                           DO UPDATE SET prompt = EXCLUDED.prompt, threshold = EXCLUDED.threshold""",
                        (cur.fetchone()["tag_id"], prompt, float(threshold)))
    return tag_themes([int(i) for i in ids], matrix)


def tag_themes(book_ids, book_vectors):
    with db.cursor(system=True) as cur:
        cur.execute("""SELECT r.tag_id, r.prompt, r.threshold, t.name FROM theme_rule r
                       JOIN tag t USING (tag_id) ORDER BY r.tag_id""")
        rules = cur.fetchall()
        cur.execute("""SELECT bg.book_id FROM book_genre bg JOIN genre g USING (genre_id)
                       WHERE bg.book_id = ANY(%s) GROUP BY bg.book_id
                       HAVING bool_or(g.name = ANY(%s)) AND NOT bool_or(g.name = ANY(%s))""",
                    ([int(i) for i in book_ids], NONFICTION_GENRES, FICTION_GENRES))
        nonfiction = {r["book_id"] for r in cur.fetchall()}
    if not rules:
        return 0
    prompts = embed([QUERY_PREFIX + r["prompt"] for r in rules])
    margin = book_vectors @ prompts.T - np.array([r["threshold"] for r in rules])
    pairs = []
    for book_id, row in zip(book_ids, margin):
        for j in np.argsort(row)[::-1][:MAX_THEMES_PER_BOOK]:
            if row[j] >= 0 and (int(book_id) not in nonfiction or rules[j]["name"] in NONFICTION_THEMES):
                pairs.append((rules[j]["tag_id"], int(book_id)))
    with db.cursor(system=True) as cur:
        cur.execute("""DELETE FROM book_tag WHERE book_id = ANY(%s)
                       AND tag_id IN (SELECT tag_id FROM theme_rule)""", ([int(i) for i in book_ids],))
        if pairs:
            execute_values(cur, "INSERT INTO book_tag (tag_id, book_id) VALUES %s ON CONFLICT DO NOTHING", pairs)
    return len(pairs)


# ---------------------------------------------------------------------
# Searching
# ---------------------------------------------------------------------
def vectors():
    """(book_ids, matrix, {book_id: row}), reloaded when the table changes."""
    with _cache_lock:
        if time.monotonic() - _cache["checked"] > 20:
            with db.cursor(system=True) as cur:
                cur.execute("SELECT count(*) AS n, max(updated_at) AS t FROM book_embedding")
                s = cur.fetchone()
                stamp = (s["n"], s["t"])
                if stamp != _cache["stamp"]:
                    cur.execute("SELECT book_id, vector FROM book_embedding ORDER BY book_id")
                    rows = cur.fetchall()
                    ids = np.array([r["book_id"] for r in rows], dtype=int)
                    matrix = (np.frombuffer(b"".join(bytes(r["vector"]) for r in rows), np.float32).reshape(-1, DIM)
                              if rows else np.empty((0, DIM), np.float32))
                    _cache.update(stamp=stamp, ids=ids, matrix=matrix, index={int(b): i for i, b in enumerate(ids)})
            _cache["checked"] = time.monotonic()
        return _cache["ids"], _cache["matrix"], _cache["index"]


def vector_of(book_id):
    _, matrix, index = vectors()
    i = index.get(book_id)
    return None if i is None else matrix[i]


def nearest(query_vector, limit=20, exclude=(), only=None):
    """[(book_id, similarity)] closest to the vector."""
    ids, matrix, _ = vectors()
    if not len(ids):
        return []
    scores = matrix @ query_vector
    keep = np.ones(len(ids), bool)
    if exclude:
        keep &= ~np.isin(ids, list(exclude))
    if only is not None:
        keep &= np.isin(ids, list(only))
    idx = np.flatnonzero(keep)
    if len(idx) > limit:
        idx = idx[np.argpartition(scores[idx], -limit)[-limit:]]
    idx = idx[np.argsort(scores[idx])[::-1]]
    return [(int(ids[i]), float(scores[i])) for i in idx]
