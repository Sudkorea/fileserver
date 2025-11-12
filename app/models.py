from sqlalchemy import Column, Integer, String, DateTime, BigInteger, Index, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    firebase_uid = Column(String(255), unique=True, nullable=False, index=True, comment="Firebase UID")
    email = Column(String(255), unique=True, nullable=False, index=True, comment="이메일")

    display_name = Column(String(255), nullable=True, comment="이름")
    photo_url = Column(String(255), nullable=True, comment="프로필 사진 URL")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="생성 시간")
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), comment="마지막 로그인 시간")

    files = relationship("File", back_populates="user")

    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}')>"

class File(Base):
    __tablename__ = "files"
    
    # 기본키
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # 파일 정보
    filename = Column(String(255), nullable=False, comment="원본 파일명")
    stored_filename = Column(String(255), unique=True, nullable=False, comment="저장된 파일명 (UUID)")
    file_size = Column(BigInteger, nullable=False, comment="파일 크기 (바이트)")
    mime_type = Column(String(100), nullable=True, comment="MIME 타입")
    file_hash = Column(String(64), nullable=True, index=True, comment="SHA256 해시")
    description = Column(String(500), nullable=True, comment="파일 설명")

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, comment="사용자 ID")

    user = relationship("User", back_populates="files")

    # 타임스탬프
    upload_time = Column(DateTime(timezone=True), server_default=func.now(), comment="업로드 시간")
    
    # 인덱스 추가 (검색 최적화)
    __table_args__ = (
        Index('ix_files_file_hash', 'file_hash'),
        Index('ix_files_filename', 'filename'),
        Index('ix_files_user_id', 'user_id'),
    )
    
    def __repr__(self):
        return f"<File(id={self.id}, filename='{self.filename}', size={self.file_size})>"