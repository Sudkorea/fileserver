from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models import File
from app.schemas import FileCreate
from typing import Optional

# 파일 생성하기 (업로드)
async def create_file(db: AsyncSession, file: FileCreate) -> File:
    db_file = File(
        filename=file.filename,
        stored_filename=file.stored_filename,
        file_size=file.file_size,
        mime_type=file.mime_type,
        description=file.description
    )
    db.add(db_file)
    await db.commit()
    await db.refresh(db_file)
    return db_file

# 파일 조회하기
async def get_file(db: AsyncSession, file_id: int) -> Optional[File]:
    result = await db.execute(select(File).where(File.id == file_id))
    return result.scalar_one_or_none()

# 파일 목록 조회하기
async def get_files(db: AsyncSession, skip: int = 0, limit: int = 10) -> list[File]:
    result = await db.execute(select(File).offset(skip).limit(limit))
    return result.scalars().all()

# 해시로 파일 찾기
async def get_file_by_hash(db: AsyncSession, file_hash: str) -> Optional[File]:
    """파일 해시로 중복 파일 검색"""
    result = await db.execute(
        select(File).where(File.file_hash == file_hash)
    )
    return result.scalar_one_or_none()

# 파일 개수 조회하기
async def get_file_count(db: AsyncSession) -> int:
    result = await db.execute(select(func.count(File.id)))
    return result.scalar_one()

# 파일 삭제하기
async def delete_file(db: AsyncSession, file_id: int) -> bool:
    db_file = await get_file(db, file_id)
    if not db_file:
        return False
    await db.delete(db_file)
    await db.commit()
    return True

# 파일 업데이트하기
async def update_file(db: AsyncSession, file_id: int, file: FileCreate) -> Optional[File]:
    db_file = await get_file(db, file_id)
    if not db_file:
        return None
    db_file.filename = file.filename
    db_file.description = file.description
    db.add(db_file)
    await db.commit()
    await db.refresh(db_file)
    return db_file