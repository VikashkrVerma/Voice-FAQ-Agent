from pydantic import BaseModel, EmailStr
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class UserRole(str, Enum):
    EMPLOYEE = "employee"
    HR = "hr"
    IT = "it"
    ADMIN = "admin"

class QuestionRequest(BaseModel):
    question: str
    generate_audio: bool = True
    context: Optional[Dict[str, Any]] = None

class Citation(BaseModel):
    document_id: str
    document_name: str
    page_number: Optional[int] = None
    section: Optional[str] = None
    confidence: float
    excerpt: str

class QuestionResponse(BaseModel):
    answer: str
    citations: List[Citation]
    confidence_score: float
    audio_url: Optional[str] = None
    processing_time: float
    user_id: str
    timestamp: datetime

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    department: str
    role: UserRole = UserRole.EMPLOYEE

class UserProfile(BaseModel):
    user_id: str
    email: str
    full_name: str
    department: str
    role: UserRole
    created_at: datetime
    last_login: Optional[datetime] = None

class DocumentUpload(BaseModel):
    filename: str
    category: str
    content_type: str
    size: int

class DocumentInfo(BaseModel):
    document_id: str
    filename: str
    category: str
    upload_date: datetime
    uploader_id: str
    file_size: int
    processed: bool

class ChatMessage(BaseModel):
    message_id: str
    user_id: str
    question: str
    answer: str
    citations: List[Citation]
    timestamp: datetime
    audio_url: Optional[str] = None

class SystemHealth(BaseModel):
    status: str
    services: Dict[str, Any]
    timestamp: datetime
