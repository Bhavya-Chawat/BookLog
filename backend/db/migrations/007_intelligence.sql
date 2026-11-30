-- =====================================================================
-- 007: NLP embeddings, theme tags and the self-learning taste model
--
-- Safe to run again. Runs as a superuser or as booklog_app.
-- Run: psql -d booklog -f backend/db/migrations/007_intelligence.sql
-- =====================================================================
BEGIN;

-- One meaning vector per book (384 float32 values from a local language model)
CREATE TABLE IF NOT EXISTS book_embedding (
    book_id    INT PRIMARY KEY REFERENCES book(book_id) ON DELETE CASCADE,
    vector     BYTEA NOT NULL,
    text_hash  TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_book_embedding_updated ON book_embedding (updated_at);

-- Themes found by comparing book vectors with a description of the theme
CREATE TABLE IF NOT EXISTS theme_rule (
    tag_id    INT PRIMARY KEY REFERENCES tag(tag_id) ON DELETE CASCADE,
    prompt    TEXT NOT NULL,
    threshold REAL NOT NULL
);

-- Books whose text changed and need a new vector
CREATE TABLE IF NOT EXISTS nlp_queue (
    book_id INT PRIMARY KEY REFERENCES book(book_id) ON DELETE CASCADE
);

-- New ratings, written in the same transaction as the rating, waiting to be learned
CREATE TABLE IF NOT EXISTS ml_event (
    event_id   BIGSERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    book_id    INT NOT NULL REFERENCES book(book_id) ON DELETE CASCADE,
    rating     NUMERIC(2,1) NOT NULL,
    baseline   NUMERIC(4,3),      -- community average WITHOUT this rating
    predicted  NUMERIC(4,3),      -- model's guess BEFORE learning from it
    learned_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_ml_event_pending ON ml_event (event_id) WHERE learned_at IS NULL;

-- Each reader's model: the running totals of an online linear regression
CREATE TABLE IF NOT EXISTS user_model (
    user_id         INT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    rating_state    BYTEA,
    interest_state  BYTEA,
    ratings_seen    INT NOT NULL DEFAULT 0,
    signals_seen    INT NOT NULL DEFAULT 0,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Named after diary_entry_rating, so it runs after the book totals were updated
CREATE OR REPLACE FUNCTION trg_ml_event() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.rating IS NULL THEN
        RETURN NULL;
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF NEW.rating IS NOT DISTINCT FROM OLD.rating THEN
            RETURN NULL;
        END IF;
    END IF;
    INSERT INTO ml_event (user_id, book_id, rating, baseline)
    SELECT NEW.user_id, NEW.book_id, NEW.rating,
           CASE WHEN b.ratings_count > 1
                THEN LEAST(5, GREATEST(0.5, (b.avg_rating * b.ratings_count - NEW.rating) / (b.ratings_count - 1)))
                ELSE 3.5 END
    FROM book b WHERE b.book_id = NEW.book_id;
    RETURN NULL;
END $$;
CREATE OR REPLACE TRIGGER diary_entry_rating_ml
    AFTER INSERT OR UPDATE OF rating ON diary_entry
    FOR EACH ROW EXECUTE FUNCTION trg_ml_event();

-- ---------------------------------------------------------------------
-- Interest signals: everything a reader does that says "more (or less) like
-- this". Each is queued in the same transaction and learned once.
--   heart on a diary entry +1.0     rating  (stars - 3) / 2   (low stars count against)
--   re-read                +0.8     added to a list           +0.8
--   Want to Read           +0.7     Reading Now               +0.6
--   follow an author       +0.4     favourite genre           +0.3  (their 3 best-known books)
--   like a review          +0.2
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_signal (
    signal_id  BIGSERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    book_id    INT NOT NULL REFERENCES book(book_id) ON DELETE CASCADE,
    source     TEXT NOT NULL,
    weight     REAL NOT NULL
);

CREATE OR REPLACE FUNCTION trg_signal_diary() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE new_like BOOLEAN; new_rating BOOLEAN;
BEGIN
    IF TG_OP = 'INSERT' THEN
        new_like := NEW.is_liked;
        new_rating := NEW.rating IS NOT NULL;
        IF EXISTS (SELECT 1 FROM diary_entry d WHERE d.user_id = NEW.user_id AND d.book_id = NEW.book_id
                   AND d.entry_id <> NEW.entry_id) THEN
            INSERT INTO ml_signal (user_id, book_id, source, weight) VALUES (NEW.user_id, NEW.book_id, 'reread', 0.8);
        END IF;
    ELSE
        new_like := NEW.is_liked AND NOT OLD.is_liked;
        new_rating := NEW.rating IS NOT NULL AND NEW.rating IS DISTINCT FROM OLD.rating;
    END IF;
    IF new_like THEN
        INSERT INTO ml_signal (user_id, book_id, source, weight) VALUES (NEW.user_id, NEW.book_id, 'liked', 1.0);
    END IF;
    IF new_rating THEN
        INSERT INTO ml_signal (user_id, book_id, source, weight)
        VALUES (NEW.user_id, NEW.book_id, 'rating', (NEW.rating - 3) / 2.0);
    END IF;
    RETURN NULL;
END $$;
CREATE OR REPLACE TRIGGER diary_entry_signal
    AFTER INSERT OR UPDATE OF rating, is_liked ON diary_entry
    FOR EACH ROW EXECUTE FUNCTION trg_signal_diary();

CREATE OR REPLACE FUNCTION trg_signal_other() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'shelf' THEN
        IF TG_OP = 'UPDATE' THEN
            IF NEW.status = OLD.status THEN RETURN NULL; END IF;
        END IF;
        INSERT INTO ml_signal (user_id, book_id, source, weight)
        VALUES (NEW.user_id, NEW.book_id, NEW.status, CASE NEW.status WHEN 'want_to_read' THEN 0.7 ELSE 0.6 END);
    ELSIF TG_TABLE_NAME = 'list_book' THEN
        INSERT INTO ml_signal (user_id, book_id, source, weight)
        SELECT l.user_id, NEW.book_id, 'list', 0.8 FROM list l WHERE l.list_id = NEW.list_id;
    ELSIF TG_TABLE_NAME = 'review_like' THEN
        INSERT INTO ml_signal (user_id, book_id, source, weight)
        SELECT NEW.user_id, d.book_id, 'review_like', 0.2 FROM diary_entry d WHERE d.entry_id = NEW.entry_id;
    ELSIF TG_TABLE_NAME = 'author_follow' THEN
        INSERT INTO ml_signal (user_id, book_id, source, weight)
        SELECT NEW.user_id, b.book_id, 'author', 0.4 FROM book_author ba JOIN book b USING (book_id)
        WHERE ba.author_id = NEW.author_id ORDER BY b.ratings_count DESC LIMIT 3;
    ELSIF TG_TABLE_NAME = 'user_genre' THEN
        INSERT INTO ml_signal (user_id, book_id, source, weight)
        SELECT NEW.user_id, b.book_id, 'genre', 0.3 FROM book_genre bg JOIN book b USING (book_id)
        WHERE bg.genre_id = NEW.genre_id ORDER BY b.ratings_count DESC LIMIT 3;
    END IF;
    RETURN NULL;
END $$;
CREATE OR REPLACE TRIGGER shelf_signal AFTER INSERT OR UPDATE OF status ON shelf
    FOR EACH ROW EXECUTE FUNCTION trg_signal_other();
CREATE OR REPLACE TRIGGER list_book_signal AFTER INSERT ON list_book
    FOR EACH ROW EXECUTE FUNCTION trg_signal_other();
CREATE OR REPLACE TRIGGER review_like_signal AFTER INSERT ON review_like
    FOR EACH ROW EXECUTE FUNCTION trg_signal_other();
CREATE OR REPLACE TRIGGER author_follow_signal AFTER INSERT ON author_follow
    FOR EACH ROW EXECUTE FUNCTION trg_signal_other();
CREATE OR REPLACE TRIGGER user_genre_signal AFTER INSERT ON user_genre
    FOR EACH ROW EXECUTE FUNCTION trg_signal_other();

CREATE OR REPLACE FUNCTION trg_nlp_queue() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE b INT;
BEGIN
    IF TG_OP = 'DELETE' THEN b := OLD.book_id; ELSE b := NEW.book_id; END IF;
    -- the SELECT skips a book that is being deleted (cascade)
    INSERT INTO nlp_queue SELECT book_id FROM book WHERE book_id = b ON CONFLICT DO NOTHING;
    RETURN NULL;
END $$;
CREATE OR REPLACE TRIGGER diary_entry_nlp
    AFTER INSERT OR DELETE OR UPDATE OF review_text ON diary_entry
    FOR EACH ROW EXECUTE FUNCTION trg_nlp_queue();
CREATE OR REPLACE TRIGGER book_nlp
    AFTER INSERT OR UPDATE OF title, description ON book
    FOR EACH ROW EXECUTE FUNCTION trg_nlp_queue();

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['book_embedding','theme_rule','nlp_queue','ml_event','ml_signal','user_model'] LOOP
        IF (SELECT relowner::regrole::text FROM pg_class WHERE oid = t::regclass) <> 'booklog_app' THEN
            EXECUTE format('ALTER TABLE %I OWNER TO booklog_app', t);
        END IF;
    END LOOP;
END $$;

COMMIT;
