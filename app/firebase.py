import firebase_admin
from firebase_admin import credentials, auth
import os

_firebase_initialized = False

def initialize_firebase():

    global _firebase_initialized

    if _firebase_initialized:
        return

    cred_path = os.getenv("FIREBASE_CREDENTIALS")
    if not cred_path or not os.path.exists(cred_path):
        raise FileNotFoundError(f"Firebase credentials file not found at {cred_path}")

    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)
    _firebase_initialized = True
    print("Firebase initialized")

async def verify_firebase_token(token: str) -> dict:
    """
    Firebase ID 토큰 검증
    
    Args:
        id_token: 클라이언트에서 받은 Firebase ID 토큰
    
    Returns:
        decoded_token: 사용자 정보 (uid, email 등)
    
    Raises:
        ValueError: 유효하지 않은 토큰
    """
    try:
        decoded_token = auth.verify_id_token(token)
        return decoded_token
    except Exception as e:
        raise ValueError(f"Invalid token: {str(e)}")