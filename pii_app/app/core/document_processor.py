import os
import logging
import tempfile
from typing import List, Optional
import fitz  # PyMuPDF
import docx
from PIL import Image
import io

from .pii_detector import PIIDetector, PIIEntity
from app.utils.ocr_processor import extract_text_with_ocr
from app.utils.file_handlers import extract_text_from_txt

# Configure logging
logger = logging.getLogger(__name__)

class DocumentProcessor:
    def __init__(self):
        self.pii_detector = PIIDetector()
        
    async def process_document(self, file_path: str, file_type: str) -> List[PIIEntity]:
        """
        Process document based on file type and extract PII
        """
        try:
            logger.info(f"Processing document: {file_path}, type: {file_type}")
            
            if file_type == 'application/pdf':
                text = await self._extract_text_from_pdf(file_path)
            elif file_type in ['image/jpeg', 'image/png']:
                text = await extract_text_with_ocr(file_path)
            elif file_type == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
                text = await self._extract_text_from_docx(file_path)
            elif file_type == 'text/plain':
                text = await extract_text_from_txt(file_path)
            else:
                logger.warning(f"Unsupported file type: {file_type}, attempting text extraction")
                text = await self._extract_text_from_file(file_path, file_type)
                
            logger.info(f"Extracted {len(text)} characters from document")
            
            # Detect PII in the extracted text
            pii_entities = self.pii_detector.detect_pii(text, os.path.basename(file_path))
            logger.info(f"Detected {len(pii_entities)} PII entities")
            
            return pii_entities
            
        except Exception as e:
            logger.error(f"Error processing document: {str(e)}")
            raise
            
    def redact_document(self, file_path: str, file_type: str, pii_entities: List[PIIEntity]) -> str:
        """
        Create a redacted version of the document
        """
        logger.info(f"Redacting document: {file_path}, type: {file_type}")
        logger.info(f"PII entities to redact: {[e.type for e in pii_entities]}")
        
        try:
            # For all file types, we'll use text-based redaction for simplicity
            # Extract text from the file
            text = self._extract_text_from_file(file_path, file_type)
            
            # Redact the text
            redacted_text = self._redact_text(text, pii_entities)
            
            # Save to a temporary file
            import tempfile
            file_ext = os.path.splitext(file_path)[1] or '.txt'
            fd, output_path = tempfile.mkstemp(suffix=f'_redacted{file_ext}')
            os.close(fd)
            
            logger.info(f"Output path: {output_path}")
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(redacted_text)
            
            logger.info(f"Redaction completed successfully. File size: {os.path.getsize(output_path)} bytes")
            return output_path
            
        except Exception as e:
            logger.error(f"Error in redact_document: {str(e)}", exc_info=True)
            raise
    
    def _extract_text_from_file(self, file_path: str, file_type: str) -> str:
        """Extract text from various file types"""
        try:
            if file_type == 'application/pdf':
                return self._extract_text_from_pdf_sync(file_path)
            elif file_type in ['image/jpeg', 'image/png']:
                return extract_text_with_ocr(file_path)
            elif file_type == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
                return self._extract_text_from_docx_sync(file_path)
            elif file_type == 'text/plain':
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            else:
                # Fallback: try to read as text
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        return f.read()
                except:
                    # Final fallback: try OCR
                    return extract_text_with_ocr(file_path)
        except Exception as e:
            logger.error(f"Error extracting text from file: {str(e)}")
            raise
    
    async def _extract_text_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF file using PyMuPDF"""
        try:
            text = ""
            doc = fitz.open(file_path)
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text += page.get_text() + "\n"
            doc.close()
            
            # If little text was extracted, try OCR
            if len(text.strip()) < 50:
                logger.info("Little text found in PDF, attempting OCR extraction")
                ocr_text = await extract_text_with_ocr(file_path)
                if ocr_text and len(ocr_text.strip()) > len(text.strip()):
                    text = ocr_text
            
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            # Fallback to OCR
            try:
                logger.info("Attempting OCR fallback for PDF")
                return await extract_text_with_ocr(file_path)
            except Exception as ocr_error:
                logger.error(f"OCR fallback also failed: {str(ocr_error)}")
                raise Exception("Failed to extract text from PDF. The file may be corrupted or image-based.")
    
    def _extract_text_from_pdf_sync(self, file_path: str) -> str:
        """Synchronous version of PDF text extraction"""
        try:
            text = ""
            doc = fitz.open(file_path)
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text += page.get_text() + "\n"
            doc.close()
            return text.strip()
        except Exception as e:
            logger.error(f"Error in sync PDF extraction: {str(e)}")
            # Fallback to OCR
            try:
                return extract_text_with_ocr(file_path)
            except Exception as ocr_error:
                logger.error(f"OCR fallback also failed: {str(ocr_error)}")
                raise
    
    async def _extract_text_from_docx(self, file_path: str) -> str:
        """Extract text from DOCX file"""
        try:
            doc = docx.Document(file_path)
            text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from DOCX: {str(e)}")
            raise Exception("Failed to extract text from DOCX file. The file may be corrupted.")
    
    def _extract_text_from_docx_sync(self, file_path: str) -> str:
        """Synchronous version of DOCX text extraction"""
        try:
            doc = docx.Document(file_path)
            text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
            return text.strip()
        except Exception as e:
            logger.error(f"Error in sync DOCX extraction: {str(e)}")
            raise
    
    def _redact_text(self, content: str, pii_entities: List[PIIEntity]) -> str:
        """Redact PII from text content"""
        redacted_content = content
        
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
                redacted_content = re.sub(re.escape(entity.text), replacement, redacted_content, flags=re.IGNORECASE)
        
        return redacted_content