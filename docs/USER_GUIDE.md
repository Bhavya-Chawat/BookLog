# BookLog user guide

Every page, every option, and how it works behind the scenes. No code.

**Contents**

1. [BookLog in 30 seconds](#1-booklog-in-30-seconds)
2. [Starting and getting around](#2-starting-and-getting-around)
3. [Finding books](#3-finding-books)
4. [Book and author pages](#4-book-and-author-pages)
5. [Flips](#5-flips)
6. [Your reading: diary, shelves, goals, lists, stats](#6-your-reading)
7. [People and conversations](#7-people-and-conversations)
8. [Book assistant (chatbot)](#8-book-assistant-chatbot)
9. [Settings and privacy](#9-settings-and-privacy)
10. [Admin and moderation](#10-admin-and-moderation)
11. [Behind the hood](#11-behind-the-hood)
12. [Explaining BookLog to someone](#12-explaining-booklog-to-someone)
13. [Limits and troubleshooting](#13-limits-and-troubleshooting)

---

## 1. BookLog in 30 seconds

BookLog is a **social book diary that learns your taste**.

- **Find** books by title, filter, mood, feeling, quiz, feed or chatbot.
- **Track** what you read, with ratings, reviews, shelves, goals and lists.
- **Share** with readers you follow: activity, messages, short takes.
- **Learn:** it understands what books are about and adapts to each reader.
- **Manage:** admins moderate reviews, edit the catalogue and see analytics.

It has about 24,900 books and uses three databases:

| Database | In one line |
|---|---|
| **PostgreSQL** | The main record: books, accounts, diaries, ratings, lists, follows |
| **Neo4j** | The social network: who follows whom, who rated what |
| **MongoDB** | Takes, messages, chats and activity logs |

---

## 2. Starting and getting around

### Set it up (once)
Double-click **`setup.bat`**. It explains the two ways and asks which you want. It is safe to run again.

| | **1. Normal** | **2. Docker** |
|---|---|---|
| You install | Python, Node.js, PostgreSQL, Neo4j Desktop, MongoDB | Docker Desktop only |
| Website | http://localhost:5173 | http://localhost:5175 |
| Check all three databases | http://localhost:8000/health | http://localhost:8010/health |
| Your data | In the databases on your PC | In Docker's storage on your PC |

The two keep **separate data**: accounts and activity don't move between them.

**Normal setup, step by step**
1. Install the programs. Write down the PostgreSQL `postgres` password.
2. In Neo4j Desktop, create a database, set a password and press Start.
3. Double-click `setup.bat`, type **1** and answer: Neo4j password, MongoDB address (if asked), OpenAI key (can skip), Firebase key file (can skip), `postgres` password, and sample readers (if asked).
4. At the end it lists anything still missing.

**Docker setup, step by step** (for someone with none of those programs)
1. Install Docker Desktop, turn on WSL 2 if it asks, and open it. You also need the project folder, internet and several GB of free space.
2. Double-click `setup.bat` and type **2**.
3. Follow the five steps: Docker check, Firebase key file, OpenAI key, sample readers, then download and start. Each key and the sample readers can be skipped.
4. The website opens when it is ready.

- **First run:** it takes a while. Search by meaning is prepared in the background and can take half an hour or more; until then those searches cover only part of the catalogue. If Docker restarts, preparation carries on. Watch with `docker compose logs -f nlp`.
- On Mac or Linux (not tested): copy `docker/settings.env.example` to `docker/settings.env`, put the Firebase key in `docker/keys/`, then run `docker compose up -d --build`.

### Start and stop
| Version | Start | Stop |
|---|---|---|
| Normal | Start Neo4j, make sure PostgreSQL and MongoDB are running, double-click `run.bat` | Close the two windows |
| Docker | Open Docker Desktop, double-click `run.bat` | Double-click `run.bat`, choose **Stop** |

If both versions are set up, `run.bat` asks what you want.

### Keys: how to add them
| Key | For | Easiest way | Where it is saved |
|---|---|---|---|
| Firebase key file `booklog-firebase-key.json` | Sign-in | When setup asks, drag the file into the window and press Enter | Project folder (Docker also copies it into `docker/keys/`) |
| OpenAI API key | Chatbot only | When setup asks, paste it and press Enter | Normal: `backend/.env`. Docker: `docker/settings.env` |

- Skipped one? Run `setup.bat` again.
- To change a saved OpenAI key, edit the line `OPENAI_API_KEY=` in that file, then restart with `run.bat`.
- Get the Firebase file privately from the project owners (or use your own Firebase project: the setup screen explains how). Get your own OpenAI key at platform.openai.com; it needs billing, and chatting spends its credits.
- Without keys you can still browse and search. The chatbot also needs sign-in.
- **Never share these publicly or put them in GitHub.** The Firebase file gives powerful access to the Firebase project.

### Becoming admin
Sign in once, find your username on your profile, then run the command for your version in the project folder.

```powershell
backend\venv\Scripts\python.exe backend\scripts\make_admin.py your_username
```

```powershell
docker compose exec api python scripts/make_admin.py your_username
```

The first is for the normal version, the second for Docker.

### Where your data is, and when it is deleted
**Normal:** in the databases installed on your PC. Closing BookLog doesn't delete it.

**Docker:** an **image** is the packaged software, a **container** is a running copy, and a **volume** is where the database data is kept.

| What you do | Docker data |
|---|---|
| Close windows, quit Docker Desktop or shut down | Kept |
| Stop with `run.bat` | Kept |
| Delete only the images | Kept |
| `docker compose down -v`, or delete the `booklog_...` volumes | **Erased** |
| Reset or purge Docker's data, clean up volumes, or uninstall Docker | Treat as **lost** |

### Seeing the model learn (made-up ratings)
`taste_demo.py` gives one account 120 test ratings that love one genre and dislike another (Fantasy and Romance unless you add `--likes` and `--dislikes`). Sign in first and keep BookLog running. It prints the model's average miss against the community average, and predictions for unrated books. Then look at those books, Flips and **Admin → Machine learning**.

Docker:

```powershell
docker compose exec api python scripts/taste_demo.py your_username
```

Normal version (changes your real data, so back it up first):

```powershell
backend\venv\Scripts\python.exe backend\scripts\taste_demo.py your_username --my-real-database
```

The ratings count in your diary, reading goal, book averages and recommendations. To remove them, run the same command with `--remove` added. This restores book averages and goals and resets your taste model; your own star ratings are learned again, but other past activity is not replayed. It needs the record saved in the `backups` folder, so keep it. Say they are test ratings: they show the model can learn a pattern, not how accurate it is for real readers.

### Looking inside the Docker databases
These passwords work only for the Docker databases on your own computer.

| Database | How to open it |
|---|---|
| Neo4j | http://localhost:7475, connect to `bolt://localhost:7690`, user `neo4j`, password `booklog-local-neo4j` |
| PostgreSQL | pgAdmin or similar: `localhost`, port `5442`, database `booklog`, user `postgres`, password `booklog-local-postgres` |
| MongoDB | MongoDB Compass: `mongodb://localhost:27018` |

### Signed out or signed in
Sign-in is **Google only**. On your first sign-in you get a username and a friend code, and BookLog asks for your favourite genres (you can skip this).

| Without signing in | Needs sign-in |
|---|---|
| Home, Explore, Search, book and author pages | Logging, rating, shelves, goals |
| Reading Flips and takes | Posting or liking takes, saving books |
| Browsing public lists and profiles | Creating lists, liking, commenting |
| Quiz | Feed, People, Messages, Assistant, My books, Settings |

### Navigation
| Control | What it does |
|---|---|
| **Top bar** | Explore, Flips, Lists, Quiz; signed in, also Feed, People, Assistant |
| **More / Menu** | All pages, day or night mode, "Surprise me with a book" |
| **Search icon**, **Ctrl+K** or **/** | Quick search: books, authors, genres, pages and actions. Arrows to move, Enter to open, Esc to close |
| **Find a book** (bottom right) | Opens the same quick search |
| **Bell** | Notifications |
| **Speech bubble** | Messages, with unread count |
| **Profile picture** | Profile, Year in books, My books, Messages, Settings, Admin or Moderation (staff only), Sign out |

### Landing and Home
- **Landing page:** the project cover. Click **Enter** or press the Enter key.
- **Home** contains, from top to bottom:
  - Introduction, catalogue numbers, a tour of the main features and four getting-started steps.
  - Signed in: **Your circle reads now** (what people you follow are reading, with an online dot) and **Picked for you, with reasons** (4 recommendations).
  - **Today's pick:** the same book for everyone all day. Signed in, you can send it to a friend.
  - **Authors:** featured authors with short biographies.
  - **Pick your pace:** one-click goals of 12, 24 or 52 books a year, and a shortcut to Year in books.
  - Links to the assistant and to People.

**How recommendations work:** BookLog takes turns picking from several sources, so the reasons stay varied.

| Source | Example reason |
|---|---|
| Books like ones you rated 4+ or liked | "Because you liked ..." |
| Readers with similar taste | "2 readers with similar taste rated it 4+" |
| People you follow | "@name rated it 4★" |
| Authors you follow | "By ..., who you follow" |
| Your favourite genres | "Because you like Fantasy" |
| Most viewed and clicked this week (clicks count double) | "Trending this week" |

Books you have logged or shelved are left out. If there is too little to go on, highly rated books fill the space. Results are saved for up to an hour and refresh sooner after you log, shelve, follow or change genres.

---

## 3. Finding books

### Explore (`/explore`)
Browse the catalogue (books with covers). More books load as you scroll.

| Option | Choices |
|---|---|
| **Mood** | Dark, Cosy, Funny, Romantic, Tense, Mysterious, Adventurous, Emotional, Hopeful, Thought-provoking, Inspiring, Informative, Whimsical |
| **Sort** | Most read, Highest rated, Newest, Oldest, Shortest, Longest, A–Z |
| **Years** | All, or a decade button |
| **Length** | Any, under 200, 300 or 400 pages |
| **Rating** | Any, 3.5+, 4+, 4.5+ |
| **Genre** (side panel) | Searchable genre list with book counts |
| **Spin the shelf** | A random well-rated book, within the chosen genre if any |
| **Grid / Shelf** | Covers, or book spines on a bookshelf |
| **Reset all** | Clears the filters |

Filters combine. "Most read" orders by how many ratings a book has.

**How moods work:** fixed rules. A book gets a mood if it is in certain genres **or** its description has certain words (for example, "haunting" suggests Dark). The rules re-run when a book's genres or description change.

### Search (`/search`)
Two modes, chosen at the top.

**A. Title or author**
- Results appear as you type. **Spelling mistakes are fine** ("hary poter").
- Matches titles, subtitles, authors, genres and ISBN.
- Filters: genre, language, minimum rating.
- Results are split into **Books** and **Authors** (follow authors from here). Matching genres link to Explore.
- The page shows how long the search took.

**How:** PostgreSQL compares small three-letter pieces of your words with the catalogue ("trigram search"), so near-matches still score well.

**B. By feeling**
- Describe the book: *"a sad but hopeful story during a war"*. At least 3 characters; full phrases work best. Use English.
- Shows up to 24 books.
- The genre, language and minimum rating filters work here too. BookLog first keeps only the books that pass them, then picks the closest in meaning. **Clear filters** keeps you in this mode.

**How:** your sentence is turned into a "meaning fingerprint" and compared with every book's fingerprint. Popular books get a very small boost. See [Understanding books](#understanding-books-nlp).

### Reader quiz (`/quiz`)
Five questions: mood, length, era, reading spot, pickiness. You get:
- A **reader profile** (The Hearth Reader, The Midnight Detective, The Explorer of Ideas or The World Builder).
- Your top 3 genres and up to ten books.
- Buttons: **Save as my favourite genres** (signed in), **Share result** (copies text), **Retake**.

**How:** each answer adds points to genres or sets a filter. It is a scoring rule, not AI. If the filters are too strict, they are relaxed.

---

## 4. Book and author pages

### Book page
**You see:** cover and its colour palette, genres, moods, **themes**, authors, community average and rating count, year, pages, reading time (about 45 pages an hour), publisher, ISBN, language and description.

**Buttons (signed in)**

| Button | What it does |
|---|---|
| **Log or review / Log again** | Opens the diary form |
| **Want to read / Reading now** | Puts the book on a shelf; click again to remove. A book is on one shelf at a time |
| **Add to list** | Add to or remove from your lists, or create a list |
| **Send to a friend** | Sends it as a message, with an optional note |

**The log form**

| Field | Rule |
|---|---|
| Rating | Half stars, 0.5 to 5 (optional) |
| Date read | Starts as today; cannot be in the future |
| Like (heart) | Optional |
| Review | Optional |

- Logging a book **removes it from your shelves**.
- A re-read is a new entry. You can edit or delete your entries under **Your diary**.

**Also on the page**
- **Readers reading it now** (public accounts), with people you follow highlighted.
- **People you follow who read it**, with their ratings.
- **Reviews:** like, comment, or **Report** (give a reason; one report per person per review). Written reviews come first.
- **You might also like:** 10 similar books. **How is this scored?** explains the ranking.

**Themes** (marked "found by NLP"): Slow burn, Found family, Growing up, Revenge, War and survival, Love and loss, Forbidden love, Magic school, Political intrigue, Space exploration, Dystopian society, Murder investigation, Family secrets, Self-discovery, Dark atmosphere, Light and uplifting. Click one to search by that feeling. A book has up to 3, and some have none.

**Expected rating from you:** appears for a book you have not logged, once the model has learned 5 of your ratings. The label tells you the source:
- **From your taste model:** the model's own prediction.
- **Community average:** your model has not yet done better than the average, so BookLog does not trust it.

**How similar books work:** BookLog takes the 40 books closest in meaning, gives a small bonus for higher ratings, more ratings and followed readers who read them, then shows the top 10. If meaning data is missing, it uses shared genres.

### Author page
Photo, biography, totals (books, average rating, ratings, pages), genres (clickable), all their books, and **related authors** who write in the same genres.

**Follow author** adds their books to your recommendations and teaches your taste model.

---

## 5. Flips

A one-book-per-screen feed (`/flips`), like short videos but for books.

### Tabs
| Tab | Shows |
|---|---|
| **For you** | The learning feed; keeps loading as you scroll |
| **Latest** | Books with the newest takes |
| **Following** | Books with takes from you and people you follow |

On wide screens, **For you** has a genre filter.

### Controls
| Control | Action |
|---|---|
| Scroll, **↑ ↓**, **J K**, round arrows | Previous or next book |
| **Want** or double-click the cover | Adds to Want to read (remove it from the book page) |
| **Take** | Read or write takes |
| **Share** | Copies the book's link |
| **Open** | Opens the book page |

Each screen also shows rotating book facts, and a **Why this book / Exploring** line in For you.

### Takes
A short note on a book: up to **280 characters**, with a vibe: Fun fact, Must read, Made me cry, Mind-blown, Comfort read, Quote, Slow start or Overrated. You can like takes and delete your own. Takes are public unless your account is private.

### How the "For you" feed works
1. **Gather:** books close in meaning to ones you loved or saved, plus a random set of well-rated books.
2. **Rank:** by book quality, what your model thinks interests you, and closeness to books you loved.
3. **Explore:** when signed in, normally every 4th book ignores the ranking, so you do not get stuck in one type.
4. **Filter:** skips logged and shelved books and, normally, books shown in the last 30 days. One author appears once per batch.

**What it learns while you scroll (signed in)**

| You do | Meaning |
|---|---|
| Move on after 0.3 to 2 seconds | Skip: less like this |
| Stay 8 seconds or more | Some interest |
| Open the book | Strong interest |
| Save it | Strong interest |

The same action on the same book counts once a day. A single action makes only a small difference, so changes are gradual. Signed out, the feed does not learn about you.

---

## 6. Your reading

### My books (`/library`)
| Tab | Contents |
|---|---|
| **Diary** | Your entries by month; edit or delete |
| **Reading now** | That shelf |
| **Want to read** | That shelf |
| **Lists** | Your lists; **New list** |
| **Authors** | Authors you follow |

The side card is your **reading goal**: set or edit a yearly target and see a progress ring. It counts **different books** read that year, so re-reading one does not count twice. An entry with no read date counts in the year it was logged. Links lead to Year in books and your public profile.

### Lists (`/lists`)
- Browse public lists by **Popular** (most liked) or **Recent**. Empty lists are not shown there.
- **New list:** name, description, public or private.
- Add books with **Add to list** on a book page.
- **Owner:** move books up or down, remove them, edit or delete the list.
- **Signed-in readers:** like and comment.
- A **private list** is visible only to its owner.

### Year in books (`/u/username/stats`)
Choose a year or **All time**.
- Totals: books, pages, reviews, liked, re-reads.
- A summary sentence, including whether you rate **kinder or harsher than the crowd**.
- Charts: books per month and rating spread.
- Favourite genres and most-read authors.
- Highlights: top rated, longest, shortest, oldest, hidden gem (a book you rated 4+ with the fewest community ratings). A book is shown only once.

---

## 7. People and conversations

### People (`/people`)
- **Search** by username or friend code.
- **People you may know:** friends of your friends, with how many connections you share and a taste match.
- **Following** and **Followers** tabs.
- **Your friend code** and a **network graph** (click a person to open their profile).

Following is **instant**; there are no follow requests.

### Profile (`/u/username`)
Name, bio, join date, counts (books, reviews, lists, followers, following), Follow button, diary, shelves, lists, goal and Year in books.

On someone else's profile, signed in:
- **Steps apart:** the shortest chain of follows between you, in either direction.
- **Taste match:** 70% how close your ratings are on shared books, 30% how much your rated books overlap. With no shared books it is 0%.

### Feed (`/feed`)
Recent activity from people you follow, newest first: books they logged, rated or reviewed, and books they added to public lists. Private diaries do not appear.

> **Feed** is about people. **Flips** is about discovering books.

### Messages (`/messages`)
- You can message someone if **either of you follows the other**.
- Inbox with unread counts, online people, and people you can start a chat with.
- Send up to 1,000 characters and attach a book with the paperclip.
- Shows **Sent / Seen**. An open chat checks for new messages every 4 seconds.
- **Online** means active in about the last 2 minutes.

### Notifications
New followers, likes and comments on your reviews, and likes and comments on your lists. Opening the bell marks them as seen. Counts update about every 20 seconds.

---

## 8. Book assistant (chatbot)

`/chat`. Ask the way you would ask a friend. It needs an OpenAI key and **uses OpenAI credits**.

**Ask for things like**
- "A dark fantasy under 400 pages"
- "Something like Dune but shorter"
- "Cosy mysteries rated 4+"
- "A slow story about family secrets"
- "Do you have *[title]*?"
- Follow-ups: "more", "shorter ones"

**Options:** New chat, reopen an old chat, delete a chat.

**What you get:** a short reply and book cards, each with **Why this pick**.

### How it works
1. **Understand:** the AI works out the feeling, pace, themes, length and what to avoid. It may ask one question if your request is too vague.
2. **Search:** it asks BookLog to search by meaning, with filters such as genre, author, pages, year or rating. By default, books you have logged are skipped.
3. **Choose:** it picks books and explains each choice.
4. **Check:** BookLog shows a card only for a book that really exists in the database. Made-up books are dropped.

This guarantees the cards are real books. The AI's written reasons can still be wrong.

### A book that BookLog does not have
When you ask for a specific book, the assistant can look it up on **Open Library** and add it automatically.

| Check | Rule |
|---|---|
| Match | The title must be very close; if an author is known, it must match too |
| Details | Needs a title, author and cover |
| Safety | Some adult subjects are blocked (this is not a complete content filter) |
| Duplicates | A book already in BookLog is not added again |
| Limit | 10 new books per reader in 24 hours |

When it adds one:
- The reply says **"I added “Title” to BookLog, since it wasn't in the catalogue yet."**
- The card is labelled **Found online · just added**.
- The book joins the real catalogue for everyone, and who triggered it is recorded in the audit log.
- If Open Library has no description, the book gets a short basic one.

If nothing passes the checks, nothing is added.

**What goes outside your computer:** OpenAI receives your message, recent chat history, username, favourite genres, recent books and ratings, and details of books the search returns. Open Library lookups send the title and author being searched.

---

## 9. Settings and privacy

### Settings (`/settings`)
| Option | Notes |
|---|---|
| Username | 3–30 lowercase letters, digits or `_`; must be unique |
| Bio | Optional |
| Language | English, Hindi, Kannada, French, Spanish, German. This is a profile preference; the site stays in English |
| Private account | See below |
| Favourite genres | Used for recommendations and learning |
| **Save settings** | Saves the changes above |
| **Export my data** | Downloads your BookLog data as a JSON file: profile, diary, shelves, lists, goals, comments, follows, chats and feed activity. Messages and takes are not included |
| **Delete account** | Type your username to confirm. Permanent |

Deleting your account removes your diary, lists, follows, shelves, goals, comments, taste model, chats, messages, takes and activity. Books added through the chatbot stay in the catalogue. Audit records of past changes also remain.

### What "private account" means
| Item | Who can see it |
|---|---|
| Diary, ratings, reviews | You, plus moderators and admins |
| Shelves | You |
| Reading goal and year in books | Hidden from other readers |
| Takes on Flips | You, and followers **you follow back** |
| Public lists | **Still public** (make a list private to hide it) |
| Username and bio | Still visible |

Your private review text is also left out of the book "meaning" data.

---

## 10. Admin and moderation

Open it from your profile picture. Staff only.

### Becoming an admin
See [Becoming admin](#becoming-admin) for the command for your version, then reload the site. To make a moderator, add `moderator` after the username.

### Roles
| Role | Can do |
|---|---|
| **Reader** | Normal use |
| **Moderator** | The Moderation tab; delete any comment |
| **Admin** | Every admin tab; delete any comment |

### Tab 1: Reports
A health check of the whole app.

| Section | Shows |
|---|---|
| Total cards | Users, diary entries, lists, comments, open reports, books |
| **Most read books** | Top 10: readers, times logged, average rating, likes |
| **Most active users** | Top 10: entries, reviews, comments, lists |
| **Genre trends** | Logs and ratings by genre, last 12 months |
| **Database sync** | Changes waiting or failing on the way to Neo4j and MongoDB, with the last error |

**Refresh** rebuilds the saved reports. They are also rebuilt when the tab opens.

### Tab 2: Analytics
Answers questions such as "What was read most last month?"

**Time frame:** 7 days, 30 days, 90 days, 12 months, this year, last year, all time, or custom dates. Headline numbers are compared with the period of equal length just before it.

| Group | Panels |
|---|---|
| **Headlines** | Books logged, active readers, different books, pages, average rating, reviews, new readers |
| **Over time** | Activity chart; switch between books logged, active readers, reviews, new readers |
| **Books** | Most read; highest rated (at least 2 ratings) |
| **Genres** | Genres read; rising and falling genres |
| **People** | Most read authors; most active readers |
| **Patterns** | Rating spread; weekday; publication era; book length |
| **Community** | Engagement funnel; reading goals; most wanted books; most followed readers |

- **SQL:** shows the exact query behind a panel and the dates it used. Great for a DBMS demo.
- **CSV:** downloads the panel's rows.
- **How these are computed:** all queries, with the SQL features explained.

Totals include private diaries, because this is the admin view.

### Tab 3: Machine learning
One page that explains every machine learning part, with live numbers. **Refresh** reloads them.

| Section | Shows |
|---|---|
| **Is it working?** | Share of books with meaning data, ratings and other signals learned, and how many are waiting |
| **Understanding books** | The four steps from book text to meaning vector |
| **Themes found in the books** | Each theme, how many books have it and the description it is compared with |
| **Learning each reader's taste** | The learning steps, the two models and the strength of every signal |
| **Does it beat "just use the average"?** | All readers together: model error against the community average |
| **Each reader's model** | Per reader: ratings, signals, both errors and whether their predicted rating comes from the model or the average (up to 50 readers) |
| **Where AI is, and is not** | Which features use AI and which use rules or database matching |

**Reading the errors**
- **MAE:** the typical size of a prediction's miss, in stars.
- **RMSE:** similar, but big misses count more.
- **Lower is better.** Each rating is predicted *before* the model learns it.
- Below 100 tested ratings, the overall verdict says there is not enough data to judge.
- The overall table covers all readers together. The safeguard works separately for each reader.
- Made-up test ratings count too. With them, the table does not show accuracy for real readers.

### Tab 4: Moderation
Reported reviews, under **Open**, **Dismissed** and **Removed**. Each shows the reason, reporter, review and number of open reports.

| Button | Result |
|---|---|
| **Keep review** | Dismisses all open reports on that review |
| **Remove review** | Permanently deletes **the whole diary entry**, including its rating |

### Tabs 5–7: Books, Authors, Genres
| Tab | You can |
|---|---|
| **Books** | Filter by title or ISBN; add, edit, delete. Fields: title, subtitle, authors, genres, ISBN, publisher, year, pages, language, cover link, description |
| **Authors** | Filter, add, edit, delete: name, photo link, biography |
| **Genres** | Add, rename, delete; set a parent genre |

**Deleting a book also deletes the diary entries for it.** When a book's text changes, its meaning data and themes are updated in the background; moods update too.

### Tab 8: Users & roles
Filter by username or email; see email, entry count and join time; change roles. You cannot change your own role here.

### Tab 9: Audit log
A history of important changes: **when, who, which table, what action, what changed**. Filter by books, authors, genres, publishers, users, diary entries or review reports. It records catalogue changes, report changes, role changes, account deletions and diary deletions, not every action in the app. "script" means no signed-in user was attached.

---

## 11. Behind the hood

### The big picture
```
Your browser (the website)
        |
   BookLog server  ── Google sign-in checked by Firebase
        |
   PostgreSQL (main record) ──> background sync ──> Neo4j (social network)
        |
   MongoDB (takes, messages, chats, logs)
```

1. The website asks the server for something.
2. The server checks who you are.
3. It reads or writes the right database and returns the result.

**Sign-in:** Google confirms who you are and gives your browser a temporary pass. The server verifies the pass on each request. BookLog never sees your Google password.

### Why three databases
| Database | Good at | Used for |
|---|---|---|
| PostgreSQL | Correctness and strict rules | Anything that must never be wrong |
| Neo4j | Following connections | Friends of friends, steps apart, taste match |
| MongoDB | Flexible, fast-growing records | Chats, messages, takes, logs |

If Neo4j is down, some social features fall back to PostgreSQL; taste match is unavailable. If MongoDB is down, core pages keep working, while takes, messages and chat do not.

### DBMS ideas you can point to
| Idea | Plain meaning in BookLog |
|---|---|
| **Related tables** | Books, authors and genres are stored once and linked, including many-to-many links |
| **Constraints** | Bad data is rejected: for example, an invalid rating or following yourself |
| **Transactions** | Related changes all succeed, or all are undone |
| **Triggers** | The database reacts by itself: updates averages and goals, tags moods, writes audit records, queues learning and sync |
| **Row-level security** | The database itself hides private diaries, as a second line of protection |
| **Indexes** | Shortcuts that find rows without reading the whole table |
| **Views** | Saved queries; for example, a book with its authors and genres |
| **Materialized views** | Saved report *results*: very fast, but only as fresh as the last refresh |
| **Cascading delete** | Deleting an account removes the records that depend on it |

### Keeping databases in step
When a follow, rating or account changes, PostgreSQL saves the change **and a "to-do note" together**. A background worker reads the notes about every 2 seconds and updates Neo4j or MongoDB. If one is down, the note waits and is retried. This is the **outbox pattern**.

### Understanding books (NLP)
1. A small language model **on your computer** reads each book's title, authors, genres, description and up to 3 public reviews (reviews from demo accounts are not used).
2. It turns that text into a list of 384 numbers: a **meaning fingerprint** (an "embedding").
3. Books about similar things have fingerprints that are close together.

| Feature | How it uses fingerprints |
|---|---|
| Search by feeling | Compares your sentence with every book |
| Similar books | Finds the nearest books |
| Themes | Compares each book with a written description of each theme and keeps the strongest matches. Most story themes are withheld from non-fiction |
| Chatbot | Searches by what you mean |
| Taste model | Describes what each book is like |

This part needs no OpenAI and costs nothing to use. The model is downloaded once. It can make mistakes, so an odd theme tag is possible.

### Learning your taste (machine learning)
BookLog does not first train one big model on old data. Each reader **starts blank**, and the model updates a little after each new action. This is called **online learning** (the method is online Bayesian linear regression). The book fingerprint is first shrunk to 24 numbers, so learning can start from little data.

Each reader has two parts:

| Part | Question it answers | Learns from |
|---|---|---|
| **Rating model** | How far above or below the community average will you rate this? | Your star ratings |
| **Interest model** | Are you likely to want books like this? | Everything below |

**Learning signals** (higher = stronger; negative = less like this)

| Action | Strength |
|---|---:|
| Heart a book in your diary | +1.0 |
| Rate it | −1.25 to +1.0 (3 stars is neutral) |
| Re-read | +0.8 |
| Add to a list | +0.8 |
| Want to read | +0.7 |
| Reading now | +0.6 |
| Open from Flips | +0.7 |
| Stay on a Flips book | +0.3 |
| Skip in Flips | −0.4 |
| Follow an author | +0.4 (their 3 most-rated books) |
| Pick a favourite genre | +0.3 (its 3 most-rated books) |
| Like a review | +0.2 |

One action can send more than one signal: for example, a 5-star rating with a heart. Only activity from after the learning system was added is learned; older history is not replayed. Removing something does not "unlearn" it. A background job handles new activity every few seconds.

**The honesty check**
1. When you rate a book, the model's guess is recorded **before** it learns the answer.
2. The community average (without your new rating) is recorded as the rival.
3. After at least 5 ratings, your model's rating prediction is used **only if its earlier errors are smaller than the average's** (measured so that big misses count more). A tie goes to the average.
4. The same rule decides whether rating predictions affect your Flips feed.
5. It keeps learning, so it can gain or lose that trust at any time.

Passing the check on a few ratings does not prove the model is reliably better.

**Trying new things:** the feed adds some controlled randomness based on how unsure the model is (**Thompson sampling**), and also reserves exploration picks.

### What is AI and what is not
| Feature | Method |
|---|---|
| Typo search | PostgreSQL text matching |
| Moods, quiz | Fixed rules |
| Home recommendations | Database and graph queries |
| Feeling search, similar books, themes | Local language model |
| Flips "For you" | Meaning data, online learning and ranking rules |
| Predicted rating | Online learning with a safeguard |
| Chatbot | OpenAI, restricted to showing real catalogue books |

### Speed test
Measured with **2,000,000 generated ratings** on a temporary test server. Results are in `backend/benchmarks/results.md`.

| Query | Without index | With index |
|---|---:|---:|
| A reader's latest 20 entries | 105.91 ms | 0.01 ms |
| One book's average and count | 128.97 ms | 0.07 ms |
| Newest 50 ratings | 149.16 ms | 0.02 ms |

| Top 10 most read books | Time |
|---|---:|
| Calculated live | 2,531 ms |
| Read from a materialized view | 1.88 ms |
| Refreshing the view | 2,252 ms |

**Lesson:** indexes and saved results make reads much faster, but a materialized view must be refreshed. Times vary between computers.

---

## 12. Explaining BookLog to someone

### The 30-second pitch
> "BookLog is a social book diary on three databases. PostgreSQL keeps the accurate record, Neo4j handles the social network, and MongoDB holds chats and logs. It understands what books are about, so you can search by feeling, and it learns each reader's taste as they use it. It only trusts its rating predictions when they have done better than the community average. Its chatbot shows only real books, and can add a missing one from Open Library."

### A demo in about 10 minutes
Prepare first: sample readers added (setup asks), your account made admin, and a few actions already tried.

| Step | Show | Point to make |
|---:|---|---|
| 1 | Search "hary poter" | Typo-tolerant database search |
| 2 | Search by feeling | It matches meaning, not just words |
| 3 | A book page | Themes, similar books, reviews |
| 4 | Log a book | Triggers update the average and your goal |
| 5 | Flips | Reasons, exploration, learning |
| 6 | A profile and People | Neo4j: connections and taste match |
| 7 | Chatbot (uses credits) | Understands the request; real books only |
| 8 | Admin → Analytics → **SQL** | The actual query behind each number |
| 9 | Admin → Machine learning, Audit log, Reports | How the learning works, tracking changes, database sync |
| 10 | Speed test table | Why indexes matter |

### Likely questions
| Question | Short answer |
|---|---|
| Why three databases? | Each fits a different job: strict records, connections, flexible documents |
| Which one is the source of truth? | PostgreSQL |
| What if Neo4j is down? | Changes wait in the outbox and are retried |
| Is the model pre-trained? | The language model for book meaning is. Each reader's taste model starts blank and learns from them |
| Is the prediction accurate? | It is compared with the average. That needs real ratings over time, so we do not claim it is proven |
| Can the chatbot invent books? | Not as cards: every card is checked against real database results. Its text can still be wrong |
| How is privacy protected? | Database row-level security for diaries, plus visibility checks for shelves, lists and takes |
| Are the speed test ratings real? | No, they are generated to test database speed |

---

## 13. Limits and troubleshooting

### Good to know
- A new reader sees general suggestions until BookLog learns more.
- Rating predictions need at least 5 learned ratings and often show the average early on.
- Themes and moods can sometimes be wrong. Some catalogue descriptions or covers may also be wrong.
- There is no spoiler detection.
- Open Library may not have a book, a cover or a good description.
- This is a student project that runs on your own computer.

### Troubleshooting
| Problem | Check |
|---|---|
| Site does not open | Normal: are both `run.bat` windows open (port 5173)? Docker: is Docker Desktop open, and did you start it with `run.bat` (port 5175)? |
| Setup says Docker is not installed or running | Install or open Docker Desktop, wait until it is running, run `setup.bat` again |
| Docker will not start BookLog | Check internet, disk space and that nothing else uses ports 5175, 8010, 5442, 7475, 7690 or 27018; run `docker compose logs` |
| Something seems offline | Open http://localhost:8000/health (Docker: port 8010) to see each database |
| Cannot sign in | Is the Firebase key file in the project folder? |
| Chatbot says it is not set up | Add the OpenAI key (see [Keys](#keys-how-to-add-them)) and restart. Check that the account has credits |
| Feeling search says it is not ready | Normal: run `setup.bat` (choose 1). Docker: wait for the first build (`docker compose logs -f nlp`) |
| Takes, messages or chat history fail | Is MongoDB running? |
| People or taste match looks incomplete | Is Neo4j running? Check Admin → Reports → Database sync |
| No Admin menu | Run the admin command above, then reload |
| No predicted rating | Are you signed in, on a book you have not logged, with 5 newly learned ratings? |
| Pages look empty | Add demo readers, or add activity yourself |

More detail: [SETUP.md](SETUP.md) for installation and [FEATURES.md](FEATURES.md) for the technical reference.
