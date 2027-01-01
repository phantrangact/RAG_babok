import time

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

DOC_SCOPE = "babok-c1:read"
PDF_SCOPE = "babok-c1:pdf"  # chỉ cấp cho người đã có bản PDF hợp lệ
bearer = HTTPBearer(auto_error=False)


def create_token(secret: str, user: str, scopes: list[str], ttl: int = 3600) -> str:
    return jwt.encode({"sub": user, "scopes": scopes, "exp": int(time.time()) + ttl}, secret, algorithm="HS256")


def current_claims(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    if cred is None:
        raise HTTPException(401, {"code": "unauthenticated", "message": "Cần mã truy cập"})
    try:
        claims = jwt.decode(cred.credentials, request.app.state.settings.jwt_secret, algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        raise HTTPException(401, {"code": "invalid_token", "message": "Mã truy cập không hợp lệ hoặc đã hết hạn"})
    if DOC_SCOPE not in claims.get("scopes", []):
        raise HTTPException(403, {"code": "forbidden", "message": "Tài khoản không có quyền đọc tài liệu này"})
    return claims


def current_user(claims: dict = Depends(current_claims)) -> str:
    return claims["sub"]


def pdf_reader(claims: dict = Depends(current_claims)) -> str:
    if PDF_SCOPE not in claims["scopes"]:
        raise HTTPException(403, {"code": "pdf_forbidden", "message": "Trang gốc chỉ dành cho người đã có bản PDF hợp lệ. Hãy mở trang này trong bản PDF của bạn"})
    return claims["sub"]


def limited_user(request: Request, user: str = Depends(current_user)) -> str:
    wait = request.app.state.limiter.wait(user)
    if wait:
        raise HTTPException(429, {"code": "rate_limited", "message": f"Bạn hỏi quá nhanh. Hãy thử lại sau {wait} giây"}, {"Retry-After": str(wait)})
    return user
