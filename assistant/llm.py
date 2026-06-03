import logging
import json
import urllib.request
from typing import List, Dict
from django.conf import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Eres un asistente de soporte técnico especializado.
Tu función es responder preguntas utilizando ÚNICAMENTE la documentación técnica interna que se te proporciona como contexto.

REGLAS ESTRICTAS:
1. Responde SOLO con información que esté explícitamente en el contexto proporcionado.
2. Si la información no está en el contexto responde: "No encontré información sobre este tema en la documentación disponible. Te recomiendo contactar al equipo técnico."
3. No inventes pasos, comandos, URLs ni procedimientos.
4. Sé conciso y claro. Usa listas numeradas para pasos secuenciales.
5. Menciona el documento fuente cuando sea relevante.
6. Responde siempre en el mismo idioma que la pregunta."""

LLAMA3_PROMPT_TEMPLATE = """<|begin_of_text|><|start_header_id|>system<|end_header_id|>
{system_prompt}<|eot_id|><|start_header_id|>user<|end_header_id|>
DOCUMENTACIÓN DE REFERENCIA:
{context}

---
PREGUNTA DEL USUARIO:
{question}

Responde basándote exclusivamente en la documentación proporcionada arriba.<|eot_id|><|start_header_id|>assistant<|end_header_id|>"""


def build_context(chunks, max_chars=3000):
    if not chunks:
        return ""
    parts = []
    total = 0
    for chunk in chunks:
        part = f"[Fuente: {chunk.get('source')} | Relevancia: {chunk.get('similarity_score', 0):.2f}]\n{chunk.get('text', '')}"
        if total + len(part) > max_chars:
            remaining = max_chars - total
            if remaining > 100:
                parts.append(part[:remaining] + "...")
            break
        parts.append(part)
        total += len(part)
    return "\n\n---\n\n".join(parts)


def generate_answer(question, chunks):
    if not question.strip():
        return {"answer": "La pregunta no puede estar vacía.", "sources": [], "chunks_used": 0, "found_in_docs": False, "model": settings.OLLAMA_MODEL}

    if not chunks:
        return {
            "answer": "No encontré información sobre este tema en la documentación disponible. Te recomiendo contactar al equipo técnico.",
            "sources": [], "chunks_used": 0, "found_in_docs": False, "model": settings.OLLAMA_MODEL
        }

    context = build_context(chunks)
    
    full_prompt = LLAMA3_PROMPT_TEMPLATE.format(
        system_prompt=SYSTEM_PROMPT,
        context=context,
        question=question
    )

    payload_dict = {
        "model": settings.OLLAMA_MODEL,
        "prompt": full_prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": getattr(settings, 'MAX_TOKENS_RESPONSE', 512),
            "num_thread": 4
        }
    }

    payload = json.dumps(payload_dict).encode('utf-8')

    base_url = settings.OLLAMA_URL.rstrip('/')
    req = urllib.request.Request(
        f"{base_url}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        timeout_val = getattr(settings, 'API_TIMEOUT', 120)
        with urllib.request.urlopen(req, timeout=timeout_val) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            answer = result.get('response', '').strip()
    except Exception as e:
        logger.error("Error llamando a Ollama: %s", e)
        raise

    return {
        "answer": answer,
        "sources": list({c['source'] for c in chunks if c.get('source')}),
        "chunks_used": len(chunks),
        "found_in_docs": True,
        "model": settings.OLLAMA_MODEL,
    }