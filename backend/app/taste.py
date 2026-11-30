"""
Self-learning taste model.

Nothing is trained in advance. Every reader starts with an empty model that
updates one example at a time (online Bayesian linear regression):

  rating model    learns how far a reader's rating lands from the community
                  average, from the book's meaning vector
  interest model  learns from everything else the reader does: hearts, ratings,
                  re-reads, shelves, lists, followed authors, favourite genres,
                  review likes (queued by triggers, see migration 007) and feed
                  behaviour (open, long look, quick skip)

For each new rating the model predicts BEFORE it learns from it. Comparing
those predictions with "just use the average rating" gives a running accuracy
check on ratings the model had not seen.

The 384-value book vector is reduced to 24 values with a fixed random
projection so that a few ratings are enough to learn something.
"""
import numpy as np

from app import nlp
from app.database import db

K = 24
F = K + 1    # + bias: is this reader generous or strict?
PRIOR = 4.0  # strength of "assume no personal difference" before there is evidence
_PROJECTION = np.random.default_rng(7).standard_normal((nlp.DIM, K)) / np.sqrt(K)

# how much each feed action says about interest. Saving puts the book on a shelf,
# so the database trigger teaches that one.
SIGNALS = {"open": 0.7, "dwell": 0.3, "skip": -0.4}
MIN_RATINGS = 5  # no prediction is shown before this many learned ratings


def features(book_vector):
    x = np.zeros(F)
    if book_vector is not None:
        z = book_vector.astype(np.float64) @ _PROJECTION
        x[:K] = z / max(np.linalg.norm(z), 1e-9)
    x[-1] = 1.0
    return x


class Online:
    """Keeps A = prior*I + sum(x x') and b = sum(x y); weights = A^-1 b."""

    def __init__(self, blob=None):
        if blob:
            flat = np.frombuffer(bytes(blob), np.float64)
            self.A, self.b = flat[:F * F].reshape(F, F).copy(), flat[F * F:].copy()
        else:
            self.A, self.b = np.eye(F) * PRIOR, np.zeros(F)

    def learn(self, x, y):
        self.A += np.outer(x, x)
        self.b += x * y

    def weights(self):
        return np.linalg.solve(self.A, self.b)

    def predict(self, x):
        return float(x @ self.weights())

    def sample(self, rng, spread=0.6):
        """Thompson sampling: one plausible set of weights. Less data means more variety."""
        cov = np.linalg.inv(self.A)
        return rng.multivariate_normal(self.weights(), spread ** 2 * (cov + cov.T) / 2)

    def blob(self):
        return np.concatenate([self.A.ravel(), self.b]).tobytes()


def load(cur, user_id, lock=False):
    cur.execute("INSERT INTO user_model (user_id) SELECT user_id FROM users WHERE user_id = %s ON CONFLICT DO NOTHING",
                (user_id,))
    cur.execute("SELECT * FROM user_model WHERE user_id = %s" + (" FOR UPDATE" if lock else ""), (user_id,))
    return cur.fetchone()


def clip(r):
    return float(min(5.0, max(0.5, r)))


def learn_pending(limit=200):
    """Learns queued ratings in order, each exactly once. Returns how many."""
    ids, _, _ = nlp.vectors()  # loaded before the transaction below
    if not len(ids):
        return 0  # without book vectors there is nothing to learn from; events wait
    ready = [int(i) for i in ids]  # a rating waits until its own book has a vector
    done = 0
    with db.cursor(system=True) as cur:
        cur.execute("""SELECT event_id, user_id, book_id, rating, baseline FROM ml_event
                       WHERE learned_at IS NULL AND book_id = ANY(%s)
                       ORDER BY event_id LIMIT %s FOR UPDATE SKIP LOCKED""", (ready, limit))
        for e in cur.fetchall():
            row = load(cur, e["user_id"], lock=True)
            m, x = Online(row["rating_state"]), features(nlp.vector_of(e["book_id"]))
            base = float(e["baseline"] or 3.5)
            guess = clip(base + m.predict(x))          # predict first ...
            m.learn(x, float(e["rating"]) - base)      # ... then learn
            cur.execute("""UPDATE user_model SET rating_state = %s, ratings_seen = ratings_seen + 1, updated_at = now()
                           WHERE user_id = %s""", (m.blob(), e["user_id"]))
            cur.execute("UPDATE ml_event SET predicted = %s, learned_at = now() WHERE event_id = %s",
                        (guess, e["event_id"]))
            done += 1
    return done


def _learn_interest(cur, user_id, book_id, weight):
    row = load(cur, user_id, lock=True)
    if not row:
        return
    m = Online(row["interest_state"])
    m.learn(features(nlp.vector_of(book_id)), weight)
    cur.execute("""UPDATE user_model SET interest_state = %s, signals_seen = signals_seen + 1, updated_at = now()
                   WHERE user_id = %s""", (m.blob(), user_id))


def learn_signal(user_id, book_id, action):
    """A feed action, learned straight away."""
    nlp.vectors()
    with db.cursor(system=True) as cur:
        _learn_interest(cur, user_id, book_id, SIGNALS[action])


def learn_signals(limit=200):
    """Learns queued signals (hearts, shelves, lists...), each exactly once."""
    ready = [int(i) for i in nlp.vectors()[0]]
    if not ready:
        return 0
    with db.cursor(system=True) as cur:
        cur.execute("""DELETE FROM ml_signal WHERE signal_id IN
                         (SELECT signal_id FROM ml_signal WHERE book_id = ANY(%s)
                          ORDER BY signal_id LIMIT %s FOR UPDATE SKIP LOCKED)
                       RETURNING signal_id, user_id, book_id, weight""", (ready, limit))
        rows = sorted(cur.fetchall(), key=lambda r: r["signal_id"])
        for r in rows:
            _learn_interest(cur, r["user_id"], r["book_id"], r["weight"])
    return len(rows)


def beats_average(cur, user_id):
    """
    The safeguard: has this reader's model been closer than "just use the
    average" on its own earlier predictions (each made before it learned that
    rating)? Ties don't count. It keeps learning either way, so it can earn or
    lose this at any time.
    """
    cur.execute("""SELECT sum((rating - predicted) ^ 2) AS model, sum((rating - baseline) ^ 2) AS average
                   FROM ml_event WHERE user_id = %s AND learned_at IS NOT NULL""", (user_id,))
    r = cur.fetchone()
    return r["model"] is not None and r["model"] < r["average"]


def predict_rating(user_id, book_id, min_ratings=MIN_RATINGS):
    """The model's guess for a book, or None until it has seen enough ratings."""
    v = nlp.vector_of(book_id)
    with db.cursor(system=True) as cur:
        cur.execute("""SELECT m.rating_state, m.ratings_seen, b.avg_rating, b.ratings_count
                       FROM user_model m CROSS JOIN book b WHERE m.user_id = %s AND b.book_id = %s""",
                    (user_id, book_id))
        r = cur.fetchone()
        if v is None or not r or r["ratings_seen"] < min_ratings:
            return None
        trusted = beats_average(cur, user_id)
    base = float(r["avg_rating"]) if r["ratings_count"] else 3.5
    guess = clip(base + Online(r["rating_state"]).predict(features(v))) if trusted else clip(base)
    return {"rating": round(guess, 1), "community": round(base, 2), "learned_from": r["ratings_seen"],
            "source": "model" if trusted else "average"}


def overview(limit=50):
    """Everything the admin "Machine learning" page shows: live numbers behind each ML part."""
    out = {"accuracy": accuracy()}
    with db.cursor(system=True) as cur:
        cur.execute("""SELECT (SELECT count(*) FROM book_embedding) AS embedded, (SELECT count(*) FROM book) AS books,
                              (SELECT count(*) FROM nlp_queue) AS books_waiting,
                              (SELECT count(*) FROM ml_event WHERE learned_at IS NULL) AS ratings_waiting,
                              (SELECT count(*) FROM ml_signal) AS signals_waiting""")
        out["pipeline"] = cur.fetchone()
        cur.execute("""SELECT t.name, r.prompt, count(bt.book_id) AS books FROM theme_rule r
                       JOIN tag t USING (tag_id) LEFT JOIN book_tag bt USING (tag_id)
                       GROUP BY t.tag_id, t.name, r.prompt ORDER BY books DESC, t.name""")
        out["themes"] = cur.fetchall()
        # one row per reader whose model has learned something; same test as beats_average()
        cur.execute("""
            SELECT u.username, left(u.firebase_uid, 5) = 'demo_' AS demo, m.ratings_seen, m.signals_seen,
                   round(avg(abs(e.rating - e.predicted)), 3) AS model_mae,
                   round(avg(abs(e.rating - e.baseline)), 3)  AS average_mae,
                   coalesce(sum((e.rating - e.predicted) ^ 2) < sum((e.rating - e.baseline) ^ 2), false) AS beats_average
            FROM user_model m JOIN users u USING (user_id)
            LEFT JOIN ml_event e ON e.user_id = m.user_id AND e.learned_at IS NOT NULL
            GROUP BY u.user_id, u.username, u.firebase_uid, m.ratings_seen, m.signals_seen
            ORDER BY demo, m.ratings_seen DESC, u.username LIMIT %s""", (limit,))
        out["readers"] = [{**r, **{k: None if r[k] is None else float(r[k]) for k in ("model_mae", "average_mae")}}
                          for r in cur.fetchall()]
    out["settings"] = {"language_model": nlp.MODEL_NAME, "vector_size": nlp.DIM, "model_size": K,
                       "min_ratings": MIN_RATINGS, "feed_signals": SIGNALS}
    return out


def accuracy():
    """Running accuracy on ratings predicted before they were learned."""
    with db.cursor(system=True) as cur:
        cur.execute(
            """
            SELECT count(*) AS n,
                   avg(abs(rating - predicted))          AS model_mae,
                   sqrt(avg((rating - predicted) ^ 2))   AS model_rmse,
                   avg(abs(rating - baseline))           AS average_mae,
                   sqrt(avg((rating - baseline) ^ 2))    AS average_rmse
            FROM ml_event WHERE learned_at IS NOT NULL
            """
        )
        out = dict(cur.fetchone())
        cur.execute("""SELECT count(*) AS readers, coalesce(sum(ratings_seen), 0) AS ratings,
                              coalesce(sum(signals_seen), 0) AS signals FROM user_model""")
        out.update(cur.fetchone())
        cur.execute("SELECT count(*) AS pending FROM ml_event WHERE learned_at IS NULL")
        out.update(cur.fetchone())
        cur.execute("SELECT count(*) AS embedded, (SELECT count(*) FROM book) AS books FROM book_embedding")
        out.update(cur.fetchone())
    out = {k: (round(float(v), 4) if k.endswith(("mae", "rmse")) and v is not None else v) for k, v in out.items()}
    if out["n"] < 100:
        out["verdict"] = "Not enough new ratings yet to judge (needs about 100)."
    elif out["model_rmse"] < out["average_rmse"]:
        out["verdict"] = "The model is currently more accurate than the average rating."
    else:
        out["verdict"] = "The model is not yet more accurate than the average rating."
    return out
