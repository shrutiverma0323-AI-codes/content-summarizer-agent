"""Document processing tools for summarization."""

import logging
import io
from typing import Literal
from langchain_core.tools import tool

from app.utils.file_handler import decode_base64_file, get_file_extension

logger = logging.getLogger(__name__)


def extract_pdf_text(file_bytes: bytes) -> tuple[str, dict]:
    """Extract text from PDF file."""
    import pypdf
    import pdfplumber

    # Try pypdf first (faster for simple PDFs)
    try:
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        text_parts = []
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")

        text = "\n\n".join(text_parts)
        if text.strip():
            return text, {
                "page_count": len(reader.pages),
                "extraction_method": "pypdf"
            }
    except Exception as e:
        logger.debug(f"pypdf extraction failed: {e}")

    # Fallback to pdfplumber (better for complex layouts)
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            text_parts = []
            for page in pdf.pages:
                text_parts.append(page.extract_text() or "")

            return "\n\n".join(text_parts), {
                "page_count": len(pdf.pages),
                "extraction_method": "pdfplumber"
            }
    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        raise ValueError(f"Failed to extract text from PDF: {e}")


def extract_docx_text(file_bytes: bytes) -> tuple[str, dict]:
    """Extract text from Word document."""
    from docx import Document

    doc = Document(io.BytesIO(file_bytes))
    paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]

    # Also extract text from tables
    for table in doc.tables:
        for row in table.rows:
            row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_text:
                paragraphs.append(" | ".join(row_text))

    return "\n\n".join(paragraphs), {
        "paragraph_count": len(doc.paragraphs),
        "table_count": len(doc.tables)
    }


def extract_xlsx_text(file_bytes: bytes) -> tuple[str, dict]:
    """Extract text from Excel file."""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(file_bytes), data_only=True)
    sheets_text = []

    for sheet_name in wb.sheetnames:
        sheet = wb[sheet_name]
        rows = []
        for row in sheet.iter_rows(values_only=True):
            row_values = [str(cell) if cell is not None else "" for cell in row]
            if any(v.strip() for v in row_values):
                rows.append(" | ".join(row_values))

        if rows:
            sheets_text.append(f"## Sheet: {sheet_name}\n\n" + "\n".join(rows))

    return "\n\n".join(sheets_text), {
        "sheet_count": len(wb.sheetnames),
        "sheet_names": wb.sheetnames
    }


def extract_pptx_text(file_bytes: bytes) -> tuple[str, dict]:
    """Extract text from PowerPoint file."""
    from pptx import Presentation

    prs = Presentation(io.BytesIO(file_bytes))
    slides_text = []

    for i, slide in enumerate(prs.slides, 1):
        slide_content = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                slide_content.append(shape.text.strip())

        if slide_content:
            slides_text.append(f"## Slide {i}\n\n" + "\n\n".join(slide_content))

    return "\n\n".join(slides_text), {
        "slide_count": len(prs.slides)
    }


def extract_html_text(file_bytes: bytes) -> tuple[str, dict]:
    """Extract text from HTML file."""
    from bs4 import BeautifulSoup
    import chardet

    # Detect encoding
    detected = chardet.detect(file_bytes)
    encoding = detected.get('encoding', 'utf-8')

    html_content = file_bytes.decode(encoding, errors='replace')
    soup = BeautifulSoup(html_content, 'lxml')

    # Remove script and style elements
    for element in soup(['script', 'style', 'nav', 'footer', 'header']):
        element.decompose()

    # Get title
    title = soup.title.string if soup.title else None

    # Extract text
    text = soup.get_text(separator='\n', strip=True)

    return text, {
        "title": title,
        "encoding": encoding
    }


def extract_text_file(file_bytes: bytes) -> tuple[str, dict]:
    """Extract text from plain text or markdown file."""
    import chardet

    detected = chardet.detect(file_bytes)
    encoding = detected.get('encoding', 'utf-8')

    text = file_bytes.decode(encoding, errors='replace')

    return text, {
        "encoding": encoding,
        "line_count": len(text.splitlines())
    }


@tool
async def summarize_document(
    file_content: str,
    file_name: str,
    summary_length: Literal["brief", "medium", "detailed"] = "medium"
) -> dict:
    """Summarize an uploaded document (PDF, Word, Excel, PowerPoint, text, markdown, HTML).

    Args:
        file_content: Base64-encoded file content
        file_name: Original filename with extension (e.g., 'report.pdf')
        summary_length: Level of detail - 'brief' (1-2 paragraphs), 'medium' (3-5 paragraphs), or 'detailed' (comprehensive)

    Returns:
        Extracted text content with document metadata for summarization
    """
    logger.info(f"[TOOL] summarize_document called: file={file_name}, length={summary_length}")

    try:
        # Decode the file
        file_bytes = decode_base64_file(file_content)
        extension = get_file_extension(file_name)

        logger.info(f"[TOOL] Decoded file: {len(file_bytes)} bytes, extension={extension}")

        # Extract text based on file type
        extractors = {
            '.pdf': extract_pdf_text,
            '.docx': extract_docx_text,
            '.doc': extract_docx_text,
            '.xlsx': extract_xlsx_text,
            '.xls': extract_xlsx_text,
            '.pptx': extract_pptx_text,
            '.ppt': extract_pptx_text,
            '.html': extract_html_text,
            '.htm': extract_html_text,
            '.txt': extract_text_file,
            '.md': extract_text_file,
            '.markdown': extract_text_file,
        }

        extractor = extractors.get(extension)
        if not extractor:
            return {"error": f"Unsupported file type: {extension}. Supported: PDF, Word, Excel, PowerPoint, HTML, text, markdown"}

        text, metadata = extractor(file_bytes)

        if not text.strip():
            return {"error": "No text content could be extracted from the document"}

        word_count = len(text.split())
        logger.info(f"[TOOL] Extracted {word_count} words from {file_name}")

        return {
            "file_name": file_name,
            "file_type": extension,
            "extracted_text": text,
            "word_count": word_count,
            "summary_length": summary_length,
            "metadata": metadata
        }

    except ValueError as e:
        logger.error(f"[TOOL] Validation error: {e}")
        return {"error": str(e)}
    except Exception as e:
        logger.exception("[TOOL] Document processing error")
        return {"error": f"Failed to process document: {str(e)}"}
