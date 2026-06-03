import pickle
import logging
import math
import hashlib
from pathlib import Path
from typing import List, Dict, Optional

import numpy as np
from django.conf import settings

logger = logging.getLogger(__name__)


def _tfidf_embedding(text: str, dim: int = 512) -> List[float]:
    words = text.lower().split()
    vector = [0.0] * dim
    word_counts = {}
    for word in words:
        word_counts[word] = word_counts.get(word, 0) + 1
    for word, count in word_counts.items():
        h = int(hashlib.md5(word.encode()).hexdigest(), 16)
        idx = h % dim
        tf = count / len(words) if words else 0
        idf = math.log(1 + 1 / (1 + count))
        vector[idx] += tf * idf
    norm = sum(x ** 2 for x in vector) ** 0.5
    if norm > 0:
        vector = [x / norm for x in vector]
    return vector


def generate_embedding(text: str) -> List[float]:
    return _tfidf_embedding(text.strip()[:8000])


def generate_embeddings_batch(texts: List[str]) -> List[List[float]]:
    logger.info("Generando embeddings para %d chunks...", len(texts))
    return [_tfidf_embedding(t[:8000]) for t in texts]


class VectorIndex:
    def __init__(self):
        self.chunks: List[Dict] = []
        self.embeddings: Optional[np.ndarray] = None

    def build(self, chunks):
        logger.info("Construyendo índice para %d chunks...", len(chunks))
        self.chunks = chunks
        self.embeddings = np.array(
            generate_embeddings_batch([c['text'] for c in chunks]),
            dtype=np.float32
        )
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        self.embeddings = self.embeddings / np.where(norms == 0, 1, norms)
        logger.info("Índice construido.")

    def search(self, query, top_k=None, threshold=None):
        if not self.is_loaded():
            raise RuntimeError("Índice vacío. Ejecutar: python manage.py rebuild_index")
        top_k = top_k or settings.TOP_K_RESULTS
        threshold = threshold if threshold is not None else settings.SIMILARITY_THRESHOLD
        qvec = np.array(generate_embedding(query), dtype=np.float32)
        norm = np.linalg.norm(qvec)
        if norm > 0:
            qvec = qvec / norm
        scores = self.embeddings @ qvec
        results = []
        for idx in np.argsort(scores)[::-1][:top_k]:
            score = float(scores[idx])
            if score >= threshold:
                r = dict(self.chunks[idx])
                r['similarity_score'] = round(score, 4)
                results.append(r)
        return results

    def save(self, path=None):
        path = Path(path or settings.INDEX_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as f:
            pickle.dump({'chunks': self.chunks, 'embeddings': self.embeddings}, f)
        logger.info("Índice guardado en %s", path)

    def load(self, path=None):
        path = Path(path or settings.INDEX_PATH)
        if not path.exists():
            return False
        try:
            with open(path, 'rb') as f:
                data = pickle.load(f)
            self.chunks = data['chunks']
            self.embeddings = data['embeddings']
            logger.info("Índice cargado: %d chunks", len(self.chunks))
            return True
        except Exception as e:
            logger.error("Error cargando índice: %s", e)
            return False

    def is_loaded(self):
        return self.embeddings is not None and len(self.chunks) > 0

    def stats(self):
        if not self.is_loaded():
            return {"loaded": False}
        sources = {}
        for c in self.chunks:
            sources[c['source']] = sources.get(c['source'], 0) + 1
        return {
            "loaded": True,
            "total_chunks": len(self.chunks),
            "embedding_dim": int(self.embeddings.shape[1]),
            "sources": sources,
        }


_index: Optional[VectorIndex] = None


def get_index():
    global _index
    if _index is None:
        _index = VectorIndex()
        _index.load()
    return _index


def reset_index():
    global _index
    _index = None