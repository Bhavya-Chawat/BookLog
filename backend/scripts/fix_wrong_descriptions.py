"""
Fixes curated books whose description and cover came from the wrong Wikipedia
page (the nursery rhyme instead of the novel, sand dunes instead of Dune...).

    python backend/scripts/fix_wrong_descriptions.py fetch   # Wikipedia + Open Library -> data/description_fixes.json
    python backend/scripts/fix_wrong_descriptions.py apply   # update the database from that file (offline)

`apply` only changes a book that still has the wrong text, so it is safe to run
again. Book ids stay the same. Descriptions are from Wikipedia (CC BY-SA).
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import psycopg2
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
FIX_PATH = os.path.join(os.path.dirname(BACKEND), "data", "description_fixes.json")
USER_AGENT = "BookLog-student-project/1.0"
# How the wrong texts look
WRONG = re.compile(r"(may|could) refer to|is a celebrated book written by|nursery rhyme|^A dune is a landform|"
                   r"^In ancient Greek religion|^A curtain is a piece", re.I)

# catalogue title -> (author, Wikipedia article about the book)
BOOKS = {
    "One, Two, Buckle My Shoe": ("Agatha Christie", "One, Two, Buckle My Shoe (novel)"),
    "Partners in Crime": ("Agatha Christie", "Partners in Crime (short story collection)"),
    "The Big Four": ("Agatha Christie", "The Big Four (novel)"),
    "Nemesis": ("Agatha Christie", "Nemesis (Christie novel)"),
    "Endless Night": ("Agatha Christie", "Endless Night (novel)"),
    "Hickory Dickory Dock": ("Agatha Christie", "Hickory Dickory Dock (novel)"),
    "Destination Unknown": ("Agatha Christie", "Destination Unknown (novel)"),
    "Curtain": ("Agatha Christie", "Curtain (novel)"),
    "Inferno": ("Dan Brown", "Inferno (Brown novel)"),
    "Origin": ("Dan Brown", "Origin (Brown novel)"),
    "Wild Symphony": ("Dan Brown", "Wild Symphony"),
    "Dune": ("Frank Herbert", "Dune (novel)"),
    "Fantastic Beasts and Where to Find Them": ("J.K. Rowling", "Fantastic Beasts and Where to Find Them (book)"),
    "The Serpent's Shadow": ("Rick Riordan", "The Serpent's Shadow (Riordan novel)"),
}

# used when there is no trustworthy article
FALLBACK = {"Wild Symphony": "Wild Symphony is a 2020 picture book for children by American author Dan Brown, "
                             "in which Maestro Mouse introduces young readers to animal friends, with music to go with the story."}


def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=40) as resp:
                return json.load(resp)
        except Exception as e:
            print(f"    retry ({e})")
            time.sleep(4 * (attempt + 1))
    return None


def wikipedia_intro(article):
    q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                                "redirects": 1, "format": "json", "titles": article})
    data = get(f"https://en.wikipedia.org/w/api.php?{q}")
    if not data:
        return None
    text = next(iter(data["query"]["pages"].values())).get("extract") or ""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 1500:
        text = text[:1500].rsplit(". ", 1)[0] + "."
    return text or None


def open_library_cover(title, author):
    q = urllib.parse.urlencode({"title": title, "author": author, "fields": "title,cover_i,ratings_count", "limit": 10})
    docs = (get(f"https://openlibrary.org/search.json?{q}") or {}).get("docs", [])
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())  # noqa: E731
    same = [d for d in docs if d.get("cover_i") and norm(d.get("title", "")).startswith(norm(title))]
    if not same:
        return None
    best = max(same, key=lambda d: d.get("ratings_count") or 0)
    return f"https://covers.openlibrary.org/b/id/{best['cover_i']}-L.jpg"


def fetch():
    fixes = []
    for title, (author, article) in BOOKS.items():
        text = wikipedia_intro(article)
        # accept only text that is clearly about this author's book
        if not text or author.split()[-1] not in text or WRONG.search(text[:120]):
            if title not in FALLBACK:
                print(f"  SKIPPED {title}: no trustworthy article text")
                continue
            text, article = FALLBACK[title], None
        fixes.append({"title": title, "author": author, "article": article, "description": text,
                      "cover_url": open_library_cover(title, author)})
        print(f"  ok {title}: {text[:90]}...")
        time.sleep(1)
    with open(FIX_PATH, "w", encoding="utf-8") as f:
        json.dump(fixes, f, indent=1, ensure_ascii=False)
    print(f"{len(fixes)}/{len(BOOKS)} written to {FIX_PATH}")


def apply():
    load_dotenv(os.path.join(BACKEND, ".env"))
    url = os.getenv("DATABASE_ADMIN_URL") or os.getenv("DATABASE_URL")
    with open(FIX_PATH, encoding="utf-8") as f:
        fixes = json.load(f)
    changed = 0
    with psycopg2.connect(url) as conn, conn.cursor() as cur:
        for fix in fixes:
            cur.execute("""SELECT b.book_id, b.description FROM book b
                           JOIN book_author ba USING (book_id) JOIN author a USING (author_id)
                           WHERE b.title = %s AND a.name = %s""", (fix["title"], fix["author"]))
            row = cur.fetchone()
            if row and WRONG.search(row[1] or ""):
                cur.execute("UPDATE book SET description = %s, cover_url = COALESCE(%s, cover_url) WHERE book_id = %s",
                            (fix["description"], fix["cover_url"], row[0]))
                changed += 1
    print(f"Fixed {changed} book(s).")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command not in ("fetch", "apply"):
        sys.exit(__doc__)
    {"fetch": fetch, "apply": apply}[command]()
