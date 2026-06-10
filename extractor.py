import os
import base64
import fitz  # PyMuPDF
from docx import Document

def get_pdf_page_count(file) -> int:
    """Quick helper to get total pages of a PDF without fully loading it into memory."""
    try:
        file.seek(0)
        file_bytes = file.getvalue()
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        return len(doc)
    except:
        return 0

def render_pdf_to_images(pages) -> dict:
    """Helper to render selected PDF pages into Base64 JPEG strings."""
    base64_images = []
    for page in pages:
        pix = page.get_pixmap(dpi=96)
        img_bytes = pix.tobytes("jpeg")
        encoded_image = base64.b64encode(img_bytes).decode("utf-8")
        base64_images.append(encoded_image)
    
    return {
        "type": "scanned_pdf",
        "images": base64_images
    }

def extract_from_pdf(file, force_ocr: bool = False, start_page: int = 1, end_page: int = None) -> dict:
    """
    Reads a PDF. Sub-selects the requested page range, then extracts text 
    or renders images for only those specific pages.
    """
    try:
        file_bytes = file.getvalue()
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        total_pages = len(doc)
        
        # Set default end_page if none provided or out of bounds
        if end_page is None or end_page > total_pages:
            end_page = total_pages
            
        # Convert to 0-based index for PyMuPDF
        start_idx = max(0, start_page - 1)
        end_idx = min(total_pages, end_page)
        
        # Sub-select only the requested pages
        selected_pages = [doc[i] for i in range(start_idx, end_idx)]
        
        # If OCR mode is forced, skip text extraction
        if force_ocr:
            return render_pdf_to_images(selected_pages)
            
        text_content = []
        for page in selected_pages:
            text = page.get_text()
            if text:
                text_content.append(text)
        
        full_text = "\n".join(text_content).strip()
        
        # Fallback to OCR if no text is found in the selected range
        if not full_text:
            return render_pdf_to_images(selected_pages)
        
        return {
            "type": "text",
            "content": full_text
        }
        
    except Exception as e:
        raise RuntimeError(f"Error processing PDF with PyMuPDF: {e}")

def extract_text_from_docx(file) -> dict:
    """Extracts text paragraph-by-paragraph from a DOCX file."""
    try:
        doc = Document(file)
        text_content = []
        for paragraph in doc.paragraphs:
            if paragraph.text:
                text_content.append(paragraph.text)
        return {
            "type": "text",
            "content": "\n".join(text_content)
        }
    except Exception as e:
        raise RuntimeError(f"Error reading DOCX file: {e}")

def extract_text_from_txt(file) -> dict:
    """Extracts text from a plain TXT file."""
    try:
        raw_data = file.read()
        if isinstance(raw_data, bytes):
            text = raw_data.decode("utf-8", errors="ignore")
        else:
            text = raw_data
        return {
            "type": "text",
            "content": text
        }
    except Exception as e:
        raise RuntimeError(f"Error reading TXT file: {e}")

def extract_source_material(file, file_name: str, force_ocr: bool = False, start_page: int = 1, end_page: int = None) -> dict:
    """
    Main entry point. Automatically detects file type and extracts 
    either digital text or base64 images within the selected page range.
    """
    _, file_extension = os.path.splitext(file_name.lower())
    
    if file_extension == ".pdf":
        return extract_from_pdf(file, force_ocr, start_page, end_page)
    elif file_extension == ".docx":
        return extract_text_from_docx(file)
    elif file_extension in [".txt", ".text"]:
        return extract_text_from_txt(file)
    else:
        raise ValueError(f"Unsupported file format: {file_extension}. Please upload PDF, DOCX, or TXT.")