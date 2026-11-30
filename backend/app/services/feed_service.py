"""
The learning feed behind Flips "For you".

Each page of the feed mixes:
  candidates   books close in meaning to books the reader loved, plus a random
               sample of well-rated books
  ranking      Thompson sampling over the reader's two online models, so the
               feed leans to what they like but keeps trying things
  exploration  every 4th book ignores the ranking, to learn something new
  no repeats   books shown in the last 30 days, logged or shelved are skipped
  why          each pick says why it is there

Feed actions are stored in MongoDB (feed_events) and taught to the model.
"""
from datetime import timedelta

import numpy as np

from app import mongo, nlp, taste
from app.database import db

EXPLORE_EVERY = 4
SEEN_DAYS = 30


def _signed_in_context(user_id):
    with db.cursor(system=True) as cur:
        cur.execute("""SELECT d.book_id, b.title, max(d.rating) AS rating, bool_or(d.is_liked) AS liked
                       FROM diary_entry d JOIN book b USING (book_id) WHERE d.user_id = %s
                       GROUP BY d.book_id, b.title ORDER BY max(d.created_at) DESC""", (user_id,))
        logged = cur.fetchall()
        cur.execute("""SELECT s.book_id, b.title, s.status FROM shelf s JOIN book b USING (book_id)
                       WHERE s.user_id = %s ORDER BY s.added_at DESC""", (user_id,))
        shelved = cur.fetchall()
        model = taste.load(cur, user_id)
        if model:  # rating predictions steer the feed only while they beat the average
            model["use_ratings"] = taste.beats_average(cur, user_id)
    loved = [(r["book_id"], f"which you rated {r['rating']:g}★" if r["rating"] and r["rating"] >= 4 else "which you liked")
             for r in logged if (r["rating"] or 0) >= 4 or r["liked"]][:8]
    loved += [(r["book_id"], "which you saved") for r in shelved][:4]
    titles = {r["book_id"]: r["title"] for r in logged + shelved}
    exclude = {r["book_id"] for r in logged + shelved}
    return loved, titles, exclude, model


def seen_ids(user_id):
    try:
        since = mongo.now() - timedelta(days=SEEN_DAYS)
        return set(mongo.get_db().feed_events.distinct("book_id", {"user_id": user_id, "ts": {"$gte": since}}))
    except Exception:
        return set()


def pick(viewer, limit, genre=None, exclude=()):
    """[{book_id, why, explore, match}] for the next page of the feed."""
    rng = np.random.default_rng()
    exclude = set(exclude)
    loved, titles, model = [], {}, None
    if viewer:
        loved, titles, read, model = _signed_in_context(viewer.user_id)
        exclude |= read | seen_ids(viewer.user_id)

    where = ["bs.cover_url IS NOT NULL"]
    params = []
    if genre:
        where.append("%s = ANY(bs.genres)")
        params.append(genre)
    sql = " AND ".join(where)
    with db.cursor() as cur:
        cur.execute(f"""SELECT bs.book_id FROM book_summary bs
                        WHERE {sql} AND bs.avg_rating >= 3.6 AND bs.ratings_count >= 10
                        ORDER BY random() LIMIT 250""", params)
        random_pool = [r["book_id"] for r in cur.fetchall()]

    # books near the ones the reader loved, remembering which book led to each
    because = {}
    anchors = [(b, w) for b, w in loved if nlp.vector_of(b) is not None]
    if anchors:
        rng.shuffle(anchors)
        for book_id, how in anchors[:5]:
            for other, sim in nlp.nearest(nlp.vector_of(book_id), 25, exclude=exclude | {book_id}):
                if sim > because.get(other, (0,))[0]:
                    because[other] = (sim, f"Similar in feel to {titles[book_id]}, {how}")

    candidates = [b for b in dict.fromkeys(list(because) + random_pool) if b not in exclude]
    if not candidates:
        return []
    with db.cursor() as cur:
        cur.execute(f"""SELECT bs.book_id, bs.authors[1] AS author, bs.avg_rating, bs.ratings_count
                        FROM book_summary bs WHERE bs.book_id = ANY(%s) AND {sql}""", [candidates] + params)
        info = {r["book_id"]: r for r in cur.fetchall()}
    candidates = [b for b in candidates if b in info]

    learned = bool(model and (model["ratings_seen"] or model["signals_seen"]))
    interest = taste.Online(model["interest_state"]).sample(rng) if model else None
    rating = taste.Online(model["rating_state"]).sample(rng) if model and model["use_ratings"] else None
    scores = {}
    for b in candidates:
        quality = (float(info[b]["avg_rating"]) - 3.5) * 0.4
        s = quality + rng.normal(0, 0.12)
        if model:
            x = taste.features(nlp.vector_of(b))
            s += float(x @ interest) + 1.5 * because.get(b, (0,))[0]
            if rating is not None:
                s += 0.6 * float(x @ rating)
        scores[b] = s

    ranked = sorted(candidates, key=scores.get, reverse=True)
    explore_pool = [b for b in random_pool if b in info and b not in because]
    rng.shuffle(explore_pool)
    out, used, authors = [], set(), set()

    def take(queue):
        for b in queue:
            if b not in used and info[b]["author"] not in authors:
                used.add(b)
                authors.add(info[b]["author"])
                return b
        return None

    while len(out) < limit:
        explore = viewer is not None and len(out) % EXPLORE_EVERY == EXPLORE_EVERY - 1
        b = take(explore_pool) if explore else None
        if b is None:
            explore = False
            b = take(ranked)
        if b is None:
            break
        if explore:
            why = "Something different, to learn more about your taste"
        elif b in because:
            why = because[b][1]
        elif learned:
            why = "Picked from what you have rated, saved and skipped"
        else:
            why = f"Well rated: {float(info[b]['avg_rating']):.1f}★ from {info[b]['ratings_count']:,} ratings"
        out.append({"book_id": b, "why": why, "explore": explore})
    return out


def record(viewer, book_id, action):
    """action: view (shown) | skip | dwell | open | like | save"""
    with db.cursor(system=True) as cur:
        cur.execute("SELECT 1 FROM book WHERE book_id = %s", (book_id,))
        if not cur.fetchone():
            return False
    try:
        events = mongo.get_db().feed_events
        # each action teaches the model once per book per day
        repeat = events.find_one({"user_id": viewer.user_id, "book_id": book_id, "action": action,
                                  "ts": {"$gte": mongo.now() - timedelta(days=1)}})
        events.insert_one({"user_id": viewer.user_id, "book_id": book_id, "action": action, "ts": mongo.now()})
    except Exception:
        repeat = None
    if action in taste.SIGNALS and not repeat:
        taste.learn_signal(viewer.user_id, book_id, action)
    return True
