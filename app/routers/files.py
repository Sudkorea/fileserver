from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession
from pathlib import Path
import aiofiles
import uuid
import os
import hashlib
from app.database import get_db
from app.schemas import FileCreate, FileResponse, FileListResponse
from app import crud
from app.auth import get_current_user
from app.models import User


router = APIRouter(
    prefix="/files",
    tags=["files"]
)

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./app/uploads")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 32212254720)) # 30GB
ALLOWED_EXTENSIONS = os.getenv("ALLOWED_EXTENSIONS", ".jpg,.jpeg,.png,.pdf,.txt,.docx,.csv,.parquet").split(",")

os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload", response_model=FileResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    description: str = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    파일 업로드

    - file : 업로드할 파일
    - description : 파일 설명(선택사항)
    """

    file_size = 0
    chunk_size = 1024 * 1024 # 1MB

    contents = await file.read()
    file_size = len(contents)
    await file.seek(0)

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size is too large. Maximum size is {MAX_FILE_SIZE} bytes."
        )
    elif file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is empty."
        )

    # 파일명 생성(UUID + 확장자)
    file_extension = Path(file.filename).suffix.lower()
    if file_extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension. Allowed extensions are: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    file_hash = await calculate_file_hash(contents)
    existing_file = await crud.get_file_by_hash(db, file_hash)
    if existing_file:
        # 중복 파일 발견: 새 레코드 생성하지만 파일은 재사용
        file_data = FileCreate(
            filename=file.filename,
            stored_filename=existing_file.stored_filename,  # 기존 파일 재사용!
            file_size=file_size,
            mime_type=file.content_type,
            file_hash=file_hash,
            description=description
        )
        db_file = await crud.create_file(db, file_data, user_id=current_user.id)
        return db_file

    stored_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(UPLOAD_DIR, stored_filename)

    # 파일 저장(비동기 방식)
    try:
        async with aiofiles.open(file_path, "wb") as f:
            await f.write(contents)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {e}"
        )

    # 파일 생성(데이터베이스 저장)
    try:
        file_create = FileCreate(
            filename=file.filename,
            stored_filename=stored_filename,
            file_size=file_size,
            mime_type=file.content_type,
            file_hash=file_hash,
            description=description
        )
        db_file = await crud.create_file(db, file_create, user_id=current_user.id)
        return db_file
    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create file: {e}"
        )
    
@router.get("/{file_id}/download")
async def download_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    파일 다운로드

    - file_id : 다운로드할 파일의 ID
    """
    db_file = await crud.get_file(db, file_id, user_id=current_user.id)
    if not db_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File with id {file_id} not found."
        )

    file_path = os.path.join(UPLOAD_DIR, db_file.stored_filename)

    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found on the server."
        )

    return FileResponse(
        path = file_path,
        filename = db_file.filename,
        media_type = db_file.mime_type
    )

@router.get("/", response_model=FileListResponse)
async def list_files(
    skip: int = 0,
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    파일 목록 조회

    - skip : 건너뛸 파일 수(기본값: 0)
    - limit : 조회할 파일 수(기본값: 10)
    """
    if skip < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Skip must be >= 0."
        )
    if limit <= 0 or limit > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Limit must be between 1 and 100."
        )

    files = await crud.get_files(db, skip, limit, user_id=current_user.id)
    total = await crud.get_file_count(db, user_id=current_user.id)

    return FileListResponse(
        total=total,
        files=files
    )

@router.get("/{file_id}/info", response_model=FileResponse)
async def get_file_info(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    파일 정보 조회

    - file_id : 조회할 파일의 ID
    """
    db_file = await crud.get_file(db, file_id, user_id=current_user.id)
    if not db_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File with id {file_id} not found."
        )
    return db_file

@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    파일 삭제

    - file_id : 삭제할 파일의 ID
    """
    db_file = await crud.get_file(db, file_id, user_id=current_user.id)
    if not db_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File with id {file_id} not found."
        )
    file_path = os.path.join(UPLOAD_DIR, db_file.stored_filename)
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception as e:
        print(f"Failed to delete file: {e}")

    await crud.delete_file(db, file_id, user_id=current_user.id)

    return None

async def calculate_file_hash(contents: bytes) -> str:
    """
    파일 내용의 SHA256 해시 계산
    
    Args:
        contents: 파일 바이너리 내용
    
    Returns:
        64자 16진수 해시 문자열
    """
    sha256_hash = hashlib.sha256()
    sha256_hash.update(contents)
    return sha256_hash.hexdigest()