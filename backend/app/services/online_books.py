"""
Books that aren't in the catalogue: look them up on Open Library
(openlibrary.org) and add them to PostgreSQL.

Only the title / author being searched is sent to Open Library. A book is
added only if it has a title, an author and a cover, matches what was asked
for, isn't adult-only and isn't already here. Each reader can add a few books
per day. The audit log records who triggered each addition.
"""
import difflib
import json
import re
import urllib.parse
import urllib.request
from datetime import timedelta

from app import mongo, nlp
from app.database import db

USER_AGENT = "BookLog-student-project/1.0"
DAILY_LIMIT = 10
BLOCKED_SUBJECTS = {"erotica", "erotic fiction", "smut", "explicit", "erotic stories"}
FIELDS = ("key,title,subtitle,author_name,first_publish_year,isbn,number_of_pages_median,"
          "ratings_average,ratings_count,cover_i,publisher,subject,language")
GENRES = {
    "fantasy": "Fantasy", "science fiction": "Science Fiction", "mystery": "Mystery",
    "detective and mystery stories": "Detective Fiction", "thriller": "Thriller", "thrillers": "Thriller",
    "suspense": "Thriller", "horror": "Horror", "romance": "Romance", "love stories": "Romance",
    "historical fiction": "Historical Fiction", "classics": "Classic", "classic literature": "Classic",
    "dystopias": "Dystopian", "adventure": "Adventure", "adventure stories": "Adventure",
    "young adult fiction": "Young Adult", "humor": "Humor", "poetry": "Poetry", "philosophy": "Philosophy",
    "biography": "Biography", "history": "History", "self-help": "Self-Help", "psychology": "Psychology",
    "business": "Business", "science": "Science", "technology": "Technology", "memoir": "Memoir",
    "crime": "Crime", "war stories": "War", "short stories": "Short Stories", "mythology": "Mythology",
}


class LookupFailed(Exception):
    pass


def _get(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.load(resp)
    except Exception as e:
        raise LookupFailed(f"Open Library could not be reached: {e}") from e


def _norm(text):
    text = re.split(r"[:(]", (text or "").lower())[0]  # ignore subtitles and series notes
    return " ".join(re.sub(r"[^\w]+", " ", re.sub(r"^(the|a|an) ", "", text.strip())).split())


def _similar(a, b):
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _author_matches(wanted, names):
    if not wanted:
        return True
    surname = _norm(wanted).split()[-1:] or [""]
    return any(surname[0] in _norm(n).split() for n in names)


def search_online(title, author=None):
    """The best acceptable Open Library match, or None."""
    params = {"title": title, "fields": FIELDS, "limit": 10}
    if author:
        params["author"] = author
    docs = _get("https://openlibrary.org/search.json?" + urllib.parse.urlencode(params)).get("docs", [])
    good = []
    for d in docs:
        subjects = {s.lower() for s in d.get("subject", [])}
        if (not d.get("title") or len(d["title"]) > 200 or not d.get("author_name") or not d.get("cover_i")
                or subjects & BLOCKED_SUBJECTS or _similar(title, d["title"]) < 0.8
                or not _author_matches(author, d["author_name"])):
            continue
        good.append(d)
    if not good:
        return None
    return max(good, key=lambda d: (round(_similar(title, d["title"]), 2), d.get("ratings_count") or 0))


def find_in_catalogue(cur, title, authors=(), isbn=None):
    """book_id of the same book if the catalogue already has it."""
    if isbn:
        cur.execute("SELECT book_id FROM book WHERE isbn = %s", (isbn,))
        row = cur.fetchone()
        if row:
            return row["book_id"]
    cur.execute("""SELECT book_id, title, authors FROM book_summary
                   WHERE lower(title) %% lower(%s) ORDER BY similarity(lower(title), lower(%s)) DESC LIMIT 25""",
                (title, title))
    for r in cur.fetchall():
        if _norm(r["title"]) == _norm(title) and (
                not authors or any(_author_matches(a, r["authors"]) for a in authors)):
            return r["book_id"]
    return None


def _quota_left(user_id):
    try:
        since = mongo.now() - timedelta(days=1)
        return DAILY_LIMIT - mongo.get_db().activity_logs.count_documents(
            {"type": "book_import", "user_id": user_id, "ts": {"$gte": since}})
    except Exception:
        return 0  # without the counter, don't add books


def _description(doc):
    value = None
    if doc.get("key", "").startswith("/works/"):
        try:
            value = _get(f"https://openlibrary.org{doc['key']}.json").get("description")
        except LookupFailed:
            pass
    if isinstance(value, dict):
        value = value.get("value")
    if isinstance(value, str):
        text = re.split(r"\n-{3,}|\n\*{3,}|\(\[source\]", value.replace("\r", ""))[0]
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
        text = re.sub(r"\s+", " ", text).strip()[:1500]
        if text:
            return text
    return None


def add_to_catalogue(viewer, doc):
    """Inserts an Open Library result. Returns (book_id, created)."""
    authors = [a.strip()[:200] for a in doc["author_name"][:3] if a and a.strip()]
    title = doc["title"].strip()
    isbn = next((i for i in doc.get("isbn", []) if len(i) == 13 and i.startswith(("978", "979"))), None)
    with db.cursor() as cur:
        existing = find_in_catalogue(cur, title, authors, isbn)
    if existing:
        return existing, False
    if _quota_left(viewer.user_id) <= 0:
        raise LookupFailed(f"You've reached today's limit of {DAILY_LIMIT} new books.")

    year = doc.get("first_publish_year")
    year = year if isinstance(year, int) and 0 <= year <= 2100 else None
    subjects = [s.lower() for s in doc.get("subject", [])]
    genres = list(dict.fromkeys(GENRES[s] for s in subjects if s in GENRES))[:4]
    description = _description(doc) or (f"{title} is a book by {authors[0]}"
                                        + (f", first published in {year}." if year else "."))
    pages = doc.get("number_of_pages_median")
    with db.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (_norm(title),))  # two readers, same book
        existing = find_in_catalogue(cur, title, authors, isbn)
        if existing:
            return existing, False
        cur.execute("SELECT 1 FROM book WHERE title = %s", (title,))
        if cur.fetchone():  # titles are unique here; same title by someone else
            title = f"{title} ({authors[0]})"[:500]
        publisher_id = None
        publisher = next((p.strip() for p in doc.get("publisher", []) if p and len(p.strip()) <= 200), None)
        if publisher:
            cur.execute("""INSERT INTO publisher (name) VALUES (%s) ON CONFLICT (name)
                           DO UPDATE SET name = EXCLUDED.name RETURNING publisher_id""", (publisher,))
            publisher_id = cur.fetchone()["publisher_id"]
        cur.execute(
            """INSERT INTO book (publisher_id, title, subtitle, isbn, language, description, pub_year,
                                 page_count, avg_rating, ratings_count, cover_url)
               VALUES (%s, %s, %s, %s, 'en', %s, %s, %s, %s, %s, %s) RETURNING book_id""",
            (publisher_id, title, (doc.get("subtitle") or "")[:500] or None, isbn, description, year,
             pages if pages and pages > 0 else None,
             round(min(max(doc.get("ratings_average") or 0, 0), 5), 2), doc.get("ratings_count") or 0,
             f"https://covers.openlibrary.org/b/id/{int(doc['cover_i'])}-L.jpg"),
        )
        book_id = cur.fetchone()["book_id"]
        for name in dict.fromkeys(authors):
            cur.execute("""INSERT INTO author (name) VALUES (%s) ON CONFLICT (name)
                           DO UPDATE SET name = EXCLUDED.name RETURNING author_id""", (name,))
            cur.execute("INSERT INTO book_author VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (cur.fetchone()["author_id"], book_id))
        for name in genres:
            cur.execute("""INSERT INTO genre (name) VALUES (%s) ON CONFLICT (name)
                           DO UPDATE SET name = EXCLUDED.name RETURNING genre_id""", (name,))
            cur.execute("INSERT INTO book_genre VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (cur.fetchone()["genre_id"], book_id))
    mongo.log_activity("book_import", user_id=viewer.user_id, book_id=book_id, source="openlibrary")
    try:
        nlp.embed_books([book_id])  # searchable by meaning at once
    except Exception as e:  # the nlp_queue will retry
        print(f"could not embed new book {book_id}: {e}")
    return book_id, True
