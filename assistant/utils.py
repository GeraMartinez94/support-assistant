import logging
import re
import json
import unicodedata
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)

def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        response.data = {"error": True, "message": str(exc), "detail": response.data}
        return response

    error_type = type(exc).__name__
    message = str(exc)

    if 'Timeout' in error_type or 'timeout' in message.lower():
        code = status.HTTP_504_GATEWAY_TIMEOUT
        msg = "El servicio tardó demasiado. Intente con una pregunta más corta."
    elif 'RuntimeError' in error_type:
        code = status.HTTP_503_SERVICE_UNAVAILABLE
        msg = message
    elif 'ValueError' in error_type and 'GEMINI' in message:
        code = status.HTTP_503_SERVICE_UNAVAILABLE
        msg = "GEMINI_API_KEY no configurada. Verificá el archivo .env"
    else:
        code = status.HTTP_500_INTERNAL_SERVER_ERROR
        msg = "Error interno del servidor."
        logger.error("Error no manejado [%s]: %s", error_type, message, exc_info=True)

    return Response({"error": True, "message": msg, "error_type": error_type}, status=code)

def validate_question(question):
    if question is None:
        return False, "El campo 'question' es requerido."
    if not isinstance(question, str):
        return False, "El campo 'question' debe ser texto."
    if not question.strip():
        return False, "La pregunta no puede estar vacía."
    if len(question.strip()) < 3:
        return False, "La pregunta es demasiado corta."
    if len(question) > 1000:
        return False, "La pregunta es demasiado larga (máximo 1000 caracteres)."
    return True, ""

def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(re.compile(r'---\s*PAGE\s*\d+\s*---', re.IGNORECASE), '', text)
    text = re.sub(r'[\r\n\t]+', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def parse_json_document(file_content: str) -> str:
    try:
        data = json.loads(file_content)
        structured_text = []
        software = data.get('software', 'Sistema')
        modulo = data.get('modulo', '')
        
        for item in data.get('contenido', []):
            item_id = item.get('id', 'S/N')
            categoria = item.get('categoria', '')
            titulo = item.get('titulo', '')
            mensaje = item.get('mensaje_usuario', '')
            causas = ", ".join(item.get('causas_posibles', []))
            soluciones = " ".join([f"{i+1}. {s}" for i, s in enumerate(item.get('solucion', []))])
            palabras = ", ".join(item.get('palabras_clave', []))
            
            narrativa = (
                f"Software: {software} | Módulo: {modulo} | Código de Error: {item_id} | "
                f"Categoría: {categoria} | Título: {titulo}. "
                f"Mensaje mostrado al usuario: '{mensaje}'. "
                f"Causas posibles: {causas}. "
                f"Solución recomendada: {soluciones}. "
                f"Palabras clave: {palabras}."
            )
            structured_text.append(narrativa)
            
        return "\n\n".join(structured_text)
    except Exception:
        return file_content