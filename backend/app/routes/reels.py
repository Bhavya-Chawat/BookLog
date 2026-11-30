"""Flips feed (one book per screen) and public takes."""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.deps import Viewer, viewer_optional, viewer_required
from app.services import feed_service, reels_service

router = APIRouter(tags=["reels"])


class TakeIn(BaseModel):
    book_id: int
    text: str = Field(..., min_length=1, max_length=280)
    vibe: Optional[str] = None


@router.get("/flips")
@router.get("/reels", include_in_schema=False)  # old name, kept so links still work
def flips(
    mode: Literal["for_you", "latest", "following"] = "for_you",
    genre: Optional[str] = None,
    limit: int = Query(8, ge=1, le=20),
    exclude: str = Query("", max_length=4000, description="Comma-separated book ids already on screen"),
    viewer: Optional[Viewer] = Depends(viewer_optional),
):
    seen = [int(x) for x in exclude.split(",") if x.isdecimal() and len(x) < 10]
    return reels_service.feed(viewer, mode, limit, genre, seen)


class FeedEvent(BaseModel):
    book_id: int = Field(..., ge=1, le=2147483647)
    action: Literal["view", "skip", "dwell", "open", "like", "save"]


@router.post("/flips/events", status_code=204)
def feed_event(body: FeedEvent, viewer: Viewer = Depends(viewer_required)):
    """What the reader did with a book in the feed: the taste model learns from it."""
    if not feed_service.record(viewer, body.book_id, body.action):
        raise HTTPException(404, "Book not found")


@router.get("/books/{book_id}/takes")
def takes(book_id: int, viewer: Optional[Viewer] = Depends(viewer_optional)):
    return reels_service.book_takes(book_id, viewer)


@router.post("/takes", status_code=201)
def post_take(body: TakeIn, viewer: Viewer = Depends(viewer_required)):
    return reels_service.post_take(viewer, body.book_id, body.text, body.vibe)


@router.post("/takes/{take_id}/like")
def like_take(take_id: str, viewer: Viewer = Depends(viewer_required)):
    return reels_service.toggle_like(viewer, take_id)


@router.delete("/takes/{take_id}", status_code=204)
def delete_take(take_id: str, viewer: Viewer = Depends(viewer_required)):
    reels_service.delete_take(viewer, take_id)
