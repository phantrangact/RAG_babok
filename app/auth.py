import time

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

DOC_SCOPE = "babok-c1:read"
bearer = HTTPBearer(auto_error=False)


def create_token(secret: str, user: str, scopes: list[str], ttl: int = 3600) -> str:
    return jwt.encode({"sub": user, "scopes": scopes, "exp": int(time.time()) + ttl}, secret, algorithm="HS256")


def current_user(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if cred is None:
        raise HTTPException(401, {"code": "unauthenticated", "message": "Cần mã truy cập"})
    try:
        claims = jwt.decode(cred.credentials, request.app.state.settings.jwt_secret, algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        raise HTTPException(401, {"code": "invalid_token", "message": "Mã truy cập không hợp lệ hoặc đã hết hạn"})
    if DOC_SCOPE not in claims.get("scopes", []):
        raise HTTPException(403, {"code": "forbidden", "message": "Tài khoản không có quyền đọc tài liệu này"})
    return claims["sub"]
