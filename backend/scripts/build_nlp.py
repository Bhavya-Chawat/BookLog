"""
Builds meaning vectors and theme tags for the whole catalogue.
Safe to stop and re-run: books that are already up to date are skipped.

    backend/venv/Scripts/python.exe backend/scripts/build_nlp.py
"""
import os
import sys
import time

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(BACKEND, ".env"))

from app import nlp  # noqa: E402
from app.database import db  # noqa: E402

with db.cursor(system=True) as cur:
    cur.execute("SELECT book_id FROM book ORDER BY ratings_count DESC")
    ids = [r["book_id"] for r in cur.fetchall()]
start, written = time.time(), 0
for i in range(0, len(ids), 256):
    written += nlp.embed_books(ids[i:i + 256])
    print(f"  {min(i + 256, len(ids))}/{len(ids)} books  ({written} new vectors, {time.time() - start:.0f}s)", flush=True)
with db.cursor(system=True) as cur:
    cur.execute("DELETE FROM nlp_queue")
print(f"Theme tags written: {nlp.build_themes()}")
