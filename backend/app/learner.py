"""Background thread: keeps book vectors fresh and learns new ratings."""
import threading

from app import nlp, taste

POLL_SECONDS = 5
_stop = threading.Event()
_thread = None


def _loop():
    while not _stop.is_set():
        wait = POLL_SECONDS
        for job in (nlp.process_queue, taste.learn_pending, taste.learn_signals):
            try:
                job()
            except Exception as e:  # e.g. migration 007 not applied, model not downloaded
                print(f"learner: {job.__name__} failed: {e}")
                wait = 60
        _stop.wait(wait)


def start():
    global _thread
    if _thread is None or not _thread.is_alive():
        _stop.clear()
        _thread = threading.Thread(target=_loop, name="learner", daemon=True)
        _thread.start()


def stop():
    _stop.set()
    if _thread is not None and _thread.is_alive():
        _thread.join(timeout=10)
