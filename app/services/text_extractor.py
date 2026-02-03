"""
Text extraction service for PDF, DOCX, and TXT files.
"""
import os
from typing import Optional
import PyPDF2
from docx import Document
import pdfplumber


def extract_from_txt(file_path: str) -> str:
    """Extract text from TXT file."""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()


def extract_from_pdf(file_path: str) -> str:
    """Extract text from PDF file using pdfplumber."""
    text_parts = []
    
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception as e:
        # Fallback to PyPDF2
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
    
    return '\n'.join(text_parts)


def extract_from_docx(file_path: str) -> str:
    """Extract text from DOCX file."""
    doc = Document(file_path)
    paragraphs = [paragraph.text for paragraph in doc.paragraphs]
    return '\n'.join(paragraphs)


def extract_text(file_path: str) -> Optional[str]:
    """
    Extract text from file based on extension.
    
    Args:
        file_path: Path to the file
        
    Returns:
        Extracted text or None if extraction fails
    """
    if not os.path.exists(file_path):
        return None
    
    ext = os.path.splitext(file_path)[1].lower()
    
    try:
        if ext == '.txt':
            return extract_from_txt(file_path)
        elif ext == '.pdf':
            return extract_from_pdf(file_path)
        elif ext == '.docx':
            return extract_from_docx(file_path)
        else:
            return None
    except Exception as e:
        print(f"Error extracting text from {file_path}: {e}")
        return None


def extract_text_from_bytes(content: bytes, filename: str) -> Optional[str]:
    """
    Extract text from file content bytes.
    
    Args:
        content: File content as bytes
        filename: Original filename (for extension detection)
        
    Returns:
        Extracted text or None if extraction fails
    """
    import tempfile
    
    ext = os.path.splitext(filename)[1].lower()
    
    # Write to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(content)
        tmp_path = tmp.name
    
    try:
        text = extract_text(tmp_path)
        return text
    finally:
        # Cleanup temp file
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
