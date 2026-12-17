"""Extract text from various document formats for the GAIA Knowledge Engine."""
import io, re
from typing import List, Dict, Tuple

# Supported formats (extensible)
SUPPORTED_MIMES = {
    'application/pdf': 'pdf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
    'application/msword': 'docx',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
    'text/plain': 'txt',
    'text/markdown': 'md',
    'text/html': 'html',
    'text/csv': 'csv',
    'application/json': 'json',
    'application/xml': 'xml',
    'text/xml': 'xml',
    # Audio (via OpenAI Whisper)
    'audio/mpeg': 'audio',
    'audio/mp3': 'audio',
    'audio/wav': 'audio',
    'audio/x-wav': 'audio',
    'audio/mp4': 'audio',
    'audio/m4a': 'audio',
    'audio/x-m4a': 'audio',
    'audio/webm': 'audio',
    'audio/ogg': 'audio',
    'audio/flac': 'audio',
    # Video (Whisper accepts these directly, extracts audio track)
    'video/mp4': 'video',
    'video/quicktime': 'video',
    'video/x-msvideo': 'video',
    'video/webm': 'video',
    'video/x-matroska': 'video',
    # Images (via OpenAI Vision OCR)
    'image/jpeg': 'image',
    'image/jpg': 'image',
    'image/png': 'image',
    'image/webp': 'image',
    'image/tiff': 'image',
    'image/bmp': 'image',
    'image/heic': 'image',
}

UNSUPPORTED_MIMES = {
    'audio/mpeg': 'Audio files (MP3). Whisper transcription pending — add OPENAI_API_KEY to enable.',
    'audio/wav':  'Audio files (WAV). Whisper transcription pending.',
    'audio/mp4':  'Audio files (M4A). Whisper transcription pending.',
    'video/mp4':  'Video files (MP4). Requires ffmpeg + Whisper (not yet supported).',
    'video/quicktime': 'Video files (MOV). Requires ffmpeg + Whisper (not yet supported).',
    'image/jpeg': 'Image OCR (JPEG). Requires PaddleOCR setup — add OCR_MODEL config.',
    'image/png':  'Image OCR (PNG). Requires PaddleOCR setup.',
    'application/zip': 'Archive files (ZIP) not supported directly. Extract and upload files individually.',
    'application/x-tar': 'Archive files (TAR) not supported directly.',
}

def is_supported(mime: str, filename: str = '') -> Tuple[bool, str]:
    """Check if format is supported. Returns (ok, format_or_error)."""
    mime = (mime or '').lower().split(';')[0].strip()
    ext = filename.lower().rsplit('.', 1)[-1] if '.' in filename else ''
    
    if mime in SUPPORTED_MIMES:
        return True, SUPPORTED_MIMES[mime]
    if mime in UNSUPPORTED_MIMES:
        return False, UNSUPPORTED_MIMES[mime]
    
    # Fallback: check by extension
    ext_map = {
        'pdf':'pdf','docx':'docx','doc':'docx','pptx':'pptx','ppt':'pptx',
        'xlsx':'xlsx','xls':'xlsx','txt':'txt','md':'md','markdown':'md',
        'html':'html','htm':'html','csv':'csv','json':'json','xml':'xml',
        'mp3':'audio-unsupported','wav':'audio-unsupported','m4a':'audio-unsupported',
        'mp4':'video-unsupported','mov':'video-unsupported',
        'jpg':'image-unsupported','jpeg':'image-unsupported','png':'image-unsupported',
        'zip':'archive-unsupported','tar':'archive-unsupported','gz':'archive-unsupported',
    }
    fmt = ext_map.get(ext)
    if not fmt:
        return False, f"Unsupported format '{ext or mime or 'unknown'}'. Supported: PDF, DOCX, PPTX, XLSX, TXT, MD, HTML, CSV, JSON, XML."
    if fmt.endswith('-unsupported'):
        return False, f"{ext.upper()} files not yet supported. Coming soon."
    return True, fmt

def extract_text(contents: bytes, fmt: str, filename: str = '', mime: str = '') -> List[Dict]:
    """
    Extract text from file contents. Returns list of chunks.
    Handles documents (native), audio/video (Whisper), images (Vision OCR).
    """
    if fmt == 'pdf':
        return _extract_pdf(contents)
    if fmt == 'docx':
        return _extract_docx(contents)
    if fmt == 'pptx':
        return _extract_pptx(contents)
    if fmt == 'xlsx':
        return _extract_xlsx(contents)
    if fmt == 'html':
        return _extract_html(contents)
    if fmt in ('txt', 'md'):
        return _extract_text(contents, fmt)
    if fmt == 'csv':
        return _extract_csv(contents)
    if fmt == 'json':
        return _extract_json(contents)
    if fmt == 'xml':
        return _extract_xml(contents)
    if fmt in ('audio', 'video'):
        from app.services.knowledge_media import transcribe_audio
        return transcribe_audio(contents, filename=filename, mime=mime)
    if fmt == 'image':
        from app.services.knowledge_media import extract_image_ocr
        return extract_image_ocr(contents, filename=filename, mime=mime)
    raise ValueError(f"No extractor for format: {fmt}")

def _extract_pdf(contents: bytes) -> List[Dict]:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise RuntimeError("pypdf not installed — add to requirements.txt")
    
    reader = PdfReader(io.BytesIO(contents))
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ''
        if text.strip():
            pages.append({
                'text': text,
                'page': i + 1,
                'heading_path': [],
                'metadata': {'source_type': 'pdf_page'}
            })
    return pages

def _extract_docx(contents: bytes) -> List[Dict]:
    try:
        from docx import Document as DocxDocument
    except ImportError:
        raise RuntimeError("python-docx not installed")
    
    doc = DocxDocument(io.BytesIO(contents))
    chunks = []
    current_heading = []
    buffer = []
    
    for para in doc.paragraphs:
        style = para.style.name if para.style else ''
        text = para.text.strip()
        if not text:
            continue
        
        # Heading detection
        if style.startswith('Heading 1'):
            if buffer:
                chunks.append(_flush_chunk(buffer, current_heading[:], None))
                buffer = []
            current_heading = [text]
        elif style.startswith('Heading 2'):
            if buffer:
                chunks.append(_flush_chunk(buffer, current_heading[:], None))
                buffer = []
            current_heading = current_heading[:1] + [text]
        elif style.startswith('Heading'):
            if buffer:
                chunks.append(_flush_chunk(buffer, current_heading[:], None))
                buffer = []
            current_heading = current_heading + [text]
        else:
            buffer.append(text)
    
    if buffer:
        chunks.append(_flush_chunk(buffer, current_heading[:], None))
    
    return chunks

def _extract_pptx(contents: bytes) -> List[Dict]:
    try:
        from pptx import Presentation
    except ImportError:
        raise RuntimeError("python-pptx not installed")
    
    prs = Presentation(io.BytesIO(contents))
    slides = []
    for i, slide in enumerate(prs.slides):
        texts = []
        for shape in slide.shapes:
            if hasattr(shape, 'text') and shape.text.strip():
                texts.append(shape.text.strip())
        if texts:
            slides.append({
                'text': '\n'.join(texts),
                'page': i + 1,
                'heading_path': [f'Slide {i+1}'],
                'metadata': {'source_type': 'pptx_slide'}
            })
    return slides

def _extract_xlsx(contents: bytes) -> List[Dict]:
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise RuntimeError("openpyxl not installed")
    
    wb = load_workbook(io.BytesIO(contents), read_only=True, data_only=True)
    sheets = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) if c is not None else '' for c in row]
            if any(c.strip() for c in cells):
                rows.append(' | '.join(cells))
        if rows:
            sheets.append({
                'text': '\n'.join(rows),
                'page': None,
                'heading_path': [sheet_name],
                'metadata': {'source_type': 'xlsx_sheet', 'rows': len(rows)}
            })
    wb.close()
    return sheets

def _extract_html(contents: bytes) -> List[Dict]:
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        raise RuntimeError("beautifulsoup4 not installed")
    
    soup = BeautifulSoup(contents, 'html.parser')
    for tag in soup(['script', 'style', 'noscript']):
        tag.decompose()
    text = soup.get_text(separator='\n')
    # Collapse whitespace
    lines = [l.strip() for l in text.split('\n')]
    lines = [l for l in lines if l]
    return [{
        'text': '\n'.join(lines),
        'page': None,
        'heading_path': [],
        'metadata': {'source_type': 'html'}
    }]

def _extract_text(contents: bytes, fmt: str) -> List[Dict]:
    try:
        text = contents.decode('utf-8')
    except UnicodeDecodeError:
        text = contents.decode('latin-1', errors='ignore')
    return [{
        'text': text,
        'page': None,
        'heading_path': [],
        'metadata': {'source_type': fmt}
    }]

def _extract_csv(contents: bytes) -> List[Dict]:
    try:
        import csv
        from io import StringIO
    except ImportError:
        raise RuntimeError("csv module not available")
    
    try:
        text = contents.decode('utf-8')
    except UnicodeDecodeError:
        text = contents.decode('latin-1', errors='ignore')
    
    reader = csv.reader(StringIO(text))
    rows = list(reader)
    if not rows:
        return []
    
    # First row = headers
    headers = rows[0]
    # Build structured text
    lines = [' | '.join(headers)]
    for row in rows[1:]:
        lines.append(' | '.join(row))
    
    return [{
        'text': '\n'.join(lines),
        'page': None,
        'heading_path': [],
        'metadata': {'source_type': 'csv', 'row_count': len(rows) - 1, 'headers': headers}
    }]

def _extract_json(contents: bytes) -> List[Dict]:
    import json
    try:
        text = contents.decode('utf-8')
        data = json.loads(text)
    except Exception as e:
        return [{'text': contents.decode('utf-8', errors='ignore'), 'page': None, 'heading_path': [], 'metadata': {'source_type': 'json_raw'}}]
    
    # Pretty-print to make chunking easier
    pretty = json.dumps(data, indent=2, ensure_ascii=False)
    return [{
        'text': pretty,
        'page': None,
        'heading_path': [],
        'metadata': {'source_type': 'json'}
    }]

def _extract_xml(contents: bytes) -> List[Dict]:
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(contents, 'xml')
        text = soup.get_text(separator='\n')
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        return [{'text': '\n'.join(lines), 'page': None, 'heading_path': [], 'metadata': {'source_type': 'xml'}}]
    except Exception:
        return [{'text': contents.decode('utf-8', errors='ignore'), 'page': None, 'heading_path': [], 'metadata': {'source_type': 'xml_raw'}}]

def _flush_chunk(buffer: List[str], heading_path: List[str], page: int) -> Dict:
    return {
        'text': '\n\n'.join(buffer),
        'page': page,
        'heading_path': heading_path,
        'metadata': {'source_type': 'docx'}
    }

def chunk_text(extracted: List[Dict], target_tokens: int = 800, overlap_tokens: int = 100) -> List[Dict]:
    """
    Split extracted text into chunks with overlap.
    Uses ~4 chars/token approximation (no tiktoken dependency).
    Returns list of chunks: [{"content": "...", "page": int|null, "heading_path": [...], "tokens": int, "start_char": int, "end_char": int}]
    """
    CHARS_PER_TOKEN = 4
    target_chars = target_tokens * CHARS_PER_TOKEN
    overlap_chars = overlap_tokens * CHARS_PER_TOKEN
    
    all_chunks = []
    for section in extracted:
        text = section['text'].strip()
        if not text:
            continue
        
        page = section.get('page')
        heading_path = section.get('heading_path') or []
        
        if len(text) <= target_chars:
            all_chunks.append({
                'content': text,
                'page': page,
                'heading_path': heading_path,
                'tokens': len(text) // CHARS_PER_TOKEN,
                'start_char': 0,
                'end_char': len(text),
                'metadata': section.get('metadata', {})
            })
            continue
        
        # Split by paragraphs first to keep semantic boundaries
        paragraphs = re.split(r'\n\s*\n', text)
        current = ''
        current_start = 0
        pos = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                pos += 2
                continue
            
            para_len = len(para)
            
            # If single paragraph is too big, split by sentences
            if para_len > target_chars:
                # Flush current
                if current.strip():
                    all_chunks.append({
                        'content': current.strip(),
                        'page': page,
                        'heading_path': heading_path,
                        'tokens': len(current) // CHARS_PER_TOKEN,
                        'start_char': current_start,
                        'end_char': current_start + len(current),
                        'metadata': section.get('metadata', {})
                    })
                    current = ''
                
                # Split paragraph by sentences
                sentences = re.split(r'(?<=[.!?])\s+', para)
                sent_buf = ''
                sent_start = pos
                for sent in sentences:
                    if len(sent_buf) + len(sent) > target_chars and sent_buf:
                        all_chunks.append({
                            'content': sent_buf.strip(),
                            'page': page,
                            'heading_path': heading_path,
                            'tokens': len(sent_buf) // CHARS_PER_TOKEN,
                            'start_char': sent_start,
                            'end_char': sent_start + len(sent_buf),
                            'metadata': section.get('metadata', {})
                        })
                        # Overlap: last portion of prev chunk
                        sent_buf = sent_buf[-overlap_chars:] if overlap_chars < len(sent_buf) else sent_buf
                        sent_start = sent_start + len(sent_buf) - len(sent_buf[-overlap_chars:] if overlap_chars < len(sent_buf) else sent_buf)
                    sent_buf += (' ' if sent_buf else '') + sent
                if sent_buf.strip():
                    all_chunks.append({
                        'content': sent_buf.strip(),
                        'page': page,
                        'heading_path': heading_path,
                        'tokens': len(sent_buf) // CHARS_PER_TOKEN,
                        'start_char': sent_start,
                        'end_char': sent_start + len(sent_buf),
                        'metadata': section.get('metadata', {})
                    })
            else:
                if len(current) + para_len + 2 > target_chars and current.strip():
                    # Flush current chunk
                    all_chunks.append({
                        'content': current.strip(),
                        'page': page,
                        'heading_path': heading_path,
                        'tokens': len(current) // CHARS_PER_TOKEN,
                        'start_char': current_start,
                        'end_char': current_start + len(current),
                        'metadata': section.get('metadata', {})
                    })
                    # Overlap
                    current = current[-overlap_chars:] + '\n\n' + para if overlap_chars < len(current) else para
                    current_start = current_start + para_len - len(current)
                else:
                    if not current:
                        current_start = pos
                    current += ('\n\n' if current else '') + para
            
            pos += para_len + 2
        
        if current.strip():
            all_chunks.append({
                'content': current.strip(),
                'page': page,
                'heading_path': heading_path,
                'tokens': len(current) // CHARS_PER_TOKEN,
                'start_char': current_start,
                'end_char': current_start + len(current),
                'metadata': section.get('metadata', {})
            })
    
    return all_chunks
