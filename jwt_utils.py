# File: jwt_utils.py (hardened)
from jose import JWTError, jwt
from datetime import datetime, timedelta
from uuid import uuid4
from config import settings

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "jti": uuid4().hex,
        "iss": "leanstock",
        "aud": "api-users",
        "type": "access"
    })
    # Explicit algorithm prevents algorithm confusion attacks
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS))
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "jti": uuid4().hex,
        "iss": "leanstock",
        "aud": "api-users",
        "type": "refresh"
    })
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, token_type: str = "access") -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer="leanstock",
            audience="api-users",
            options={
                "require": ["exp", "iat", "sub"],
                "verify_exp": True,
                "verify_iss": True,
                "verify_aud": True
            }
        )
        # Verify token type matches
        if payload.get("type") != token_type:
            raise JWTError("Invalid token type")
        return payload
    except JWTError as e:
        raise JWTError(f"Token validation failed: {str(e)}")
