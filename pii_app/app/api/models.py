from pydantic import BaseModel
from typing import List, Optional
from app.core.pii_detector import PIIEntity

class ProcessingRequest(BaseModel):
    """Request model for text processing"""
    text: str

class PIIResponse(BaseModel):
    """Response model for PII detection"""
    pii_detected: bool
    entities: List[PIIEntity]
    message: str

class FileUploadResponse(BaseModel):
    """Response model for file upload"""
    success: bool
    filename: str
    message: str
    file_id: Optional[str] = None

class RedactionRequest(BaseModel):
    """Request model for document redaction"""
    file_id: str
    pii_entities: List[PIIEntity]