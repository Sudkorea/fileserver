from locale import D_FMT
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.firebase import verify_firebase_token
from app.models import User
from sqlalchemy import select

security = HTTPBearer()

async def get_current_user(
    db: AsyncSession = Depends(get_db),
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> User:
    """
    현재 인증된 사용자 가져오기
    
    - HTTP Authorization 헤더에서 토큰 추출
    - Firebase 토큰 검증
    - DB에서 사용자 조회 또는 생성
    
    Returns:
        User: 인증된 사용자 객체
    
    Raises:
        HTTPException: 인증 실패
    """

    token = credentials.credentials

    try:
        decoded_token = await verify_firebase_token(token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )

    firebase_uid = decoded_token.get("uid")
    email = decoded_token.get("email")
    display_name = decoded_token.get("name")
    photo_url = decoded_token.get("picture")

    if not firebase_uid or not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    result = await db.execute(
        select(User).where(User.firebase_uid == firebase_uid)
        )
    user = result.scalar_one_or_none()

    if not user:
        user = User(firebase_uid=firebase_uid, email=email, display_name=display_name, photo_url=photo_url)
        db.add(user)   
        await db.commit()
        await db.refresh(user)
        print(f"User created: {user.id}")

    return user