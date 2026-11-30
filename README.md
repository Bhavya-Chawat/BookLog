<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/hero-mobile.svg">
  <img src="docs/images/story/hero.svg" alt="BookLog: a dog-eared book is a loved book. A shaggy dog reads while a book-dachshund trots past." width="100%">
</picture>

<p align="center">
  <b>A social book diary and recommendation system that learns your taste.</b><br>
  <i>DBMS course project (CD252IA), Department of ISE, RV College of Engineering, by Archit Patil and Bhavya Chawat.</i>
</p>

<p align="center">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-C42B20?style=for-the-badge&logo=postgresql&logoColor=F3F3E9">
  <img alt="Neo4j" src="https://img.shields.io/badge/Neo4j-C42B20?style=for-the-badge&logo=neo4j&logoColor=F3F3E9">
  <img alt="MongoDB" src="https://img.shields.io/badge/MongoDB-C42B20?style=for-the-badge&logo=mongodb&logoColor=F3F3E9">
  <br>
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-2B6786?style=for-the-badge&logo=fastapi&logoColor=F3F3E9">
  <img alt="React 19" src="https://img.shields.io/badge/React_19-2B6786?style=for-the-badge&logo=react&logoColor=F3F3E9">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-2B6786?style=for-the-badge&logo=docker&logoColor=F3F3E9">
</p>

<p align="center">
  <a href="#quick-start"><img src="docs/images/story/btn-start.svg" alt="Quick start" height="40"></a> &nbsp; <a href="#setup"><img src="docs/images/story/btn-setup.svg" alt="Setup" height="40"></a> &nbsp; <a href="#machine-learning-seeing-it-work"><img src="docs/images/story/btn-learning.svg" alt="Machine learning" height="40"></a> &nbsp; <a href="docs/USER_GUIDE.md"><img src="docs/images/story/btn-guide.svg" alt="User guide" height="40"></a> &nbsp; <a href="docs/BookLog_User_Guide.pdf"><img src="docs/images/story/btn-pdf.svg" alt="PDF manual" height="40"></a>
</p>

Log books with ratings and reviews, keep shelves and ranked lists, follow other readers, swap takes and messages, get recommendations that explain themselves, and ask a chatbot for books in plain language. Admins get moderation tools and time-frame analytics that show the SQL behind every number.

**Stack:** PostgreSQL 15+ (main database) · Neo4j 5 (social graph) · MongoDB (documents and logs) · FastAPI (Python) · React 19 + Vite + Tailwind · Firebase Auth (Google sign-in) · OpenAI (chatbot)

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/chapter-start-mobile.svg">
  <img src="docs/images/story/chapter-start.svg" alt="Chapter 01: open the book. One file to set up, two ways to run it." width="100%">
</picture>

## Quick start

**1. Get the project** (or on GitHub press **Code → Download ZIP** and extract it)

```powershell
git clone https://github.com/Bhavya-Chawat/BookLog.git
```

**2. Double-click `setup.bat`** and pick your way. It explains every step and asks for what it needs.

<table>
<tr>
<th width="50%">1 &nbsp; Normal setup</th>
<th width="50%">2 &nbsp; Docker setup</th>
</tr>
<tr>
<td valign="top">You install Python, Node.js, PostgreSQL, Neo4j and MongoDB.<br><br>Then <code>run.bat</code><br>➜ <b>http://localhost:5173</b></td>
<td valign="top">You install only <b>Docker Desktop</b>. Everything else comes inside Docker.<br><br>Setup starts it, and later <code>run.bat</code> does<br>➜ <b>http://localhost:5175</b></td>
</tr>
</table>

> [!TIP]
> Browsing and searching need no keys. Sign-in needs the Firebase key file, and the chatbot also needs an OpenAI key. See [Setup](#setup) for where they go.

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/chapter-look-mobile.svg">
  <img src="docs/images/story/chapter-look.svg" alt="Chapter 02: take a peek at real pages from the app" width="100%">
</picture>

## Take a look

<table>
<tr>
<td width="50%"><img src="docs/images/screen-feeling.png" alt="Search by feeling"><p align="center"><b>Search by feeling</b><br>Describe the story you want</p></td>
<td width="50%"><img src="docs/images/screen-book.png" alt="A book page"><p align="center"><b>Book pages</b><br>Moods, themes, reviews and similar books</p></td>
</tr>
<tr>
<td width="50%"><img src="docs/images/screen-explore.png" alt="Explore filtered by the Cosy mood"><p align="center"><b>Explore</b><br>Filter by mood, genre, decade, length and rating</p></td>
<td width="50%"><img src="docs/images/screen-flips.png" alt="The Flips feed"><p align="center"><b>Flips</b><br>One book per screen, with why it was picked</p></td>
</tr>
</table>

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/chapter-shelves-mobile.svg">
  <img src="docs/images/story/chapter-shelves.svg" alt="Chapter 03: our shelves" width="100%">
</picture>

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/shelf-mobile.svg">
  <img src="docs/images/story/shelf.svg" alt="Find, track, share, learn and ask, shown by five reading animals" width="100%">
</picture>

## Features at a glance

### 🔎 Find
- **Catalogue of ~24,900 books (1,390 in Technology)** with covers, authors, genres and publishers. Typo-tolerant live search (PostgreSQL `pg_trgm`) and a Ctrl+K palette.
- **Search by feeling filters**: genre, language and minimum rating also work when searching by meaning.
- **Moods**: every book is tagged Dark, Cosy, Funny, Tense, Inspiring… (rules + trigger in SQL), and Explore filters by mood.
- **Explore**, home page discovery, a reader quiz, and **Year in books** stats for every reader.
- **Data fix**: 14 curated books had text from the wrong Wikipedia page. `backend/scripts/fix_wrong_descriptions.py apply` corrects them (both setups run it; run it after `seed_from_csv.py` too).

### 📖 Track
- **Diary**: half-star ratings, reviews, likes and re-reads. **Shelves** (Want to Read, Reading Now), **yearly reading goal**, **ranked lists** you can re-order.

### 💬 Share
- **Social**: follow readers and authors, activity feed, people you may know, taste match % and steps apart (Neo4j), likes, comments, **direct messages**, notifications.
- **Flips**: swipe through books and leave short **takes** (MongoDB).

### 🧠 Learn
- **NLP** ([nlp.py](backend/app/nlp.py)): a local language model (`BAAI/bge-small-en-v1.5`) turns each book's description and public reviews into a vector. It powers **search by feeling**, "You might also like", **theme tags** (Slow burn, Found family, Dark atmosphere…) and the chatbot. Build once with `backend/scripts/build_nlp.py` (both setups do this).
- **Self-learning taste model** ([taste.py](backend/app/taste.py)): no advance training. Each new rating is first predicted, then learned (online Bayesian linear regression). A second model learns interest from hearts, ratings, re-reads, shelves, lists, followed authors, favourite genres, review likes and feed behaviour. **Admin → Machine learning** explains it with live numbers and compares its running error with "just use the average rating". **Safeguard:** a reader sees their model's prediction (and it steers their feed) only while it has been closer than the average on their own earlier ratings; otherwise the average is used. Ratings that existed before this feature are not used.
- **Learning feed** ([feed_service.py](backend/app/services/feed_service.py)): Flips "For you" learns from saves, opens, long looks and quick skips (Thompson sampling), explores with every 4th book, doesn't repeat books and says why each was picked.
- **Recommendations** from five sources, each with a reason. A **chatbot** that can only suggest books that really exist in the database.
- **Speed test** ([benchmark.py](backend/scripts/benchmark.py), [results](backend/benchmarks/results.md)): indexes and materialized views measured on 2,000,000 generated ratings.

### 🐾 Ask
- **Chatbot**: finds books by meaning. If you ask for a book we don't have, it looks it up on [Open Library](https://openlibrary.org), adds it to the database and shows its card (at most 10 new books per reader per day).

### 🛠️ Manage
- **Admin**: catalogue editing, moderation, audit log, roles, sync status, and **Analytics** by time frame (most read books, genres, authors, readers, ratings, goals, funnel…) with a SQL button on every section.
- Privacy enforced **in the database**: private diaries use PostgreSQL row-level security.

Full details: the [user guide](docs/USER_GUIDE.md) and [docs/FEATURES.md](docs/FEATURES.md).

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/chapter-databases-mobile.svg">
  <img src="docs/images/story/chapter-databases.svg" alt="Chapter 04: three librarians, PostgreSQL, Neo4j and MongoDB" width="100%">
</picture>

## The three databases

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#F6DADD','primaryTextColor':'#C42B20','primaryBorderColor':'#C42B20','lineColor':'#C42B20','secondaryColor':'#AFD8FB','tertiaryColor':'#F3F3E9','fontFamily':'Inter Tight, sans-serif'}}}%%
flowchart LR
    B["Browser<br/>React"] --> A["API<br/>FastAPI"]
    F["Firebase<br/>Google sign-in"] -.-> B
    A -.->|checks the sign-in| F
    A --> P[("PostgreSQL<br/>source of truth")]
    A --> N[("Neo4j<br/>social graph")]
    A --> M[("MongoDB<br/>takes, chats, logs")]
    P -->|outbox worker| N
    P -->|outbox worker| M
```

| Database | Stores | Why |
|---|---|---|
| **PostgreSQL** (source of truth) | Books, authors, genres, users, diary, shelves, goals, lists, follows, likes, comments, reports, audit log, sync outbox | Transactions, constraints, triggers, row-level security, materialized views |
| **Neo4j** | `(:User)-[:FOLLOWS]->(:User)` and `(:User)-[:RATED]->(:Book)` | Friends of friends, shortest paths, readers with similar taste |
| **MongoDB** | Takes, direct messages, chatbot conversations, activity logs, cached recommendations, presence | Document-shaped and high-volume data, automatic expiry (TTL) |

PostgreSQL triggers write every follow, rating and account deletion into a `sync_outbox` table in the same transaction, and a background worker in the API copies them to Neo4j and MongoDB (see [section 7 of the docs](docs/FEATURES.md#7-keeping-the-databases-consistent)). If Neo4j or MongoDB is down, the rest of the app keeps working.

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/chapter-setup-mobile.svg">
  <img src="docs/images/story/chapter-setup.svg" alt="Chapter 05: make yourself at home. Setup, keys and your data." width="100%">
</picture>

## Setup

There is **one setup file, `setup.bat`**. Double-click it and choose:

| | **1. Normal setup** | **2. Docker setup** |
|---|---|---|
| Best for | Developing, and looking inside your own databases | Running it on a new computer with the least work |
| You install | Python 3.10+, Node.js 20.19+ (LTS), PostgreSQL 15+, Neo4j Desktop, MongoDB Community Server | Docker Desktop only |
| You type | Neo4j password, MongoDB address, `postgres` password | No database passwords |
| Website | http://localhost:5173 | http://localhost:5175 |
| Health check | http://localhost:8000/health | http://localhost:8010/health |
| Data | In the databases installed on your PC | In Docker volumes on your PC |

The two keep **separate data** and use different ports, so one computer can have both. Setup explains every step on screen, is safe to run again, and ends by saying what is still missing.

### Get the project
Install [Git](https://git-scm.com/download/win) and run the command below, or on GitHub press **Code → Download ZIP** and extract it.

```powershell
git clone https://github.com/Bhavya-Chawat/BookLog.git
```

### Option 1: normal setup (Windows)

1. Install Python (tick **Add python.exe to PATH**), Node.js, PostgreSQL (write down the `postgres` password), Neo4j Desktop and MongoDB Community Server (as a service).
2. In Neo4j Desktop, create a database, give it a password and press **Start**.
3. Double-click **`setup.bat`** and type **1**. It asks, in this order, for:
   | Question | What to enter |
   |---|---|
   | Neo4j password | The password from step 2 |
   | MongoDB URL | Enter for a local MongoDB, or a MongoDB Atlas URL (asked only if not saved) |
   | OpenAI API key | Paste it, or Enter to skip |
   | Firebase key file | Drag the file into the window, or Enter to skip |
   | `postgres` password | From installing PostgreSQL |
   | Demo readers | `y` for 16 sample readers (asked only when there are none), Enter for none |

   It installs the packages, restores the catalogue (24,884 books) **with no users or activity**, prepares the NLP data (15 minutes or more the first time) and builds the Neo4j graph. An existing `booklog` database is not recreated or emptied; only missing upgrades and data fixes are applied.
4. Double-click **`run.bat`** (start your Neo4j database first). Two windows open; close them to stop.

**Become admin:** sign in on the website once, then run this in the project folder and reload.

```powershell
backend\venv\Scripts\python.exe backend\scripts\make_admin.py your_username
```

More detail and options: [docs/SETUP.md](docs/SETUP.md).

### Option 2: Docker setup

You do **not** need Python, Node.js or any database. You need Docker Desktop, the project folder, internet for the first run, and several GB of free disk space (the minimum memory has not been tested).

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/). If it asks, turn on WSL 2 and restart. Open it and wait until it is running.
2. Double-click **`setup.bat`** and type **2**. It walks through five steps:
   1. checks Docker (and starts Docker Desktop if it is closed);
   2. asks for the **Firebase key file** (drag it into the window, or skip);
   3. asks for an **OpenAI key** (paste, or skip);
   4. asks whether to add **sample readers**;
   5. downloads, builds and starts everything, waits until all three databases answer, opens the website and prints what to do next.
3. **First run only:** the data for search by meaning is built in the background and can take half an hour or more. Until it finishes, those searches cover only part of the catalogue. To watch: `docker compose logs -f nlp`.

**Later:** double-click **`run.bat`** and choose to start or stop the Docker version. It may need internet because it checks the images.

**Become admin:** sign in once, then:

```powershell
docker compose exec api python scripts/make_admin.py your_username
```

**What runs inside Docker**

| Part | Job |
|---|---|
| `web` | The website |
| `api` | The BookLog server |
| `postgres`, `neo4j`, `mongo` | The three databases |
| `prepare` | Gets the data ready at every start, then exits |
| `nlp` | Builds the data for search by meaning, then exits |

**macOS / Linux (not tested):** the `.bat` files are for Windows. Copy `docker/settings.env.example` to `docker/settings.env`, put the Firebase key in `docker/keys/`, then run `docker compose up -d --build`. Stop with `docker compose down`.

### Keys: what they are and where they go

| Key | Needed for | Normal setup | Docker setup |
|---|---|---|---|
| **Firebase key** `booklog-firebase-key.json` | Signing in | Project folder, next to `setup.bat` | Same place on Windows (setup copies it into `docker/keys/`). macOS / Linux: `docker/keys/` |
| **OpenAI API key** | Chatbot only | `backend/.env`, line `OPENAI_API_KEY=` | `docker/settings.env`, line `OPENAI_API_KEY=` |

Setup asks for both and puts them in the right place, so you don't have to edit files. To add a skipped key, run `setup.bat` again. To **change** a saved OpenAI key, edit the file above, then restart (`run.bat`).

- **Getting the Firebase key:** ask the project owners to send it privately. Or use your own Firebase project: enable Google sign-in, add a Web app and copy its settings into `frontend/src/firebase.js`, then *Project settings → Service accounts → Generate new private key*. The key and `firebase.js` must belong to the same project.
- **Getting an OpenAI key:** platform.openai.com → API keys (billing needed). Chatting spends the key owner's credits, so everyone should use their own.
- **Without keys**, browsing and searching still work. The chatbot needs sign-in as well as an OpenAI key.
- Neither file is stored in GitHub. The Firebase key gives powerful access to the Firebase project: share it only with people you fully trust, never in a public ZIP.

### Where your data is, and when it is deleted

**Normal setup:** your data is in the PostgreSQL, MongoDB and Neo4j installed on your PC. Closing BookLog or running setup again doesn't delete it.

**Docker:** an *image* is the packaged software, a *container* is a running copy of it, and a *volume* is the storage that holds the database data (`booklog_pgdata`, `booklog_neo4jdata`, `booklog_mongodata`).

| What you do | Is Docker data kept? |
|---|---|
| Close the browser or the setup window | Yes (BookLog keeps running) |
| Quit Docker Desktop or shut down the PC | Yes |
| Stop with `run.bat` (or `docker compose down`) | Yes |
| Delete only the images | Yes (they are rebuilt or downloaded again) |
| `docker compose down -v` | **No, erased** |
| Delete the `booklog_...` volumes | **No, erased** |
| Reset or purge Docker's data, remove volumes with a cleanup command, or uninstall Docker | Treat it as **lost** |

Data doesn't move between the normal and Docker versions, or to another person's computer.

### Looking at the data

| | Normal setup | Docker setup (passwords work only for these local containers) |
|---|---|---|
| PostgreSQL | pgAdmin: *Servers → PostgreSQL → Databases → booklog* | pgAdmin: `localhost:5442`, database `booklog`, user `postgres`, password `booklog-local-postgres` |
| MongoDB | Compass: `mongodb://localhost:27017` | Compass: `mongodb://localhost:27018` |
| Neo4j | Neo4j Desktop → *Neo4j Browser* | http://localhost:7475, connect to `bolt://localhost:7690`, user `neo4j`, password `booklog-local-neo4j` |

In Neo4j, try `MATCH (u:User)-[r]->(x) RETURN u, r, x LIMIT 100`.

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/chapter-learning-mobile.svg">
  <img src="docs/images/story/chapter-learning.svg" alt="Chapter 06: it learns you, and has to beat the average to be trusted" width="100%">
</picture>

## Machine learning: seeing it work

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/loop-mobile.svg">
  <img src="docs/images/story/loop.svg" alt="You rate a book. The model had already guessed. It learns from your answer. Its rating is shown only if it has beaten the average." width="100%">
</picture>

**Admin → Machine learning** explains every part and shows live numbers: books with meaning data, themes, ratings and signals learned, the model's error against the community average, and, for each reader, whether predictions come from their model or the average.

Real learning needs real activity. For a demonstration, `taste_demo.py` gives one account **120 made-up ratings** that love one genre and dislike another (default: Fantasy and Romance; change with `--likes` and `--dislikes`). Sign in once first, and keep BookLog running.

Docker:

```powershell
docker compose exec api python scripts/taste_demo.py your_username
```

Normal setup (this changes your real data, so back it up first; see *Backup and restore*):

```powershell
backend\venv\Scripts\python.exe backend\scripts\taste_demo.py your_username --my-real-database
```

The ratings count in your diary, reading goal, book averages and recommendations. To remove them:

```powershell
docker compose exec api python scripts/taste_demo.py your_username --remove
```

```powershell
backend\venv\Scripts\python.exe backend\scripts\taste_demo.py your_username --remove --my-real-database
```

Removal needs the record the script saves in `backups/`, so keep it. It restores book averages and goals and resets that reader's model; their own star ratings are learned again, but other past activity (shelves, hearts and so on) is not replayed.

**Say they are test ratings when you present them.** They show that the model can learn a pattern, not how accurate it is for real readers.

<picture>
  <source media="(max-width: 640px)" srcset="docs/images/story/chapter-help-mobile.svg">
  <img src="docs/images/story/chapter-help.svg" alt="Chapter 07: lost your page? Troubleshooting and the developer shelf." width="100%">
</picture>

## Troubleshooting

| Problem | Fix |
|---|---|
| Setup says Docker is not installed or not running | Install or open Docker Desktop, wait until it is running, then run `setup.bat` again. |
| Docker could not start BookLog | Check internet and free disk space; run `docker compose logs`. |
| Docker: a port is already in use | The Docker version needs ports 5175, 8010, 5442, 7475, 7690 and 27018. Stop whatever uses them. |
| Docker: search by meaning gives few results | The first-time build is still running: `docker compose logs -f nlp`. |
| Docker: sign-in doesn't work | Put the Firebase key in the project folder and run `setup.bat` (choose 2) again. |
| `/health` shows `"neo4j": false` | Start the instance in Neo4j Desktop; check `NEO4J_PASSWORD` in `backend/.env`. |
| `/health` shows `"mongodb": false` | Start the **MongoDB** Windows service (`services.msc`), or check `MONGO_URL`. |
| API window says port 8000 is in use | Another program is on port 8000. Find it with `Get-NetTCPConnection -LocalPort 8000` and stop that process. |
| Sign-in works but every request is 401 | `booklog-firebase-key.json` is missing from the repo root, or belongs to a different Firebase project than `frontend/src/firebase.js`. |
| Chatbot says it isn't set up | Add `OPENAI_API_KEY` to `backend/.env` and restart the API. |
| Admin page says "Admins and moderators only" | Run `make_admin.py` (see above), then reload. |
| Demo readers not in the People suggestions | The sync worker copies them to Neo4j while the API runs; or run `sync_neo4j.py`. |

## For developers

Click a heading to open it.

<details>
<summary><b>🗂️ Repository layout</b></summary>
<br>

```
BookLog/
├── setup.bat                    the one setup: asks normal or Docker, then guides you (safe to re-run)
├── run.bat                      start BookLog (asks which version if both are set up; also stops Docker)
├── setup/                       the setup steps: setup.ps1 (menu), normal.ps1, docker.ps1, common.ps1
├── docker-compose.yml           the Docker version: website, API and the three databases
├── docker/                      Dockerfiles; settings.env (your OpenAI key) and keys/ stay out of Git
├── booklog-firebase-key.json    Firebase service-account key (you add it; never committed)
├── docs/                        guides (docs/reports/ stays out of Git)
│   ├── SETUP.md                 setup guide
│   ├── USER_GUIDE.md, .pdf      user guide
│   └── FEATURES.md              features and databases, in detail
├── data/                        source data
│   ├── data.csv                         original catalogue
│   ├── master_curated_books_universe_180.csv   curated classics (corrected)
│   ├── master_curated_books_universe.csv       earlier version of the curated list
│   └── curated_books_fix.json           Open Library data used to correct the curated books
├── database/                    catalogue snapshot restored by setup (booklog-database.zip, no users)
├── backend/
│   ├── .env.example             copy to .env and fill in
│   ├── requirements.txt
│   ├── app/                     the FastAPI application
│   │   ├── main.py              app, CORS, /health, start-up (indexes, sync worker)
│   │   ├── auth.py, deps.py     Firebase token check, roles, current viewer
│   │   ├── database.py          PostgreSQL pool; sets app.user_id / app.role for RLS
│   │   ├── graph.py             Neo4j queries
│   │   ├── mongo.py             MongoDB collections and helpers
│   │   ├── sync_worker.py       outbox worker (PostgreSQL → Neo4j / MongoDB)
│   │   ├── nlp.py, taste.py     meaning vectors and themes; self-learning taste model
│   │   ├── learner.py           background worker that keeps both up to date
│   │   ├── routes/              HTTP endpoints
│   │   └── services/            the logic and SQL (book, discover, diary, list, social,
│   │                            user, reels, chat, admin, insights = admin analytics)
│   ├── db/                      SQL only
│   │   ├── schema.sql           base schema (the ER diagram)
│   │   ├── migrations/          002 phase 2 (tables, triggers, RLS, views), 003 app role, 004 report role,
│   │   │                        005 mood tags (TAG / BOOK_TAG, rules, trigger),
│   │   │                        006 exact rating totals,
│   │   │                        007 NLP vectors and taste model
│   │   └── demo_queries.sql     live database demo for presentations
│   ├── scripts/                 every runnable script (see the table below)
│   ├── benchmarks/              speed test results
│   └── tests/                   test_api.py (end to end) and test_features.py (NLP, learning, chatbot)
└── frontend/
    └── src/
        ├── pages/               one file per page (Home, Explore, Flips, Book, Library, Lists,
        │                        Feed, People, Profile, Stats, Messages, Chat, Quiz, Settings, Admin…)
        ├── components/          shared UI, modals, cards, AdminInsights and AdminML (admin tabs)
        ├── contexts/            signed-in user
        ├── services/api.js      API client
        └── firebase.js          Firebase web config
```

</details>

<details>
<summary><b>📜 Scripts</b></summary>
<br>

Everything runnable lives in `backend/scripts/`. Run the scripts from the repo root with the project's Python (`backend\venv\Scripts\python.exe` on Windows, `backend/venv/bin/python` on macOS and Linux). They read `backend/.env`.

| Script | What it does | When you need it |
|---|---|---|
| `make_admin.py <username> [role]` | Makes an account admin (or `moderator` / `reader`) | After you first sign in |
| `seed_demo_users.py` | Adds 16 demo readers with ~18 months of activity in PostgreSQL and MongoDB. `--reset` rebuilds them, `--remove` deletes them (real accounts are never touched). | Optional; setup asks (default no) |
| `fill_user.py <username>` | Gives a real account a demo history: ~30 diary entries, shelves, goals, 2 lists, a circle of demo readers (both ways), takes and messages. `--reset` rebuilds it. | Before a demo, after signing in once |
| `build_nlp.py` | Builds the meaning vectors and themes; can be stopped and run again | Both setups run it |
| `fix_wrong_descriptions.py apply` | Fixes 14 books that had text from the wrong page | Both setups run it |
| `taste_demo.py <username>` | Adds (or `--remove`s) made-up ratings to show the model learning | See *Machine learning* |
| `benchmark.py` | Speed test with and without indexes and materialized views; results in `backend/benchmarks/results.md` | Optional |
| `sync_neo4j.py` | Rebuilds the whole Neo4j graph from PostgreSQL | After restoring a backup, or if Neo4j was wiped |
| `fix_curated_books.py` | `apply` corrects the 178 curated classics (real authors, years, descriptions) from `data/curated_books_fix.json`; `fetch` re-downloads from Open Library; `csv` rewrites the CSV | Only for a database built with `seed_from_csv.py`; the snapshot is already corrected |
| `seed_from_csv.py` | **Drops and recreates** the database schema, runs the migrations and loads the CSVs in `data/` | Building the database from scratch instead of the snapshot |
| `import_openlibrary.py` | Adds books from Open Library across ~130 subjects (cached in `backend/scripts/.openlibrary_cache/`). `--subjects computer_science,machine_learning` limits it to some subjects; `--cache-only` uses only what is already downloaded | Building from scratch |
| `backfill_openlibrary.py` | Fills in descriptions, author bios and photos an import skipped (`--wikipedia` falls back to Wikipedia summaries) | Building from scratch |
| `migrate_from_neo4j.py` | One-time import of users and ratings from the old Neo4j-only version | Historical |
| `backup.sh` / `restore.sh` | Back up / restore PostgreSQL (macOS and Linux shells) | See *Backup and restore* |

Example:

```powershell
backend\venv\Scripts\python.exe backend\scripts\seed_demo_users.py --reset
```

`seed_from_csv.py`, `import_openlibrary.py` and `backfill_openlibrary.py` need a superuser connection: set `DATABASE_ADMIN_URL=postgresql://postgres:<password>@localhost:5432/booklog` in `backend/.env`.

</details>

<details>
<summary><b>✅ Tests and the live database demo</b></summary>
<br>

The end-to-end test acts as several temporary users (Firebase is replaced by a test header), checks 104 things across all three databases and deletes its users at the end. It runs against a **copy** of the database, so your real data is untouched.

```powershell
New-Item -ItemType Directory -Force backups | Out-Null; & "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" -U postgres -Fc -f backups\booklog_test.dump booklog
```

```powershell
& "C:\Program Files\PostgreSQL\18\bin\createdb.exe" -U postgres booklog_test
```

```powershell
& "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe" -U postgres --no-owner -d booklog_test backups\booklog_test.dump
```

Then run it with `DATABASE_URL` pointing at `booklog_test` (same as in `.env`, with `/booklog_test` at the end):

```powershell
$env:DATABASE_URL = "postgresql://booklog_app:<password>@localhost:5432/booklog_test"; backend\venv\Scripts\python.exe backend\tests\test_api.py
```

It should end with `ALL 104 CHECKS PASSED`. The test expects a database without the demo readers. If you copied it after seeding, remove them first with `seed_demo_users.py --remove --no-mongo <test database URL>`.

`backend\tests\test_features.py` tests the NLP, learning, safeguard, feed and chatbot (with a stand-in for OpenAI, so no credits are used). Run it the same way against a `booklog_test` copy that already has book vectors, with `$env:MONGO_DB = "booklog_test"` set too.

**Live database demo** for presentations (joins, aggregation, fuzzy search, constraints, triggers, RLS, outbox, materialized views, cascades; rolls everything back):

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d booklog -f backend\db\demo_queries.sql
```

</details>

<details>
<summary><b>💾 Backup and restore</b></summary>
<br>

**Windows:**

```powershell
New-Item -ItemType Directory -Force backups | Out-Null; & "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" -U postgres -Fc --no-owner --no-privileges -f backups\booklog.dump booklog
```

To restore on another computer, create the `booklog` database there and restore with `pg_restore --no-owner --no-privileges -d booklog <file>`, then run migrations 003 and 004 (`psql -f backend\db\migrations\003_app_role.sql`, same for 004). (Setup only restores the catalogue snapshot from the zip, never a backup.) These commands are for the normal setup. Use `-f` with a file, as above; piping `pg_dump` output through PowerShell corrupts non-English text.

**macOS / Linux:** `sh backend/scripts/backup.sh` writes `backups/booklog-<date>.dump`; `sh backend/scripts/restore.sh <file>` restores it, re-creates the roles and rebuilds Neo4j.

Neo4j never needs a backup, because it is rebuilt from PostgreSQL. MongoDB holds takes, messages and chat history; back it up with `mongodump` (or Compass export) if you need them.

</details>

## Setup on macOS / Linux

These steps are for a normal (non-Docker) install. For Docker, see *Option 2* above.

<details>
<summary><b>🐧 Show the steps</b></summary>
<br>

```bash
brew install postgresql@15 neo4j && brew tap mongodb/brew && brew install mongodb-community
```

```bash
brew services start postgresql@15 && brew services start neo4j && brew services start mongodb-community
```

Set a Neo4j password before its first start with `neo4j-admin dbms set-initial-password <password>`. Then:

```bash
cd backend && python3 -m venv venv && venv/bin/pip install -r requirements.txt && cp .env.example .env
```

Fill in `backend/.env`, then unzip and restore the catalogue snapshot (no users):

```bash
unzip database/booklog-database.zip -d database/ && sh backend/scripts/restore.sh database/booklog.dump
```

Optional demo readers: `backend/venv/bin/python backend/scripts/seed_demo_users.py`.

```bash
cd backend && venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && npm install && npm run dev
```

</details>

## Security notes

> [!IMPORTANT]
> Never commit `backend/.env` (database, Neo4j and OpenAI secrets), `docker/settings.env` (OpenAI key), `booklog-firebase-key.json` (also its copy in `docker/keys/`) or anything in `backups/`. All are ignored by Git, and no secret is built into the Docker images. Check before sharing a ZIP of your own folder. The database passwords in `docker-compose.yml` are only for the local containers, whose ports are open to your own computer only.

## Design

"Dog-eared": cream paper, one tomato red for type, tall condensed caps (Bayon) and a small uppercase grotesk (Inter Tight), with pink and sky-blue sections, plus a night-reading mode. The mascots are original line-drawn **book-dogs** (`frontend/src/components/Dogs.jsx`): books whose ears are hardcover boards and whose leash is the ribbon bookmark. Motion includes CSS 3D books, masked word reveals and smooth scrolling, and everything respects `prefers-reduced-motion`.

## Documentation

| Document | What's in it |
|---|---|
| **This README** | What BookLog is, both ways to install and run it, keys, data, machine learning, scripts, tests and backups |
| **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)** ([PDF](docs/BookLog_User_Guide.pdf)) | Every page and option, the admin panel and how it works, for users and presentations |
| **[docs/SETUP.md](docs/SETUP.md)** | Step-by-step setup on Windows from a fresh clone, demo data, troubleshooting |
| **[docs/FEATURES.md](docs/FEATURES.md)** | Every feature in detail, what each database stores and why, triggers, row-level security, the sync outbox, the admin analytics SQL, demo data and the API list |
| [database/README.md](database/README.md) | The catalogue snapshot that setup restores |
| http://localhost:8000/docs | Interactive API docs while the API is running (Docker: port 8010) |

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/images/story/footer-mobile.svg">
    <img src="docs/images/story/footer.svg" alt="Got a book on your mind? A cat sleeps over its book." width="100%">
  </picture>
</p>

<p align="center"><sub>BookLog · a student project by Archit Patil and Bhavya Chawat · RV College of Engineering</sub></p>

<p align="center">
  <a href="#quick-start"><img src="docs/images/story/btn-start.svg" alt="Quick start" height="40"></a> &nbsp; <a href="#setup"><img src="docs/images/story/btn-setup.svg" alt="Setup" height="40"></a> &nbsp; <a href="#machine-learning-seeing-it-work"><img src="docs/images/story/btn-learning.svg" alt="Machine learning" height="40"></a> &nbsp; <a href="docs/USER_GUIDE.md"><img src="docs/images/story/btn-guide.svg" alt="User guide" height="40"></a> &nbsp; <a href="docs/BookLog_User_Guide.pdf"><img src="docs/images/story/btn-pdf.svg" alt="PDF manual" height="40"></a>
</p>
