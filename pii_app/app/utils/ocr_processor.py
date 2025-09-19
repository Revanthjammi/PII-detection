import os
import logging
import tempfile
from typing import Optional
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
import fitz  # PyMuPDF for PDF to image conversion
from fastapi import HTTPException
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Configure logging
logger = logging.getLogger(__name__)

# Check if Tesseract is available
try:
    # Test if Tesseract is accessible
    pytesseract.get_tesseract_version()
    TESSERACT_AVAILABLE = True
    logger.info("Tesseract OCR is available")
except (pytesseract.TesseractNotFoundError, Exception) as e:
    TESSERACT_AVAILABLE = False
    logger.warning(f"Tesseract OCR is not available: {str(e)}")
    logger.warning("Image-based documents will not be processed.")

async def extract_text_with_ocr(file_path: str, lang: str = 'eng') -> str:
    """
    Extract text from image or PDF using OCR
    """
    if not TESSERACT_AVAILABLE:
        raise HTTPException(
            status_code=500, 
            detail="OCR functionality is not available. Please install Tesseract OCR."
        )
    
    try:
        file_ext = os.path.splitext(file_path)[1].lower()
        
        if file_ext == '.pdf':
            return await _extract_text_from_pdf_with_ocr(file_path, lang)
        else:
            return await _extract_text_from_image_with_ocr(file_path, lang)
            
    except Exception as e:
        logger.error(f"OCR extraction failed: {str(e)}")
        raise HTTPException(
            status_code=400, 
            detail=f"Failed to extract text using OCR: {str(e)}"
        )

async def _extract_text_from_image_with_ocr(image_path: str, lang: str = 'eng') -> str:
    """
    Extract text from image file using OCR with preprocessing
    """
    try:
        # Open and preprocess the image
        image = Image.open(image_path)
        processed_image = _preprocess_image_for_ocr(image)
        
        # Use Tesseract to do OCR on the processed image
        text = pytesseract.image_to_string(processed_image, lang=lang)
        
        return text.strip()
    except Exception as e:
        logger.error(f"Image OCR failed: {str(e)}")
        raise

async def _extract_text_from_pdf_with_ocr(pdf_path: str, lang: str = 'eng') -> str:
    """
    Convert PDF pages to images and extract text using OCR
    """
    try:
        full_text = ""
        doc = fitz.open(pdf_path)
        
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
            text = pytesseract.image_to_string(processed_image, lang=lang)
            
            full_text += f"--- Page {page_num + 1} ---\n{text}\n\n"
        
        doc.close()
        return full_text.strip()
    except Exception as e:
        logger.error(f"PDF OCR failed: {str(e)}")
        raise

def _preprocess_image_for_ocr(image: Image.Image) -> Image.Image:
    """
    Preprocess image to improve OCR accuracy
    """
    try:
        # Convert to grayscale if not already
        if image.mode != 'L':
            image = image.convert('L')
        
        # Enhance contrast
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(2.0)
        
        # Enhance sharpness
        enhancer = ImageEnhance.Sharpness(image)
        image = enhancer.enhance(2.0)
        
        # Apply slight blur to reduce noise
        image = image.filter(ImageFilter.MedianFilter(size=3))
        
        # Binarize the image (convert to black and white)
        threshold = 140
        image = image.point(lambda p: p > threshold and 255)
        
        return image
    except Exception as e:
        logger.error(f"Image preprocessing failed: {str(e)}")
        return image  # Return original if preprocessing fails

def is_ocr_available() -> bool:
    """
    Check if OCR functionality is available
    """
    return TESSERACT_AVAILABLE

def get_supported_ocr_languages() -> list:
    """
    Get list of supported OCR languages
    """
    if not TESSERACT_AVAILABLE:
        return []
    
    try:
        languages = pytesseract.get_languages()
        return languages
    except:
        return ['eng']  # Default to English if language detection fails

async def extract_text_from_scanned_pdf(pdf_path: str, lang: str = 'eng') -> str:
    """
    Specialized function for scanned PDFs (alias for PDF OCR)
    """
    return await _extract_text_from_pdf_with_ocr(pdf_path, lang)

# For PDF to image conversion
import io

async def pdf_page_to_image(pdf_path: str, page_num: int = 0, dpi: int = 300) -> Image.Image:
    """
    Convert a specific PDF page to an image
    """
    try:
        doc = fitz.open(pdf_path)
        page = doc.load_page(page_num)
        
        # Calculate zoom factor based on DPI
        zoom = dpi / 72
        mat = fitz.Matrix(zoom, zoom)
        
        pix = page.get_pixmap(matrix=mat)
        img_data = pix.tobytes("ppm")
        image = Image.open(io.BytesIO(img_data))
        
        doc.close()
        return image
    except Exception as e:
        logger.error(f"PDF to image conversion failed: {str(e)}")
        raise

async def ocr_with_custom_config(image_path: str, config: str = '', lang: str = 'eng') -> str:
    """
    Perform OCR with custom Tesseract configuration
    """
    if not TESSERACT_AVAILABLE:
        raise HTTPException(
            status_code=500, 
            detail="OCR functionality is not available."
        )
    
    try:
        image = Image.open(image_path)
        text = pytesseract.image_to_string(image, lang=lang, config=config)
        return text.strip()
    except Exception as e:
        logger.error(f"Custom OCR failed: {str(e)}")
        raise