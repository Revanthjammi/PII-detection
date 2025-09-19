from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse, Response
import tempfile
import os
import logging
from typing import List, Optional
import filetype
import json

from app.core.document_processor import DocumentProcessor
from app.core.security import secure_delete, mask_pii
from app.core.pii_detector import PIIEntity
from app.utils.file_handlers import save_upload_file
from .models import PIIResponse, ProcessingRequest

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()
document_processor = DocumentProcessor()

@router.post("/process-text", response_model=PIIResponse)
async def process_text(request: ProcessingRequest):
    """
    Process raw text for PII detection
    """
    try:
        logger.info("Processing text for PII detection")
        pii_entities = document_processor.pii_detector.detect_pii(request.text, "text_input")
        
        return PIIResponse(
            pii_detected=len(pii_entities) > 0,
            entities=pii_entities,
            message="Processing completed successfully"
        )
    except Exception as e:
        logger.error(f"Error processing text: {str(e)}")
        raise HTTPException(status_code=500, detail="Error processing text")

@router.post("/process-file", response_model=PIIResponse)
async def process_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Process uploaded file for PII detection
    """
    temp_file = None
    try:
        logger.info(f"Processing file: {file.filename}")
        
        # Save uploaded file to temporary location
        temp_file = await save_upload_file(file)
        logger.info(f"Saved temporary file: {temp_file}")
        
        # Determine file type
        kind = filetype.guess(temp_file)
        file_type = kind.mime if kind else 'application/octet-stream'
        logger.info(f"Detected file type: {file_type}")
        
        # Process the document
        pii_entities = await document_processor.process_document(temp_file, file_type)
        logger.info(f"Detected {len(pii_entities)} PII entities")
        
        # Schedule secure deletion of temp file
        background_tasks.add_task(secure_delete, temp_file)
        
        return PIIResponse(
            pii_detected=len(pii_entities) > 0,
            entities=pii_entities,
            message="File processed successfully"
        )
        
    except Exception as e:
        logger.error(f"Error processing file: {str(e)}")
        if temp_file and os.path.exists(temp_file):
            secure_delete(temp_file)
        raise HTTPException(status_code=500, detail="Error processing file")

@router.post("/redact-file")
async def redact_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    pii_entities_json: str = Form(...)
):
    """
    Redact PII from uploaded file and return redacted version
    """
    temp_file = None
    try:
        logger.info(f"Starting redaction for file: {file.filename}")
        
        # Save uploaded file to temporary location
        temp_file = await save_upload_file(file)
        logger.info(f"Saved temporary file: {temp_file}")
        
        # Parse PII entities from JSON
        logger.info(f"Raw PII JSON: {pii_entities_json}")
        pii_entities_dict = json.loads(pii_entities_json)
        pii_entities = []
        for entity in pii_entities_dict:
            # Convert string enum values back to Enum objects if needed
            if 'type' in entity and isinstance(entity['type'], str):
                from app.core.pii_detector import PIIType
                entity['type'] = PIIType(entity['type'])
            if 'confidence' in entity and isinstance(entity['confidence'], str):
                from app.core.pii_detector import ConfidenceLevel
                entity['confidence'] = ConfidenceLevel(entity['confidence'])
            pii_entities.append(PIIEntity(**entity))
        
        logger.info(f"Parsed {len(pii_entities)} PII entities")
        
        # Extract text from the file
        text = await extract_text_from_file(temp_file)
        
        # Redact the text
        redacted_text = redact_text_content(text, pii_entities)
        
        # Schedule secure deletion of temp file
        background_tasks.add_task(secure_delete, temp_file)
        
        # Return redacted text as file download
        return Response(
            content=redacted_text,
            media_type="text/plain",
            headers={"Content-Disposition": f"attachment; filename=redacted_{file.filename}.txt"}
        )
        
    except Exception as e:
        logger.error(f"Error redacting file: {str(e)}", exc_info=True)
        if temp_file and os.path.exists(temp_file):
            secure_delete(temp_file)
        raise HTTPException(status_code=500, detail=f"Error redacting file: {str(e)}")

async def extract_text_from_file(file_path: str) -> str:
    """Extract text from any file type"""
    try:
        # Try to read as text first
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except UnicodeDecodeError:
        # If UTF-8 fails, try other encodings
        for encoding in ['latin-1', 'iso-8859-1', 'cp1252']:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
    
    # If all text encodings fail, try to determine file type
    try:
        import filetype
        kind = filetype.guess(file_path)
        if kind:
            file_type = kind.mime
            logger.info(f"Detected file type: {file_type}")
            
            if file_type == 'application/pdf':
                import fitz
                text = ""
                doc = fitz.open(file_path)
                for page in doc:
                    text += page.get_text() + "\n"
                doc.close()
                return text
            elif file_type in ['image/jpeg', 'image/png']:
                from app.utils.ocr_processor import extract_text_with_ocr
                return extract_text_with_ocr(file_path)
            elif file_type == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
                import docx
                doc = docx.Document(file_path)
                return "\n".join([paragraph.text for paragraph in doc.paragraphs])
    except Exception as e:
        logger.error(f"Error extracting text from file: {str(e)}")
    
    # Final fallback
    return "Could not extract text from file for redaction."

def redact_text_content(text: str, pii_entities: List[PIIEntity]) -> str:
    """Redact PII from text content"""
    redacted_text = text
    
    for entity in pii_entities:
        if entity.confidence.value in ['High', 'Medium']:
            # Create replacement based on PII type
            if entity.type.value == "Aadhaar Number":
                if len(entity.text) >= 8:
                    # Try to preserve the original format (spaces/dashes)
                    if ' ' in entity.text or '-' in entity.text:
                        parts = entity.text.replace('-', ' ').split()
                        if len(parts) >= 3:
                            replacement = "XXXX XXXX " + parts[-1]
                        else:
                            replacement = "XXXX XXXX " + entity.text[-4:]
                    else:
                        replacement = "XXXXXXXX" + entity.text[-4:]
                else:
                    replacement = "[AADHAAR_REDACTED]"
            elif entity.type.value == "PAN Number":
                if len(entity.text) >= 10:
                    replacement = "XXXXX" + entity.text[5:9] + "X"
                else:
                    replacement = "[PAN_REDACTED]"
            else:
                replacement = f"[{entity.type.value}_REDACTED]"
            
            # Replace the text (case insensitive)
            import re
            redacted_text = re.sub(re.escape(entity.text), replacement, redacted_text, flags=re.IGNORECASE)
    
    return redacted_text

@router.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy", "message": "PII Sentinel is running"}