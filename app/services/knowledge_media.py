"""Audio transcription + image OCR using OpenAI Whisper and Vision."""
import os, tempfile, base64
from typing import List, Dict

OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')


def transcribe_audio(contents: bytes, filename: str = '', mime: str = '') -> List[Dict]:
    """Transcribe audio OR video (extracts audio track). Uses OpenAI Whisper."""
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY required for audio transcription")

    if len(contents) > 25 * 1024 * 1024:
        raise RuntimeError("File too large for Whisper (max 25 MB). Consider compressing or splitting.")

    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError("openai package not installed")

    client = OpenAI(api_key=OPENAI_API_KEY)

    ext = 'mp3'
    if '.' in filename:
        ext = filename.rsplit('.', 1)[-1].lower()
    elif mime:
        mime_ext = {'audio/mpeg': 'mp3', 'audio/wav': 'wav', 'audio/mp4': 'm4a',
                    'audio/webm': 'webm', 'video/mp4': 'mp4', 'video/quicktime': 'mov'}
        ext = mime_ext.get(mime, 'mp3')

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=f'.{ext}', delete=False) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        with open(tmp_path, 'rb') as f:
            response = client.audio.transcriptions.create(
                model='whisper-1',
                file=f,
                response_format='verbose_json',
            )

        text = (response.text or '').strip()
        if not text:
            raise RuntimeError("Transcription produced no text")

        chunks = []
        # Build chunks from segments if available
        segments = getattr(response, 'segments', None)
        if segments:
            # Group segments into ~800-token windows
            current = []
            current_start = 0
            current_tokens = 0
            for seg in segments:
                seg_text = (getattr(seg, 'text', '') or '').strip()
                if not seg_text:
                    continue
                seg_tokens = len(seg_text) // 4

                if current_tokens + seg_tokens > 800 and current:
                    chunks.append({
                        'text': ' '.join(current),
                        'page': None,
                        'heading_path': [f'Transcript {current_start:.1f}s - {getattr(seg, "start", 0):.1f}s'],
                        'metadata': {
                            'source_type': 'audio_segment',
                            'start': current_start,
                            'end': getattr(seg, 'start', 0),
                        }
                    })
                    current = [seg_text]
                    current_tokens = seg_tokens
                    current_start = getattr(seg, 'start', 0)
                else:
                    if not current:
                        current_start = getattr(seg, 'start', 0)
                    current.append(seg_text)
                    current_tokens += seg_tokens

            if current:
                chunks.append({
                    'text': ' '.join(current),
                    'page': None,
                    'heading_path': [f'Transcript {current_start:.1f}s'],
                    'metadata': {'source_type': 'audio_segment', 'start': current_start}
                })

        if not chunks:
            # Fallback: single chunk with full transcript
            chunks.append({
                'text': text,
                'page': None,
                'heading_path': [],
                'metadata': {
                    'source_type': 'audio_transcript',
                    'duration': getattr(response, 'duration', None),
                    'language': getattr(response, 'language', None),
                }
            })

        return chunks
    finally:
        if tmp_path:
            try: os.unlink(tmp_path)
            except: pass


def extract_image_ocr(contents: bytes, filename: str = '', mime: str = '') -> List[Dict]:
    """Extract text + description from image using OpenAI Vision."""
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY required for image OCR")

    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError("openai package not installed")

    # Determine mime for data URL
    ext = 'jpg'
    if '.' in filename:
        ext = filename.rsplit('.', 1)[-1].lower()
    mime_map = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png',
                'webp': 'image/webp', 'tiff': 'image/tiff', 'bmp': 'image/bmp',
                'heic': 'image/heic'}
    img_mime = mime_map.get(ext, 'image/jpeg')
    if mime and mime.startswith('image/'):
        img_mime = mime

    b64 = base64.b64encode(contents).decode('utf-8')

    client = OpenAI(api_key=OPENAI_API_KEY)
    response = client.chat.completions.create(
        model='gpt-4o-mini',
        messages=[{
            'role': 'user',
            'content': [
                {
                    'type': 'text',
                    'text': (
                        'Extract ALL visible text from this image. Preserve structure '
                        '(headings, tables, lists). If this is an agricultural document '
                        '(plant disease, soil test, product label, research paper photo, '
                        'handwritten note), describe what you see after extracting any text. '
                        'Output ONLY the extracted content.'
                    )
                },
                {'type': 'image_url', 'image_url': {'url': f'data:{img_mime};base64,{b64}'}}
            ]
        }],
        max_tokens=3000,
    )

    text = (response.choices[0].message.content or '').strip()
    if not text:
        raise RuntimeError("OCR produced no text")

    return [{
        'text': text,
        'page': None,
        'heading_path': [],
        'metadata': {'source_type': 'image_ocr', 'model': 'gpt-4o-mini'}
    }]


def is_media_format(fmt: str) -> str:
    """Return 'audio'|'video'|'image'|'document' for a format string."""
    if fmt in ('audio',): return 'audio'
    if fmt in ('video',): return 'video'
    if fmt in ('image',): return 'image'
    return 'document'
