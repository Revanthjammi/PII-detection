import os
import logging
from typing import Optional

def secure_delete(file_path: str, passes: int = 3) -> bool:
    """
    Securely delete a file by overwriting it before deletion
    """
    try:
        if not os.path.exists(file_path):
            return True
            
        file_size = os.path.getsize(file_path)
        
        # Overwrite with random data multiple times (DoD 5220.22-M standard)
        for _ in range(passes):
            with open(file_path, 'wb') as f:
                # First pass: overwrite with zeros
                f.write(b'\x00' * file_size)
                # Second pass: overwrite with ones
                f.seek(0)
                f.write(b'\xFF' * file_size)
                # Third pass: overwrite with random data
                f.seek(0)
                f.write(os.urandom(file_size))
                
        # Delete the file
        os.unlink(file_path)
        return True
    except Exception as e:
        logging.error(f"Secure deletion failed for {file_path}: {str(e)}")
        # Fallback to regular deletion
        try:
            os.unlink(file_path)
            return True
        except:
            return False

def mask_pii(text: str, pii_type: str) -> str:
    """
    Mask PII for safe logging
    """
    if pii_type == "Aadhaar Number":
        if len(text) >= 8:
            return text[:4] + "XXXX" + text[-4:]
    elif pii_type == "PAN Number":
        if len(text) >= 6:
            return text[:2] + "XXXX" + text[-4:]
    elif pii_type == "Driving License Number":
        if len(text) >= 8:
            return text[:4] + "XXXX" + text[-4:]
    
    return "XXXX"  # Default masking