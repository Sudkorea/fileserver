from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession
from pathlib import Path
import aiofiles
import uuid
import os
import shutil
import errno
import hashlib
import asyncio

from app.database import get_db
from app.schemas import FileCreate, FileResponse, FileListResponse
from app import crud
from app.auth import get_current_user
from app.models import User


########################################################
# 락 관리 (업로드, 삭제)
upload_locks: dict[str, asyncio.Lock] = {}
upload_locks_lock = asyncio.Lock()

async def acquire_upload_lock(file_hash: str) -> asyncio.Lock:
    async with upload_locks_lock:
        lock = upload_locks.get(file_hash)
        if lock is None:
            lock = asyncio.Lock()
            upload_locks[file_hash] = lock
    await lock.acquire()
    return lock

########################################################

delete_locks: dict[str, asyncio.Lock] = {}
delete_locks_lock = asyncio.Lock()

async def acquire_delete_lock(stored_filename: str) -> asyncio.Lock:
    async with delete_locks_lock:
        lock = delete_locks.get(stored_filename)
        if lock is None:
            lock = asyncio.Lock()
            delete_locks[stored_filename] = lock
    await lock.acquire()
    return lock

########################################################

router = APIRouter(
    prefix="/files",
    tags=["files"]
)

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./app/uploads")
TEMP_UPLOAD_DIR = os.getenv("UPLOAD_TEMP_DIR", "./app/uploads_tmp")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 32212254720)) # 30GB
ALLOWED_EXTENSIONS = os.getenv("ALLOWED_EXTENSIONS", ".jpg,.jpeg,.png,.pdf,.txt,.docx,.csv,.parquet").split(",")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(TEMP_UPLOAD_DIR, exist_ok=True)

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

    chunk_size = 8 * 1024 * 1024  # 8MB 청크

    # 파일명 생성(UUID + 확장자)
    file_extension = Path(file.filename).suffix.lower()
    if file_extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension. Allowed extensions are: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    temp_filename = f"{uuid.uuid4().hex}.tmp"
    temp_path = os.path.join(TEMP_UPLOAD_DIR, temp_filename)
    hasher = hashlib.sha256()
    bytes_written = 0

    try:
        async with aiofiles.open(temp_path, "wb") as temp_file:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                bytes_written += len(chunk)
                if bytes_written > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File size is too large. Maximum size is {MAX_FILE_SIZE} bytes."
                    )
                hasher.update(chunk)
                await temp_file.write(chunk)
    except HTTPException:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to buffer upload: {e}"
        )
    finally:
        await file.close()

    if bytes_written == 0:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is empty."
        )

    file_size = bytes_written
    file_hash = hasher.hexdigest()
    lock = await acquire_upload_lock(file_hash)

    db_file = None
    try:
        existing_files = await crud.get_file_by_hash(db, file_hash)
        if existing_files:
            existing_file = existing_files[0]
            if os.path.exists(temp_path):
                os.remove(temp_path)
            file_data = FileCreate(
                filename=file.filename,
                stored_filename=existing_file.stored_filename,
                file_size=file_size,
                mime_type=file.content_type,
                file_hash=file_hash,
                description=description
            )
            db_file = await crud.create_file(db, file_data, user_id=current_user.id)
        else:
            stored_filename = f"{uuid.uuid4()}{file_extension}"
            file_path = os.path.join(UPLOAD_DIR, stored_filename)

            try:
                os.replace(temp_path, file_path)
            except OSError as move_error:
                if move_error.errno == errno.EXDEV:
                    try:
                        shutil.move(temp_path, file_path)
                    except Exception as copy_error:
                        raise HTTPException(
                            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Failed to move uploaded file across devices: {copy_error}"
                        )
                else:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"Failed to move uploaded file: {move_error}"
                    )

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
            except Exception as e:
                if os.path.exists(file_path):
                    os.remove(file_path)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to create file: {e}"
                )
    finally:
        lock.release()
        async with upload_locks_lock:
            if not lock.locked():
                upload_locks.pop(file_hash, None)
        if os.path.exists(temp_path):
            os.remove(temp_path)

    return db_file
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

    lock = await acquire_delete_lock(db_file.stored_filename)
    try:
        same_hash_files = await crud.get_file_by_hash(db, db_file.file_hash)
        should_delete_physical = len(same_hash_files) == 1

        file_path = os.path.join(UPLOAD_DIR, db_file.stored_filename)
        if should_delete_physical and os.path.exists(file_path):
            os.remove(file_path)
        await crud.delete_file(db, file_id, user_id=current_user.id)
    finally:
        lock.release()
        async with delete_locks_lock:
            if not lock.locked():
                delete_locks.pop(db_file.stored_filename, None)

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