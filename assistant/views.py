import logging
import time
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .utils import validate_question
from .embeddings import get_index, reset_index
from .ingestion import ingest_documents
from .llm import generate_answer

logger = logging.getLogger(__name__)


class AskView(APIView):
    def post(self, request):
        start = time.time()
        question = request.data.get('question')
        is_valid, error_msg = validate_question(question)
        if not is_valid:
            return Response({"error": True, "message": error_msg}, status=status.HTTP_400_BAD_REQUEST)

        index = get_index()
        if not index.is_loaded():
            return Response({"error": True, "message": "Índice no listo. Ejecutá: python manage.py rebuild_index"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        chunks = index.search(question.strip())
        result = generate_answer(question.strip(), chunks)

        return Response({
            "question": question,
            "answer": result['answer'],
            "sources": result['sources'],
            "chunks_used": result['chunks_used'],
            "found_in_docs": result['found_in_docs'],
            "model": result['model'],
            "elapsed_seconds": round(time.time() - start, 2),
        })


class RebuildIndexView(APIView):
    def post(self, request):
        start = time.time()
        chunks = ingest_documents()
        if not chunks:
            return Response({"error": True, "message": "No se encontraron documentos en /docs"}, status=status.HTTP_400_BAD_REQUEST)

        from .embeddings import VectorIndex
        new_index = VectorIndex()
        new_index.build(chunks)
        new_index.save()
        reset_index()

        return Response({
            "success": True,
            "chunks_indexed": len(chunks),
            "elapsed_seconds": round(time.time() - start, 2),
            "stats": new_index.stats(),
        })


class HealthView(APIView):
    def get(self, request):
        import urllib.request
        import json
        from django.conf import settings
        index = get_index()
        stats = index.stats()

        try:
            with urllib.request.urlopen(f"{settings.OLLAMA_URL}/api/tags", timeout=3) as r:
                ollama_ok = True
        except Exception:
            ollama_ok = False

        return Response({
            "status": "ok" if (stats["loaded"] and ollama_ok) else "degraded",
            "index": stats,
            "ollama_running": ollama_ok,
            "model": settings.OLLAMA_MODEL,
        })