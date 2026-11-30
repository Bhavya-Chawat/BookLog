"""
Tests for the NLP, self-learning model, learning feed and online book import.

Run against a COPY of the database that already has book vectors:
    DATABASE_URL=.../booklog_test MONGO_DB=booklog_test python backend/tests/test_features.py
Add --online to also look a book up on Open Library.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.chdir(os.path.dirname(HERE))

from dotenv import load_dotenv  # noqa: E402

os.environ["OPENAI_API_KEY"] = ""  # tests never call OpenAI
load_dotenv()
assert "booklog_test" in os.environ.get("DATABASE_URL", ""), "Run against booklog_test, not the real database"
assert os.environ.get("MONGO_DB") == "booklog_test", "Set MONGO_DB=booklog_test"

import numpy as np  # noqa: E402
from fastapi import Request  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import deps, mongo, nlp, taste  # noqa: E402
from app.database import current_viewer, db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import chat_service, online_books  # noqa: E402


async def fake_viewer(request: Request):
    uid = request.headers.get("X-Test-User")
    if not uid:
        current_viewer.set((0, "anon"))
        return None
    row = deps.ensure_user(uid, uid.replace("test_", "t_"), f"{uid}@example.test")
    v = deps.Viewer(row["user_id"], uid, row["username"], row["role"])
    current_viewer.set((v.user_id, v.role))
    return v


app.dependency_overrides[deps.viewer_optional] = fake_viewer
PASS = 0


def check(cond, msg):
    global PASS
    if not cond:
        raise AssertionError(msg)
    PASS += 1
    print(f"  ok  {msg}", flush=True)


def sql(query, *params):
    with db.cursor(system=True) as cur:
        cur.execute(query, params or None)
        return cur.fetchall() if cur.description else None


H = {"X-Test-User": "test_learner"}
sql("DELETE FROM users WHERE firebase_uid LIKE 'test_%%'")
for name in ("feed_events", "activity_logs"):
    mongo.get_db()[name].delete_many({})
client = TestClient(app)  # without startup events: the test drives the learner itself

# ---- NLP --------------------------------------------------------------------
n_books, n_vec = sql("SELECT count(*) n FROM book")[0]["n"], sql("SELECT count(*) n FROM book_embedding")[0]["n"]
check(n_vec >= 0.99 * n_books, f"book vectors cover the catalogue ({n_vec}/{n_books})")
v = nlp.vector_of(sql("SELECT book_id FROM book_embedding LIMIT 1")[0]["book_id"])
check(v.shape == (nlp.DIM,) and abs(float(np.linalg.norm(v)) - 1) < 1e-3, "vectors are 384 values of length 1")
themes = sql("""SELECT t.name, count(*) n FROM tag t JOIN book_tag USING (tag_id)
                WHERE t.tag_type = 'theme' GROUP BY 1""")
check(len(themes) == len(nlp.THEMES), f"all {len(nlp.THEMES)} themes are in use")
r = client.get("/discover/feeling", params={"q": "students learning magic at a school for wizards", "limit": 12}).json()
check(len(r) == 12 and sum(any(g in b["categories"] for g in ("Fantasy", "Young Adult", "Children's", "Paranormal")) for b in r) >= 8,
      "search by feeling finds fantasy for a magic-school request: " + "; ".join(b["title"] for b in r[:4]))
r = client.get("/discover/feeling", params={"q": "a detective investigates a brutal murder in a small town", "limit": 12}).json()
check(sum(any(g in b["categories"] for g in ("Mystery", "Thriller", "Crime", "Detective Fiction", "Murder Mystery", "True Crime")) for b in r) >= 8,
      "search by feeling finds crime books: " + "; ".join(b["title"] for b in r[:4]))
ask = {"q": "students learning magic at a school for wizards", "limit": 12}


def feeling_with(**filters):
    return client.get("/discover/feeling", params={**ask, **filters}).json()


r = feeling_with(genre="Romance")
check(len(r) == 12 and all("Romance" in b["categories"] for b in r),
      "search by feeling: genre filter still fills the page: " + "; ".join(b["title"] for b in r[:4]))
r = feeling_with(min_rating=4.5)
check(r and all(float(b["average_rating"]) >= 4.5 for b in r), "search by feeling: rating filter")
lang = sql("SELECT language FROM book WHERE language <> 'en' AND cover_url IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC LIMIT 1")
if lang:
    ids = [b["book_id"] for b in feeling_with(language=lang[0]["language"])]
    n = sql("SELECT count(*) n FROM book WHERE book_id = ANY(%s) AND language = %s", ids, lang[0]["language"])[0]["n"]
    check(ids and n == len(ids), f"search by feeling: language filter ({lang[0]['language']})")
r = feeling_with(genre="Romance", min_rating=4)
check(r and all("Romance" in b["categories"] and float(b["average_rating"]) >= 4 for b in r), "search by feeling: filters combine")
check(feeling_with(genre="No Such Genre") == [], "search by feeling: nothing qualifies, nothing is returned")
hp = sql("SELECT title FROM book WHERE title ILIKE 'Harry Potter%%' ORDER BY ratings_count DESC LIMIT 1")[0]["title"]
sim = client.get(f"/book/{hp}/similar").json()
check(len(sim) == 10 and all(b["title"] != hp for b in sim), "similar books: " + "; ".join(b["title"] for b in sim[:4]))
check("themes" in client.get(f"/book/{hp}").json(), "book page returns themes")

# a changed description gets a new vector through the queue
b = sql("SELECT book_id, description FROM book WHERE title = %s", hp)[0]
old = nlp.vector_of(b["book_id"]).copy()
sql("UPDATE book SET description = %s WHERE book_id = %s", "A cookbook of simple vegetarian soups.", b["book_id"])
while nlp.process_queue():
    pass
nlp.reset_cache()
taste.learn_pending()
check(float(old @ nlp.vector_of(b["book_id"])) < 0.999, "editing a description rebuilds its vector")
sql("UPDATE book SET description = %s WHERE book_id = %s", b["description"], b["book_id"])
while nlp.process_queue():
    pass

# ---- the model learns from nothing -------------------------------------------
m = taste.Online()
rng = np.random.default_rng(1)
truth = rng.normal(0, 1, taste.F)
test_x = [taste.features(nlp.vectors()[1][i]) for i in rng.integers(0, n_vec, 200)]
err = lambda: np.mean([abs(m.predict(x) - x @ truth) for x in test_x])  # noqa: E731
before = err()
for i in rng.integers(0, n_vec, 600):
    x = taste.features(nlp.vectors()[1][i])
    m.learn(x, x @ truth + rng.normal(0, 0.2))
check(err() < 0.35 * before, f"online learner recovers a hidden taste (error {before:.2f} -> {err():.2f})")
check(np.allclose(taste.Online(m.blob()).weights(), m.weights()), "model survives saving and loading")

me = client.get("/me", headers=H).json()
uid = me["user_id"]
while taste.learn_pending():
    pass
books = [x["book_id"] for x in client.get("/discover/browse", params={"genre": "Fantasy", "limit": 8}).json()["books"]]
check(client.get(f"/books/{books[7]}/prediction", headers=H).json() is None, "no prediction before the model has learned")
entries = [client.post("/diary", json={"book_id": x, "rating": 5}, headers=H).json() for x in books[:6]]
check(sql("SELECT count(*) n FROM ml_event WHERE user_id = %s AND learned_at IS NULL", uid)[0]["n"] == 6,
      "each rating queues a learning event in the same transaction")
first_base = sql("SELECT baseline FROM ml_event WHERE user_id = %s ORDER BY event_id LIMIT 1", uid)[0]["baseline"]
check(first_base is not None, "baseline excludes the new rating")
while taste.learn_pending():
    pass
check(taste.learn_pending() == 0 and sql("SELECT ratings_seen FROM user_model WHERE user_id = %s", uid)[0]["ratings_seen"] == 6,
      "every event is learned exactly once")
p = client.get(f"/books/{books[7]}/prediction", headers=H).json()
check(p and p["learned_from"] == 6 and 0.5 <= p["rating"] <= 5, f"prediction after learning: {p}")
check(p["rating"] >= p["community"] - 0.05, "a reader who gives 5s is predicted at or above the average")


def set_history(predicted_sql):
    sql(f"UPDATE ml_event SET predicted = {predicted_sql} WHERE user_id = %s", uid)
    return client.get(f"/books/{books[7]}/prediction", headers=H).json()


saved = sql("SELECT event_id, predicted FROM ml_event WHERE user_id = %s", uid)
worse = set_history("CASE WHEN rating > 3 THEN 0.5 ELSE 5 END")
check(worse["source"] == "average" and worse["rating"] == round(worse["community"], 1),
      "safeguard: a model doing worse than the average shows the average")
check(set_history("baseline")["source"] == "average", "safeguard: a tie also shows the average")
check(set_history("rating")["source"] == "model", "safeguard: a model doing better is shown")
for row in saved:
    sql("UPDATE ml_event SET predicted = %s WHERE event_id = %s", row["predicted"], row["event_id"])
client.patch(f"/diary/{entries[0]['entry_id']}", json={"review_text": "x" * 50}, headers=H)
client.patch(f"/diary/{entries[0]['entry_id']}", json={"rating": 5}, headers=H)
check(sql("SELECT count(*) n FROM ml_event WHERE user_id = %s", uid)[0]["n"] == 6, "an unchanged rating is not learned again")
acc = taste.accuracy()
check(acc["n"] >= 6 and acc["model_mae"] is not None and acc["average_mae"] is not None and "Not enough" in acc["verdict"],
      "accuracy report compares with the average and says when data is too small")
check(client.get("/admin/model", headers=H).status_code == 403, "model report is admin only")
check(client.get("/admin/ml", headers=H).status_code == 403, "machine learning page is admin only")
o = taste.overview()
mine = next(x for x in o["readers"] if x["username"] == me["username"])
with db.cursor(system=True) as cur:
    trusted = taste.beats_average(cur, uid)
check(mine["ratings_seen"] == 6 and mine["beats_average"] == trusted and mine["model_mae"] is not None,
      "machine learning page: the reader's row matches the safeguard")
check(len(o["themes"]) == len(nlp.THEMES) and o["pipeline"]["embedded"] > 0 and o["settings"]["min_ratings"] == 5,
      "machine learning page: themes, vectors and settings")
sql("UPDATE users SET role = 'admin' WHERE user_id = %s", uid)
page = client.get("/admin/ml", headers=H)
check(page.status_code == 200 and page.json()["accuracy"]["n"] >= 6, "machine learning page loads for an admin")
sql("UPDATE users SET role = 'reader' WHERE user_id = %s", uid)

# ---- learning feed -------------------------------------------------------------
page1 = client.get("/flips", params={"limit": 8}, headers=H).json()
ids1 = [x["book"]["book_id"] for x in page1]
check(len(ids1) == 8 and len(set(ids1)) == 8 and all(x["why"] for x in page1), "feed gives 8 books, each with a reason")
check(not set(ids1) & set(books[:6]), "feed skips books already logged")
check(sum(x["explore"] for x in page1) == 2, "every 4th pick explores")
check(any(x["why"].startswith("Similar in feel to") for x in page1), "reason names a book the reader loved")
for x in ids1:
    client.post("/flips/events", json={"book_id": x, "action": "view"}, headers=H)
page2 = client.get("/flips", params={"limit": 8}, headers=H).json()
check(not set(ids1) & {x["book"]["book_id"] for x in page2}, "books already shown are not repeated")
anon = client.get("/flips", params={"limit": 5}).json()
more = client.get("/flips", params={"limit": 5, "exclude": ",".join(str(x["book"]["book_id"]) for x in anon)}).json()
check(len(anon) == 5 and not {x["book"]["book_id"] for x in anon} & {x["book"]["book_id"] for x in more},
      "signed-out readers don't get repeats either")
def drain():
    while taste.learn_signals():
        pass


def signals():
    return sql("SELECT signals_seen FROM user_model WHERE user_id = %s", uid)[0]["signals_seen"]


def interest(book_id):
    state = sql("SELECT interest_state FROM user_model WHERE user_id = %s", uid)[0]["interest_state"]
    return taste.Online(state).predict(taste.features(nlp.vector_of(book_id)))


drain()
n = signals()
check(client.post("/flips/events", json={"book_id": ids1[0], "action": "open"}, headers=H).status_code == 204
      and signals() == n + 1, "opening a book from the feed teaches the model")
client.post("/flips/events", json={"book_id": ids1[0], "action": "open"}, headers=H)
check(signals() == n + 1, "the same action on the same book counts once a day")
check(client.post("/flips/events", json={"book_id": 999999999, "action": "open"}, headers=H).status_code == 404,
      "unknown book rejected")
check(client.post("/flips/events", json={"book_id": ids1[0], "action": "open"}).status_code == 401, "events need sign-in")


def queued():
    return sorted((r["source"], round(r["weight"], 2)) for r in sql("SELECT source, weight FROM ml_signal WHERE user_id = %s", uid))


def teaches(action, expected, label):
    drain()
    before = signals()
    action()
    got = queued()
    drain()
    check(got == sorted(expected) and signals() == before + len(expected), f"{label} teaches the model")


b1, b2, b3 = ids1[1], ids1[2], ids1[3]
teaches(lambda: client.put(f"/shelves/{b1}", json={"status": "want_to_read"}, headers=H),
        [("want_to_read", 0.7)], "Want to Read")
teaches(lambda: client.put(f"/shelves/{b1}", json={"status": "currently_reading"}, headers=H),
        [("currently_reading", 0.6)], "Reading Now")
teaches(lambda: client.put(f"/shelves/{b1}", json={"status": "currently_reading"}, headers=H),
        [], "(unchanged shelf: nothing) it only")
teaches(lambda: client.post("/diary", json={"book_id": b2, "rating": 1, "is_liked": False}, headers=H),
        [("rating", -1.0)], "a 1-star rating (counts against)")
teaches(lambda: client.post("/diary", json={"book_id": b3, "is_liked": True}, headers=H),
        [("liked", 1.0)], "a heart without stars")
teaches(lambda: client.post("/diary", json={"book_id": b3}, headers=H), [("reread", 0.8)], "a re-read")
teaches(lambda: client.post("/lists", json={"name": "learn", "book_ids": [b1]}, headers=H),
        [("list", 0.8)], "adding to a list")
author = sql("SELECT a.name FROM author a JOIN book_author USING (author_id) GROUP BY a.author_id HAVING count(*) >= 3 LIMIT 1")[0]["name"]
teaches(lambda: client.post("/author/follow", json={"author_name": author}, headers=H),
        [("author", 0.4)] * 3, "following an author")
teaches(lambda: client.put("/me/genres", json={"genres": ["Fantasy"]}, headers=H),
        [("genre", 0.3)] * 3, "a favourite genre")
teaches(lambda: client.put("/me/genres", json={"genres": ["Fantasy"]}, headers=H),
        [], "(saving the same genres: nothing) it only")
other = {"X-Test-User": "test_other"}
rev = client.post("/diary", json={"book_id": b2, "review_text": "A review"}, headers=other).json()
teaches(lambda: client.post(f"/reviews/{rev['entry_id']}/like", headers=H), [("review_like", 0.2)], "liking a review")
client.delete("/me", headers=other)

before = interest(books[0])
for x in books[1:6]:
    client.put(f"/shelves/{x}", json={"status": "want_to_read"}, headers=H)
drain()
check(interest(books[0]) > before, "shelving more fantasy raises interest in fantasy")

# ---- learning waits for the book's own vector ----------------------------------
drain()
no_vector = sql("""INSERT INTO book (title, language) VALUES ('Zz Test Book Without A Vector', 'en')
                   RETURNING book_id""")[0]["book_id"]
client.post("/diary", json={"book_id": no_vector, "rating": 5}, headers=H)
taste.learn_pending()
taste.learn_signals()
waiting = """SELECT (SELECT count(*) FROM ml_event WHERE book_id = %s AND learned_at IS NULL) AS ratings,
                    (SELECT count(*) FROM ml_signal WHERE book_id = %s) AS signals"""
row = sql(waiting, no_vector, no_vector)[0]
check(row["ratings"] == 1 and row["signals"] == 1, "a rating waits while its book has no vector")
nlp.embed_books([no_vector])
nlp.reset_cache()
taste.learn_pending()
drain()
row = sql(waiting, no_vector, no_vector)[0]
check(row["ratings"] == 0 and row["signals"] == 0, "and is learned once the vector exists")
sql("DELETE FROM book WHERE book_id = %s", no_vector)

# ---- chatbot conversation with a fake OpenAI (no credits used) ----------------
# ---- chatbot tools and online import -------------------------------------------
viewer = deps.Viewer(uid, "test_learner", me["username"], "reader")
current_viewer.set((uid, "reader"))
rows = chat_service.search_books_tool(viewer, {"meaning": "a slow, atmospheric ghost story in an old house", "limit": 8})
check(len(rows) == 8 and not {r["book_id"] for r in rows} & set(books[:6]),
      "chatbot search by meaning (skips read books): " + "; ".join(r["title"] for r in rows[:4]))
rows = chat_service.search_books_tool(viewer, {"meaning": "space adventure", "max_pages": 300, "min_rating": 4})
check(rows and all(r["page_count"] <= 300 and r["average_rating"] >= 4 for r in rows), "meaning search respects filters")
check(chat_service.find_title_tool({"title": hp})[0]["title"] == hp, "chatbot finds a title we have")
check(chat_service.find_title_tool({"title": "Zzyzx Quibble Nonexistent"}) == [], "and knows when we don't")

doc = {"title": "The Test Lighthouse Of Qorvia", "author_name": ["Testa Authorsson"], "cover_i": 12345,
       "first_publish_year": 2001, "subject": ["Fantasy", "Adventure"], "key": "", "ratings_average": 4.2, "ratings_count": 9}
book_id, created = online_books.add_to_catalogue(viewer, doc)
check(created and sql("SELECT count(*) n FROM book_author WHERE book_id = %s", book_id)[0]["n"] == 1, "a found book is added with its author")
check(online_books.add_to_catalogue(viewer, doc) == (book_id, False), "adding it again does not duplicate")
check(nlp.vector_of(book_id) is not None or (nlp.reset_cache() or nlp.vector_of(book_id)) is not None,
      "the new book is searchable by meaning at once")
check(sql("SELECT changed_by FROM audit_log WHERE table_name = 'book' ORDER BY audit_id DESC LIMIT 1")[0]["changed_by"] == uid,
      "audit log records who added it")
sql("DELETE FROM book WHERE book_id = %s", book_id)
check(online_books._similar("The Hobbit", "Hobbit: There and Back Again") > 0.8
      and online_books._similar("Dune", "Dune Messiah") < 0.8, "title matching is strict about sequels")

import json  # noqa: E402
from types import SimpleNamespace as NS  # noqa: E402


def call(name, **args):
    tc = NS(id=name, function=NS(name=name, arguments=json.dumps(args)))
    tc.model_dump = lambda: {"id": name, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
    return tc


def fake_openai(steps):
    """Plays the model's side: each step looks at the last tool result and returns the next tool call."""
    queue = list(steps)

    def create(messages, **_):
        last = json.loads(messages[-1]["content"]) if messages[-1]["role"] == "tool" else None
        return NS(choices=[NS(message=NS(content="", tool_calls=[queue.pop(0)(last)]))])
    return lambda: NS(chat=NS(completions=NS(create=create)))


real_client, real_search = chat_service._client, online_books.search_online
online_books.search_online = lambda title, author=None: doc  # no network here
chat_service._client = fake_openai([
    lambda _: call("find_title", title=doc["title"]),
    lambda res: call("find_book_online", title=doc["title"]) if res == [] else call("show_books", intro="BAD", books=[]),
    lambda res: call("show_books", intro="Found it", books=[
        {"book_id": res["books"][0]["book_id"], "reason": "what you asked for"}, {"book_id": 424242424, "reason": "invented"}]),
])
r = client.post("/chat/messages", json={"content": "find The Test Lighthouse Of Qorvia"}, headers=H).json()
check(r["reply"].startswith("Found it") and "I added “The Test Lighthouse Of Qorvia” to BookLog" in r["reply"]
      and len(r["books"]) == 1 and r["books"][0]["newly_added"] is True,
      "chat: missing book is looked up, added, shown as a new card; invented ids are dropped")
added = r["books"][0]["book_id"]
check(sql("SELECT count(*) n FROM book WHERE book_id = %s", added)[0]["n"] == 1, "chat: the card is a real database row")


def chat_after_adding(then):
    """Adds the test book again, then the model does `then` without showing its card."""
    sql("DELETE FROM book WHERE book_id = %s", added)
    chat_service._client = fake_openai([lambda _: call("find_book_online", title=doc["title"]), then])
    return client.post("/chat/messages", json={"content": "find it"}, headers=H)


def model_fails(_):
    raise RuntimeError("model unavailable")


r = chat_after_adding(model_fails)
body = r.json()
added = body["books"][0]["book_id"]
check(r.status_code == 200 and "I added “" in body["reply"] and body["books"][0]["newly_added"] is True,
      "chat: if the model fails after adding, the reader is still told and sees the card")
r = chat_after_adding(lambda res: call("show_books", intro="Try these", books=[])).json()
added = r["books"][0]["book_id"]
check("I added “" in r["reply"] and [b["book_id"] for b in r["books"]] == [added],
      "chat: an added book gets a card even if the model leaves it out")
saved_chat = client.get(f"/chat/sessions/{r['session_id']}", headers=H).json()
check("I added “" in saved_chat["messages"][-1]["content"], "chat: the notice stays in the history")
chat_service._client, online_books.search_online = real_client, real_search
check(client.post("/chat/messages", json={"content": "hi"}, headers=H).status_code == 503, "chat without a key says so (tests use no key)")
sql("DELETE FROM book WHERE book_id = %s", added)

if "--online" in sys.argv:
    found = online_books.search_online("The Left Hand of Darkness", "Le Guin")
    check(found and "Left Hand" in found["title"], f"Open Library lookup works: {found and found['title']}")
    check(online_books.search_online("qzxv plmokn wrtyu nonexistent book") is None, "no match returns nothing")

check(client.get("/me/export", headers=H).json()["feed_activity"], "export includes feed activity")
client.delete("/me", headers=H)
mongo.delete_user_data(uid)
check(sql("SELECT (SELECT count(*) FROM ml_event WHERE user_id = %s) + (SELECT count(*) FROM user_model WHERE user_id = %s) AS n",
          uid, uid)[0]["n"] == 0, "deleting the account removes its model and events")
print(f"\nALL {PASS} CHECKS PASSED")
