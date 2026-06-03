# 🤖 Asistente Automatizado de Soporte Técnico

Sistema de soporte técnico automatizado que responde preguntas usando documentación interna.  
Construido con **Django · Ollama (llama3) · n8n · búsqueda semántica**.

---

## 📐 Arquitectura

```
Usuario / Sistema externo
        │
        ▼
  n8n Webhook (POST /webhook-test/ask-assistant)
        │
        ▼
  HTTP Request → Django API (127.0.0.1:8000)
        │
        ├─ POST /api/ask/            ← hacer una pregunta
        ├─ POST /api/rebuild-index/  ← reconstruir índice
        └─ GET  /api/health/         ← healthcheck
        │
        ▼
  Búsqueda semántica (TF-IDF + similitud coseno)
        │
        ▼
  LLM local con Ollama (llama3)
        │
        ▼
  Respuesta JSON → n8n → Cliente
```

---

## 🗂️ Estructura del Proyecto

```
support-assistant/
├── docs/                          # ← TUS DOCUMENTOS AQUÍ
│   ├── errores.txt                # Errores frecuentes (502, 500, 503)
│   └── troubleshooting.txt        # Guía de resolución de problemas
│
├── assistant/                     # App Django principal
│   ├── ingestion.py               # Leer, limpiar y dividir documentos en chunks
│   ├── embeddings.py              # Índice vectorial + búsqueda semántica
│   ├── llm.py                     # Integración con Ollama (llama3)
│   ├── views.py                   # Endpoints REST
│   ├── urls.py                    # Rutas de la API
│   ├── utils.py                   # Manejo de errores y validaciones
│   └── management/
│       └── commands/
│           └── rebuild_index.py   # python manage.py rebuild_index
│
├── config/                        # Configuración Django
│   ├── settings.py
│   └── urls.py
│
├── n8n/
│   └── support_assistant_workflow.json  # Workflow exportado de n8n
│
├── data/                          # Generado automáticamente (en .gitignore)
│   └── index.pkl                  # Índice vectorial persistido
│
├── .env.example                   # Template de variables de entorno
├── .gitignore
├── requirements.txt
└── README.md
```

---

## ⚙️ Requisitos Previos

Antes de empezar, asegurate de tener instalado:

- **Python 3.10+** — [python.org](https://python.org)
- **Node.js LTS** — [nodejs.org](https://nodejs.org)
- **Git** — [git-scm.com](https://git-scm.com)
- **Ollama** — [ollama.com/download](https://ollama.com/download)
- **n8n** — se instala con npm (ver paso 6)

---

## 🚀 Instalación paso a paso

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/tu-repo.git
cd tu-repo
```

### 2. Crear entorno virtual e instalar dependencias

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / Mac
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configurar variables de entorno

```bash
# Windows
copy .env.example .env

# Linux / Mac
cp .env.example .env
```

Generar una SECRET_KEY:
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Abrir el `.env` y completar:
```env
SECRET_KEY=pegar-la-clave-generada-aqui
```

### 4. Aplicar migraciones

```bash
python manage.py migrate
```

### 5. Descargar el modelo de Ollama

Asegurarse de que Ollama está instalado y ejecutar:

```bash
ollama pull llama3
```

Esto descarga el modelo (~4.7GB). Solo se hace una vez.

### 6. Agregar documentación

Copiar los archivos de documentación a la carpeta `docs/`.  
Formatos soportados: `.txt`, `.md`, `.json`, `.pdf`

### 7. Construir el índice vectorial

```bash
python manage.py rebuild_index
```

Salida esperada:
```
→ Leyendo documentos...
  ✓ N chunks generados
→ Generando embeddings...
✓ Índice construido exitosamente
```

### 8. Iniciar el servidor Django

```bash
python manage.py runserver
```

El servidor queda en `http://127.0.0.1:8000`. Dejar esta terminal abierta.

### 9. Instalar e iniciar n8n

Abrir una segunda terminal:

```bash
npm install -g n8n
n8n start
```

n8n queda en `http://localhost:5678`. Dejar esta terminal abierta.

### 10. Importar el workflow en n8n

1. Abrir `http://localhost:5678` en el navegador
2. Ir a **Workflows** → **Import from File**
3. Seleccionar `n8n/support_assistant_workflow.json`
4. Activar el workflow con el toggle **Inactive → Active**

---

## 🧪 Probar el sistema

### Healthcheck

```bash
curl http://127.0.0.1:8000/api/health/
```

Respuesta esperada:
```json
{
  "status": "ok",
  "index": {"loaded": true, "total_chunks": 2},
  "ollama_running": true,
  "model": "llama3"
}
```

### Pregunta directa a Django

```bash
curl -X POST http://127.0.0.1:8000/api/ask/ \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"El sistema devuelve error 502, que significa?\"}"
```

### Pregunta a través de n8n (flujo completo)

```bash
curl -X POST http://localhost:5678/webhook-test/ask-assistant \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"El sistema devuelve error 502, que significa?\"}"
```

```bash
curl -X POST http://localhost:5678/webhook-test/ask-assistant \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"No puedo acceder al dashboard\"}"
```

### Respuesta esperada

```json
{
  "question": "El sistema devuelve error 502, que significa?",
  "answer": "Según la documentación disponible, el error 502 Bad Gateway...",
  "sources": ["errores.txt"],
  "chunks_used": 2,
  "found_in_docs": true,
  "model": "llama3",
  "elapsed_seconds": 45.2
}
```

---

## 📋 Endpoints de la API

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/ask/` | Hacer una pregunta al asistente |
| POST | `/api/rebuild-index/` | Reconstruir el índice vectorial |
| GET | `/api/health/` | Estado del sistema |

---

## 📄 Formatos de Documentación Soportados

| Formato | Procesamiento |
|---------|--------------|
| `.txt` | Lectura directa con detección de encoding |
| `.md` | Strip de sintaxis Markdown |
| `.json` | Conversión recursiva a texto |
| `.pdf` | Extracción de texto con PyMuPDF |

---

## 🔄 Actualizar la Documentación

Cuando agregues o modifiques archivos en `docs/`:

```bash
python manage.py rebuild_index
```

---

## ⚠️ Manejo de Errores

| Situación | Comportamiento |
|-----------|----------------|
| Pregunta vacía | 400 con mensaje descriptivo |
| Índice no construido | 503 con instrucción de solución |
| Sin resultados relevantes | Respuesta indicando que no hay info |
| Ollama no disponible | 503 con estado degraded en health |
| Timeout | 504 con sugerencia |

---

## 📝 Variables de Entorno

| Variable | Descripción | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Clave secreta de Django | *(requerida)* |
| `DEBUG` | Modo debug | `True` |
| `OLLAMA_URL` | URL de Ollama | `http://localhost:11434` |
| `OLLAMA_MODEL` | Modelo a usar | `llama3` |
| `DOCS_PATH` | Carpeta de documentos | `./docs` |
| `CHUNK_SIZE` | Tamaño de chunks en palabras | `500` |
| `TOP_K_RESULTS` | Chunks a recuperar | `5` |
| `SIMILARITY_THRESHOLD` | Score mínimo de relevancia | `0.0` |
| `API_TIMEOUT` | Timeout en segundos | `300` |

---

## 🖥️ Resumen de terminales necesarias

| Terminal | Comando | Puerto |
|----------|---------|--------|
| Terminal 1 | `python manage.py runserver` | :8000 |
| Terminal 2 | `n8n start` | :5678 |
| Terminal 3 | pruebas con `curl` | — |

---

## 🐛 Troubleshooting

**`El índice no está listo`**
→ Ejecutar `python manage.py rebuild_index`

**`ECONNREFUSED` en n8n**
→ Verificar que Django está corriendo y usar `http://127.0.0.1:8000` en vez de `localhost`

**Respuestas muy lentas (1-3 min)**
→ Normal con llama3 en CPU. Aumentar `API_TIMEOUT=300` en `.env`

**`No se encontraron documentos`**
→ Verificar que hay archivos `.txt`, `.md`, `.json` o `.pdf` en `docs/`

**n8n no recibe respuesta**
→ Verificar que el workflow está activo (toggle Active en n8n)
