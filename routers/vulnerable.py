from fastapi import APIRouter, HTTPException, Depends
from sqlmodel import Session, select, text
from typing import Any
from database import get_session
from models import User, Post

router = APIRouter(prefix="/vulnerable", tags=["vulnerable"])

# VULNERABLE: Raw SQL with string formatting (SQL Injection)
@router.get("/users/search")
def search_users_raw(name: str, session: Session = Depends(get_session)):
    # DANGER: f-string in SQL query
    query = text(f"SELECT * FROM users WHERE name LIKE '%{name}%'")
    result = session.exec(query).all()
    return result

# VULNERABLE: No Pydantic validation (accepts any JSON)
@router.put("/users/{user_id}")
def update_user_unsafe(user_id: int, payload: dict, session: Session = Depends(get_session)):
    # Mass assignment vulnerability - accepts any field
    user = session.get(User, user_id)
    for key, value in payload.items():
        setattr(user, key, value)  # Can set role="admin" or hashed_password
    session.add(user)
    session.commit()
    return user

# VULNERABLE: Stores raw HTML without sanitization
@router.post("/posts")
def create_post_xss(title: str, content: str, author_id: int, session: Session = Depends(get_session)):
    post = Post(title=title, content=content, author_id=author_id)
    session.add(post)
    session.commit()
    return post