import os
import re
import json
import logging
import unicodedata
from pathlib import Path
from typing import List, Dict

from django.conf import settings

logger = logging.getLogger(__name__)

def read_txt(path):
    for enc in ('utf-8', 'latin-1', 'cp1252'):
        try:
            with open(path, 'r', encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo leer {path}")

def read_markdown(path):
    content = read_txt(path)
    content = re.sub(r'```[\w]*\n?(.*?)```', r'\1', content, flags=re.DOTALL)
    content = re.sub(r'^#{1,6}\s+', '', content, flags=re.MULTILINE)
    content = re.sub(r'[*_]{1,3}(.*?)[*_]{1,3}', r'\1', content)
    content = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', content)
    return content

def read_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return _json_to_text(data)

def _json_to_text(obj, indent=0):
    lines = []
    prefix = "  " * indent
    if isinstance(obj, dict):
        for key, val in obj.items():
            if isinstance(val, (dict, list)):
                lines.append(f"{prefix}{key}:")
                lines.append(_json_to_text(val, indent + 1))
            else:
                lines.append(f"{prefix}{key}: {val}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                lines.append(_json_to_text(item, indent + 1))
            else:
                lines.append(f"{prefix}- {item}")
    else:
        lines.append(f"{prefix}{obj}")
    return "\n".join(lines)

def read_pdf(path):
    try:
        import fitz
        doc = fitz.open(path)
        pages = [page.get_text() for page in doc]
        doc.close()
        return "\n".join(pages)
    except Exception as e:
        logger.error("Error leyendo PDF %s: %s", path, e)
        return ""

def clean_text(text):
    if not text:
        return ""
    text = unicodedata.normalize('NFC', text)
    text = ''.join(ch for ch in text if unicodedata.category(ch)[0] != 'C' or ch in '\n\t')
    text = text.replace('\t', ' ')
    text = re.sub(r' {2,}', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    lines = [line.strip() for line in text.split('\n')]
    return '\n'.join(lines).strip()

def chunk_text(text, chunk_size=None, overlap=None):
    chunk_size = chunk_size or settings.CHUNK_SIZE
    overlap = overlap or settings.CHUNK_OVERLAP
    if not text.strip():
        return []
    paragraphs = [p.strip() for p in re.split(r'\n\n+', text) if p.strip()]
    chunks = []
    current_chunk = []
    current_size = 0
    for para in paragraphs:
        para_words = para.split()
        para_size = len(para_words)
        if para_size > chunk_size:
            if current_chunk:
                chunks.append(' '.join(current_chunk))
                current_chunk = current_chunk[-overlap:] if overlap else []
                current_size = len(current_chunk)
            words = para_words
            while words:
                chunks.append(' '.join(words[:chunk_size]))
                words = words[chunk_size - overlap:]
            current_chunk = []
            current_size = 0
            continue
        if current_size + para_size > chunk_size and current_chunk:
            chunks.append(' '.join(current_chunk))
            current_chunk = current_chunk[-overlap:] + para_words
            current_size = len(current_chunk)
        else:
            current_chunk.extend(para_words)
            current_size += para_size
    if current_chunk:
        chunks.append(' '.join(current_chunk))
    return [c for c in chunks if len(c.strip()) > 20]

READERS = {'.txt': read_txt, '.md': read_markdown, '.json': read_json, '.pdf': read_pdf}

def ingest_documents(docs_path=None):
    docs_path = docs_path or settings.DOCS_PATH
    docs_dir = Path(docs_path)
    if not docs_dir.exists():
        raise FileNotFoundError(f"Directorio no encontrado: {docs_path}")
    all_chunks = []
    for file_path in sorted(docs_dir.rglob('*')):
        if not file_path.is_file():
            continue
        reader = READERS.get(file_path.suffix.lower())
        if not reader:
            continue
        try:
            raw = reader(str(file_path))
            if not raw.strip():
                continue
            clean = clean_text(raw)
            chunks = chunk_text(clean)
            for i, chunk in enumerate(chunks):
                all_chunks.append({
                    'text': chunk,
                    'source': file_path.name,
                    'chunk_index': i,
                    'total_chunks': len(chunks),
                })
            logger.info("%s → %d chunks", file_path.name, len(chunks))
        except Exception as e:
            logger.error("Error procesando %s: %s", file_path.name, e)
    return all_chunks