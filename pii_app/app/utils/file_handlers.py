import os
import tempfile
import aiofiles
import logging
from typing import Optional
import filetype
from fastapi import UploadFile, HTTPException
import fitz  # PyMuPDF
import docx
from .ocr_processor import extract_text_with_ocr
import io
from PIL import Image
import pytesseract
from .ocr_processor import _preprocess_image_for_ocr  # Add this import

# Configure logging
logger = logging.getLogger(__name__)

async def save_upload_file(upload_file: UploadFile) -> str:
    """
    Save uploaded file to a temporary location and return the path
    """
    try:
        # Create a temporary file with a proper extension
        file_ext = os.path.splitext(upload_file.filename)[1]
        suffix = file_ext if file_ext else '.tmp'
        
        async with aiofiles.tempfile.NamedTemporaryFile(
            delete=False, 
            suffix=suffix
        ) as tmp:
            content = await upload_file.read()
            await tmp.write(content)
            tmp_path = tmp.name
            
        # Reset file pointer for potential reuse
        await upload_file.seek(0)
        
        return tmp_path
    except Exception as e:
        logger.error(f"Error saving uploaded file: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to save uploaded file")

async def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from PDF file using multiple methods
    """
    text = ""
    try:
        # Method 1: Try PyMuPDF for text extraction
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            page_text = page.get_text()
            text += page_text + "\n"
        
        doc.close()
        
        # If little or no text was extracted, try OCR
        if len(text.strip()) < 50:  # Threshold for considering it image-based
            logger.info("Little text found in PDF, attempting OCR extraction")
            ocr_text = await extract_text_from_pdf_with_ocr(file_path)
            if ocr_text and len(ocr_text.strip()) > len(text.strip()):
                text = ocr_text
        
        return text.strip()
        
    except Exception as e:
        logger.error(f"Error extracting text from PDF: {str(e)}")
        # Fallback to OCR
        try:
            logger.info("Attempting OCR fallback for PDF")
            return await extract_text_from_pdf_with_ocr(file_path)
        except Exception as ocr_error:
            logger.error(f"OCR fallback also failed: {str(ocr_error)}")
            raise HTTPException(
                status_code=400, 
                detail="Failed to extract text from PDF. The file may be corrupted or image-based."
            )

async def extract_text_from_pdf_with_ocr(file_path: str) -> str:
    """
    Extract text from PDF using OCR (for image-based PDFs)
    """
    try:
        full_text = ""
        doc = fitz.open(file_path)
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            
            # Render page to an image
            mat = fitz.Matrix(2, 2)  # Zoom factor 2 for better quality
            pix = page.get_pixmap(matrix=mat)
            
            # Convert to PIL Image
            img_data = pix.tobytes("ppm")
            image = Image.open(io.BytesIO(img_data))
            
            # Preprocess and OCR the image
            processed_image = _preprocess_image_for_ocr(image)
            page_text = pytesseract.image_to_string(processed_image)
            
            full_text += f"--- Page {page_num + 1} ---\n{page_text}\n\n"
        
        doc.close()
        return full_text.strip()
    except Exception as e:
        logger.error(f"PDF OCR failed: {str(e)}")
        raise

async def extract_text_from_docx(file_path: str) -> str:
    """
    Extract text from DOCX file
    """
    try:
        doc = docx.Document(file_path)
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
        return text.strip()
    except Exception as e:
        logger.error(f"Error extracting text from DOCX: {str(e)}")
        raise HTTPException(
            status_code=400, 
            detail="Failed to extract text from DOCX file. The file may be corrupted."
        )

async def extract_text_from_txt(file_path: str) -> str:
    """
    Extract text from plain text file
    """
    try:
        async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
            text = await f.read()
        return text.strip()
    except UnicodeDecodeError:
        # Try different encodings if UTF-8 fails
        try:
            async with aiofiles.open(file_path, 'r', encoding='latin-1') as f:
                text = await f.read()
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from TXT with fallback encoding: {str(e)}")
            raise HTTPException(
                status_code=400, 
                detail="Failed to extract text from text file. Unsupported encoding."
            )
    except Exception as e:
        logger.error(f"Error extracting text from TXT: {str(e)}")
        raise HTTPException(
            status_code=400, 
            detail="Failed to extract text from text file. The file may be corrupted."
        )

async def extract_text_from_image(file_path: str) -> str:
    """
    Extract text from image file using OCR
    """
    try:
        return await extract_text_with_ocr(file_path)
    except Exception as e:
        logger.error(f"Error extracting text from image: {str(e)}")
        raise HTTPException(
            status_code=400, 
            detail="Failed to extract text from image. The file may be corrupted or not contain readable text."
        )

async def get_file_type(file_path: str) -> str:
    """
    Determine file type using filetype library
    """
    try:
        kind = filetype.guess(file_path)
        if kind is None:
            # Fallback to extension-based detection
            return await _get_file_type_by_extension(file_path)
        return kind.mime
    except Exception as e:
        logger.error(f"Error determining file type: {str(e)}")
        # Fallback to extension-based detection
        return await _get_file_type_by_extension(file_path)

async def _get_file_type_by_extension(file_path: str) -> str:
    """
    Fallback method to determine file type by extension
    """
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    
    extension_map = {
        '.pdf': 'application/pdf',
        '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        '.doc': 'application/msword',
        '.txt': 'text/plain',
        '.text': 'text/plain',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.gif': 'image/gif',
        '.bmp': 'image/bmp',
        '.tiff': 'image/tiff',
    }
    
    return extension_map.get(ext, 'application/octet-stream')

def secure_delete_file(file_path: str, passes: int = 3) -> bool:
    """
    Securely delete a file by overwriting it before deletion
    """
    try:
        if not os.path.exists(file_path):
            return True
            
        file_size = os.path.getsize(file_path)
        
        # Overwrite with random data multiple times
        for _ in range(passes):
            with open(file_path, 'wb') as f:
                f.write(os.urandom(file_size))
                
        # Delete the file
        os.unlink(file_path)
        return True
    except Exception as e:
        logger.error(f"Secure deletion failed for {file_path}: {str(e)}")
        # Fallback to regular deletion
        try:
            os.unlink(file_path)
            return True
        except:
            return False

async def cleanup_temp_files(file_paths: list):
    """
    Clean up temporary files
    """
    for file_path in file_paths:
        if file_path and os.path.exists(file_path):
            secure_delete_file(file_path)