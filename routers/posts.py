from fastapi import APIRouter, Depends
from sqlmodel import Session

from database import get_session
from lib.sanitizer import sanitize_html, sanitize_plain_text
from models import Post

router = APIRouter(prefix="/posts", tags=["posts"])


@router.post("/")
def create_post_secure(
    title: str,
    content: str,
    author_id: int,
    session: Session = Depends(get_session),
):
    post = Post(
        title=sanitize_plain_text(title),
        content=sanitize_html(content),
        author_id=author_id,
    )
    session.add(post)
    session.commit()
    session.refresh(post)
    return post
