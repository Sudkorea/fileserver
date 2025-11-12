from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Optional

# 기본 파일 정보 (공통 필드)
class FileBase(BaseModel):
    filename: str = Field(..., description="원본 파일명")
    description: Optional[str] = Field(None, description="파일 설명")

# 파일 생성 시 (업로드)
class FileCreate(FileBase):
    stored_filename: str
    file_size: int = Field(..., gt=0, description="파일 크기 (바이트)")
    mime_type: Optional[str] = None
    file_hash: Optional[str] = Field(None, max_length=64, description="SHA256 해시")  # 추가

# 파일 응답 (조회)
class FileResponse(FileBase):
    id: int
    stored_filename: str
    file_size: int
    mime_type: Optional[str]
    file_hash: Optional[str]  # 추가
    upload_time: datetime
    user_id: int
    model_config = ConfigDict(from_attributes=True)

class UserResponse(BaseModel):
    id: int
    email: str
    display_name: Optional[str]
    photo_url: Optional[str]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# 파일 목록 응답
class FileListResponse(BaseModel):
    total: int
    files: list[FileResponse]