-- =====================================================================
-- 006: exact book rating totals, and one date rule for reading goals
--
--   * book.rating_sum holds the unrounded total. The old trigger rebuilt the
--     total from avg_rating (2 decimals), so on popular books a new rating
--     was lost to rounding and the error built up over many edits.
--   * A diary entry with no read date counts in the year it was logged, the
--     same rule the reading stats and admin analytics use.
--
-- Run: psql -d booklog -f backend/db/migrations/006_rating_sum.sql
-- Safe to run again.
-- =====================================================================

BEGIN;

ALTER TABLE book ADD COLUMN IF NOT EXISTS rating_sum NUMERIC(14,2) NOT NULL DEFAULT 0;

-- the totals are derived data: don't write them to the audit log
CREATE OR REPLACE TRIGGER audit_book_update AFTER UPDATE ON book FOR EACH ROW
    WHEN ((to_jsonb(OLD) - 'avg_rating' - 'ratings_count' - 'rating_sum')
          IS DISTINCT FROM (to_jsonb(NEW) - 'avg_rating' - 'ratings_count' - 'rating_sum'))
    EXECUTE FUNCTION trg_audit();

-- Best available starting total for books that have none yet
UPDATE book SET rating_sum = avg_rating * ratings_count
WHERE rating_sum = 0 AND ratings_count > 0;

-- Imports and scripts set avg_rating / ratings_count directly: keep the total in step
CREATE OR REPLACE FUNCTION trg_rating_sum_sync() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        NEW.rating_sum := NEW.avg_rating * NEW.ratings_count;
    ELSIF NEW.rating_sum = OLD.rating_sum
          AND (NEW.avg_rating <> OLD.avg_rating OR NEW.ratings_count <> OLD.ratings_count) THEN
        NEW.rating_sum := NEW.avg_rating * NEW.ratings_count;
    END IF;
    RETURN NEW;
END $$;

CREATE OR REPLACE TRIGGER book_rating_sum
    BEFORE INSERT OR UPDATE OF avg_rating, ratings_count ON book
    FOR EACH ROW EXECUTE FUNCTION trg_rating_sum_sync();

-- Same trigger as before (diary_entry_rating), now working from the exact total.
-- The UPDATE locks the book row, so concurrent ratings queue up.
CREATE OR REPLACE FUNCTION trg_book_rating() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') AND OLD.rating IS NOT NULL THEN
        UPDATE book
        SET rating_sum    = CASE WHEN ratings_count <= 1 THEN 0 ELSE GREATEST(rating_sum - OLD.rating, 0) END,
            avg_rating    = CASE WHEN ratings_count <= 1 THEN 0
                                 ELSE LEAST(5, GREATEST(0, (rating_sum - OLD.rating) / (ratings_count - 1))) END,
            ratings_count = GREATEST(ratings_count - 1, 0)
        WHERE book_id = OLD.book_id;
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') AND NEW.rating IS NOT NULL THEN
        UPDATE book
        SET rating_sum    = rating_sum + NEW.rating,
            avg_rating    = LEAST(5, (rating_sum + NEW.rating) / (ratings_count + 1)),
            ratings_count = ratings_count + 1
        WHERE book_id = NEW.book_id;
    END IF;
    RETURN NULL;
END $$;

-- Reading goals
CREATE OR REPLACE FUNCTION books_finished_in(p_user INT, p_year INT) RETURNS INT
LANGUAGE sql STABLE AS $$
    SELECT count(DISTINCT book_id)::INT FROM diary_entry
    WHERE user_id = p_user
      AND EXTRACT(YEAR FROM COALESCE(date_read, created_at::date)) = p_year
$$;

CREATE OR REPLACE FUNCTION trg_goal_from_diary() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        UPDATE reading_goal SET books_finished = books_finished_in(OLD.user_id, year)
        WHERE user_id = OLD.user_id AND year = EXTRACT(YEAR FROM COALESCE(OLD.date_read, OLD.created_at::date));
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        UPDATE reading_goal SET books_finished = books_finished_in(NEW.user_id, year)
        WHERE user_id = NEW.user_id AND year = EXTRACT(YEAR FROM COALESCE(NEW.date_read, NEW.created_at::date));
    END IF;
    RETURN NULL;
END $$;

UPDATE reading_goal SET books_finished = books_finished_in(user_id, year);

COMMIT;
