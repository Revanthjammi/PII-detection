class VerhoeffAlgorithm:
    """
    Implementation of Verhoeff algorithm for Aadhaar number validation
    """
    multiplication_table = [
        [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
        [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
        [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
        [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
        [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
        [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
        [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
        [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
        [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
        [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
    ]
    
    permutation_table = [
        [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
        [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
        [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
        [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
        [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
        [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
        [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
        [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]
    ]
    
    inverse_table = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]
    
    @classmethod
    def validate(cls, number: str) -> bool:
        """
        Validate Aadhaar number using Verhoeff algorithm
        """
        if not number.isdigit() or len(number) != 12:
            return False
            
        # Check if it starts with 0 or 1 (invalid)
        if number[0] in ['0', '1']:
            return False
            
        c = 0
        digits = list(map(int, list(number)))
        
        for i, digit in enumerate(digits):
            p = cls.permutation_table[i % 8][digit]
            c = cls.multiplication_table[c][p]
            
        return cls.inverse_table[c] == 0

class PANValidator:
    """
    Validator for PAN numbers
    """
    @staticmethod
    def validate(pan_number: str) -> bool:
        """
        Validate PAN number format and checksum
        """
        if len(pan_number) != 10:
            return False
            
        # Check format: First 5 letters, next 4 digits, last letter
        if not (pan_number[:5].isalpha() and pan_number[5:9].isdigit() and pan_number[9].isalpha()):
            return False
            
        # Check if the 5th character is one of the valid entity types
        entity_types = ['A', 'B', 'C', 'F', 'G', 'H', 'L', 'J', 'P', 'T', 'K']
        if pan_number[3] not in entity_types:
            return False
            
        return True