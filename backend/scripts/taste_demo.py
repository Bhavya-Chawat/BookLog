"""
Gives ONE account made-up ratings with a clear taste (loves one genre, dislikes
another), so you can watch the self-learning model work.

    docker compose exec api python scripts/taste_demo.py your_username
    docker compose exec api python scripts/taste_demo.py your_username --likes Mystery --dislikes Romance

Sign in on the website once first. The ratings are test data: they count in the
diary, reading goal and book averages. So outside Docker you have to say
--my-real-database. The API must be running, because its background worker does
the learning. To take the ratings out again:

    python backend/scripts/taste_demo.py your_username --remove --my-real-database
"""
import argparse
import json
import os
import random
import sys
import time
from datetime import date
from urllib.parse import urlparse

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(BACKEND, ".env"))

from app import taste  # noqa: E402
from app.database import db  # noqa: E402

PER_GENRE = 60   # ratings added for each of the two genres
SHOW = 3         # unrated books of each genre to predict afterwards
RECORDS = os.path.join(os.path.dirname(BACKEND), "backups")  # which entries were added (gitignored)


def record_path(user_id):
    host = urlparse(os.getenv("DATABASE_URL", "")).hostname
    return os.path.join(RECORDS, f"taste_demo_{host}_user{user_id}.json")


def remove(user_id):
    """
    Deletes the added entries (triggers restore book averages and goals) and
    resets this reader's model. Their own ratings are queued to be learned
    again; other past activity (shelves, hearts...) is not replayed.
    """
    path = record_path(user_id)
    if not os.path.exists(path):
        sys.exit(f"Nothing to remove: there is no record at {path}")
    with open(path, encoding="utf-8") as f:
        added = json.load(f)
    with db.cursor(system=True) as cur:
        cur.execute("DELETE FROM diary_entry WHERE user_id = %s AND entry_id = ANY(%s)", (user_id, added["entry_ids"]))
        gone = cur.rowcount
        cur.execute("DELETE FROM ml_event WHERE user_id = %s AND book_id = ANY(%s)", (user_id, added["book_ids"]))
        cur.execute("DELETE FROM ml_signal WHERE user_id = %s AND book_id = ANY(%s)", (user_id, added["book_ids"]))
        cur.execute("DELETE FROM user_model WHERE user_id = %s", (user_id,))
        cur.execute("UPDATE ml_event SET learned_at = NULL, predicted = NULL WHERE user_id = %s", (user_id,))
    os.remove(path)
    print(f"Removed {gone} test ratings and reset this reader's model.")


def books_in(cur, genre, without, user_id, limit):
    """Well-known books of one genre (and not the other) that have a vector and aren't logged."""
    cur.execute(
        """SELECT bs.book_id, bs.title FROM book_summary bs JOIN book_embedding e USING (book_id)
           WHERE %s = ANY(bs.genres) AND NOT %s = ANY(bs.genres) AND bs.cover_url IS NOT NULL
             AND NOT EXISTS (SELECT 1 FROM diary_entry d WHERE d.user_id = %s AND d.book_id = bs.book_id)
           ORDER BY bs.ratings_count DESC, bs.book_id LIMIT %s""",
        (genre, without, user_id, limit),
    )
    return cur.fetchall()


def waiting(user_id):
    with db.cursor(system=True) as cur:
        cur.execute("""SELECT (SELECT count(*) FROM ml_event WHERE user_id = %s AND learned_at IS NULL)
                            + (SELECT count(*) FROM ml_signal WHERE user_id = %s) AS n""", (user_id, user_id))
        return cur.fetchone()["n"]


def main():
    args = argparse.ArgumentParser(description="Add patterned test ratings to one account.")
    args.add_argument("username")
    args.add_argument("--likes", default="Fantasy")
    args.add_argument("--dislikes", default="Romance")
    args.add_argument("--remove", action="store_true", help="take the test ratings out again")
    args.add_argument("--my-real-database", action="store_true", help="allow this outside Docker")
    args = args.parse_args()
    if urlparse(os.getenv("DATABASE_URL", "")).hostname != "postgres" and not args.my_real_database:
        sys.exit("This works with made-up ratings. In Docker:\n"
                 "  docker compose exec api python scripts/taste_demo.py your_username\n"
                 "On a normal installation, add --my-real-database if you really want them in your own data.")

    rng = random.Random(7)
    with db.cursor(system=True) as cur:
        cur.execute("SELECT user_id FROM users WHERE username = %s", (args.username,))
        user = cur.fetchone()
        if not user:
            sys.exit(f"No account called {args.username}. Sign in at http://localhost:5175 once, then check "
                     "your username on your profile.")
        uid = user["user_id"]
    if args.remove:
        return remove(uid)
    if os.path.exists(record_path(uid)):
        sys.exit("This account already has test ratings. Use --remove first.")
    with db.cursor(system=True) as cur:
        liked = books_in(cur, args.likes, args.dislikes, uid, PER_GENRE + SHOW)
        disliked = books_in(cur, args.dislikes, args.likes, uid, PER_GENRE + SHOW)
        if min(len(liked), len(disliked)) < PER_GENRE + SHOW:
            sys.exit("Not enough books with vectors in those genres. Check the genre names, or wait for the "
                     "first-time build to finish: docker compose logs -f nlp")
        # alternate, so the model sees both kinds as it goes
        added = {"entry_ids": [], "book_ids": []}
        for good, bad in zip(liked[:PER_GENRE], disliked[:PER_GENRE]):
            for book, rating in ((good, rng.choice([4.5, 5.0])), (bad, rng.choice([1.5, 2.0]))):
                cur.execute("""INSERT INTO diary_entry (user_id, book_id, rating, date_read, is_liked)
                               VALUES (%s, %s, %s, %s, %s) RETURNING entry_id""",
                            (uid, book["book_id"], rating, date.today(), rating == 5.0))
                added["entry_ids"].append(cur.fetchone()["entry_id"])
                added["book_ids"].append(book["book_id"])
        # written before the commit: if this fails, nothing is added
        os.makedirs(RECORDS, exist_ok=True)
        with open(record_path(uid), "w", encoding="utf-8") as f:
            json.dump(added, f)
    print(f"Added {2 * PER_GENRE} test ratings: loves {args.likes}, dislikes {args.dislikes}.")

    print("Waiting for the model to learn them...", flush=True)
    for _ in range(120):
        if not waiting(uid):
            break
        time.sleep(1)
    else:
        sys.exit("Still waiting. Is the api container running? Check: docker compose logs api")

    with db.cursor(system=True) as cur:
        cur.execute("""SELECT count(*) AS n, avg(abs(rating - predicted)) AS model, avg(abs(rating - baseline)) AS average
                       FROM ml_event WHERE user_id = %s AND learned_at IS NOT NULL""", (uid,))
        r = cur.fetchone()
        trusted = taste.beats_average(cur, uid)
    print(f"\nAverage miss over {r['n']} ratings, each predicted before it was learned (lower is better)")
    print(f"  taste model        {r['model']:.2f} stars")
    print(f"  community average  {r['average']:.2f} stars")
    print(f"  The safeguard {'trusts the model' if trusted else 'keeps using the average'}.")

    print("\nBooks you have NOT rated (open them on the website to see the same numbers)")
    for genre, books in ((args.likes, liked[PER_GENRE:]), (args.dislikes, disliked[PER_GENRE:])):
        for book in books:
            p = taste.predict_rating(uid, book["book_id"])
            print(f"  {genre:<12} expected {p['rating']:.1f}  (average {p['community']:.1f}, from the {p['source']})  "
                  f"{book['title']}")


if __name__ == "__main__":
    main()
