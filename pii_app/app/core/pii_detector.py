import re
import logging
from enum import Enum
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from .validation import VerhoeffAlgorithm, PANValidator

class PIIType(str, Enum):
    AADHAAR = "Aadhaar Number"
    PAN = "PAN Number"
    DRIVING_LICENSE = "Driving License Number"
    UNKNOWN = "Unknown PII"

class ConfidenceLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

@dataclass
class PIIEntity:
    type: PIIType
    text: str
    confidence: ConfidenceLevel
    location: str  # page number or file name
    context: str = ""

class PIIDetector:
    def __init__(self):
        self.aadhaar_pattern = re.compile(r'\b[2-9]{1}[0-9]{3}\s[0-9]{4}\s[0-9]{4}\b|\b[2-9]{1}[0-9]{11}\b')
        self.pan_pattern = re.compile(r'[A-Z]{5}[0-9]{4}[A-Z]{1}')
        self.dl_keywords = ['driving license', 'dl no', 'license no', 'rto', 'transport authority']
        self.aadhaar_keywords = ['aadhaar', 'uidai', 'unique identification authority of india']
        self.pan_keywords = ['pan', 'permanent account number', 'income tax']
        
    def detect_pii(self, text: str, source: str = "text") -> List[PIIEntity]:
        entities = []
        
        # Detect Aadhaar numbers
        entities.extend(self._detect_aadhaar(text, source))
        
        # Detect PAN numbers
        entities.extend(self._detect_pan(text, source))
        
        # Detect Driving License numbers
        entities.extend(self._detect_driving_license(text, source))
        
        return entities
    
    def _detect_aadhaar(self, text: str, source: str) -> List[PIIEntity]:
        entities = []
        matches = self.aadhaar_pattern.finditer(text)
        
        for match in matches:
            aadhaar_number = match.group().replace(" ", "")
            context = text[max(0, match.start()-50):min(len(text), match.end()+50)]
            
            # Validate checksum
            is_valid = VerhoeffAlgorithm.validate(aadhaar_number)
            
            # Check for contextual keywords
            has_context = any(keyword in context.lower() for keyword in self.aadhaar_keywords)
            
            # Determine confidence level
            if is_valid and has_context:
                confidence = ConfidenceLevel.HIGH
            elif is_valid or has_context:
                confidence = ConfidenceLevel.MEDIUM
            else:
                confidence = ConfidenceLevel.LOW
                
            entities.append(PIIEntity(
                type=PIIType.AADHAAR,
                text=match.group(),
                confidence=confidence,
                location=source,
                context=context
            ))
            
        return entities
    
    def _detect_pan(self, text: str, source: str) -> List[PIIEntity]:
        entities = []
        matches = self.pan_pattern.finditer(text)
        
        for match in matches:
            pan_number = match.group()
            context = text[max(0, match.start()-50):min(len(text), match.end()+50)]
            
            # Validate PAN format and checksum
            is_valid = PANValidator.validate(pan_number)
            
            # Check for contextual keywords
            has_context = any(keyword in context.lower() for keyword in self.pan_keywords)
            
            # Determine confidence level
            if is_valid and has_context:
                confidence = ConfidenceLevel.HIGH
            elif is_valid or has_context:
                confidence = ConfidenceLevel.MEDIUM
            else:
                confidence = ConfidenceLevel.LOW
                
            entities.append(PIIEntity(
                type=PIIType.PAN,
                text=pan_number,
                confidence=confidence,
                location=source,
                context=context
            ))
            
        return entities
    
    def _detect_driving_license(self, text: str, source: str) -> List[PIIEntity]:
        entities = []
        
        # Look for DL number patterns (state-specific patterns)
        dl_patterns = [
            r'[A-Z]{2}\s?\d{1,2}\s?[A-Z]{1,2}\s?\d{4}\s?\d{7}',  # Standard format
            r'DL\s?[Nn]o[\.]?\s?[:]?\s?[A-Z0-9]{10,16}',  # DL No: format
            r'[A-Z]{2}\d{2}\s?\d{4}\s?\d{7}',  # Without spaces
        ]
        
        for pattern in dl_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                dl_number = match.group()
                context = text[max(0, match.start()-50):min(len(text), match.end()+50)]
                
                # Check for contextual keywords
                has_context = any(keyword in context.lower() for keyword in self.dl_keywords)
                
                # Determine confidence level
                if has_context:
                    confidence = ConfidenceLevel.HIGH
                else:
                    confidence = ConfidenceLevel.MEDIUM
                    
                entities.append(PIIEntity(
                    type=PIIType.DRIVING_LICENSE,
                    text=dl_number,
                    confidence=confidence,
                    location=source,
                    context=context
                ))
        
        return entities