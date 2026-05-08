from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.responses import RedirectResponse
import httpx
import json
import base64
from sqlmodel import Session, select
from database import get_session
from models import User
from jwt_utils import create_access_token
from config import settings

router = APIRouter(prefix='/auth', tags=['oauth'])

@router.get('/oauth/google')
def google_login():
    '''Redirect to Google OAuth2'''
    google_auth_url = (
        'https://accounts.google.com/o/oauth2/v2/auth?' +
        f'client_id={settings.GOOGLE_CLIENT_ID}' +
        '&response_type=code' +
        '&scope=openid%20email%20profile' +
        f'&redirect_uri={settings.GOOGLE_REDIRECT_URI}' +
        '&prompt=select_account'
    )
    return RedirectResponse(url=google_auth_url)

@router.get('/oauth/callback')
async def oauth_callback(
    code: str, 
    session: Session = Depends(get_session)
):
    '''Handle Google callback, issue YOUR JWT'''
    
    # Exchange code for tokens
    token_url = 'https://oauth2.googleapis.com/token'
    data = {
        'code': code,
        'client_id': settings.GOOGLE_CLIENT_ID,
        'client_secret': settings.GOOGLE_CLIENT_SECRET,
        'redirect_uri': settings.GOOGLE_REDIRECT_URI,
        'grant_type': 'authorization_code'
    }
    
    async with httpx.AsyncClient() as client:
        token_res = await client.post(token_url, data=data)
        tokens = token_res.json()
        
    if 'error' in tokens:
        raise HTTPException(status_code=400, detail='OAuth failed')
    
    # Decode ID Token
    id_token = tokens['id_token']
    payload = id_token.split('.')[1]
    payload += '=' * (4 - len(payload) % 4)
    user_info = json.loads(base64.b64decode(payload))
    
    email = user_info['email']
    name = user_info.get('name', email.split('@')[0])
    
    # Find or create user
    statement = select(User).where(User.email == email)
    user = session.exec(statement).first()
    
    if not user:
        user = User(
            email=email, 
            name=name, 
            role='developer',
            hashed_password='oauth_only'
        )
        session.add(user)
        session.commit()
        session.refresh(user)
    
    # Issue YOUR JWT (not Google's token)
    access_token = create_access_token(
        data={'sub': user.id, 'email': user.email, 'role': user.role}
    )
    
    # Redirect to frontend with token
    return RedirectResponse(
        url=f'{settings.FRONTEND_URL}/oauth/callback?token={access_token}'
    )