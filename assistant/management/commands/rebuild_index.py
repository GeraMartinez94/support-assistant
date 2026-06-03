from django.core.management.base import BaseCommand
from utils import normalize_text, parse_json_document
class Command(BaseCommand):
    help = 'Reconstruye el índice vectorial desde los documentos'

    def handle(self, *args, **options):
        from assistant.ingestion import ingest_documents
        from assistant.embeddings import VectorIndex, reset_index

        self.stdout.write('→ Leyendo documentos...')
        chunks = ingest_documents()
        if not chunks:
            self.stderr.write(self.style.ERROR('No se encontraron documentos en /docs'))
            return

        self.stdout.write(f'  ✓ {len(chunks)} chunks generados')
        self.stdout.write('→ Generando embeddings con Gemini...')

        index = VectorIndex()
        index.build(chunks)
        index.save()
        reset_index()

        stats = index.stats()
        self.stdout.write(self.style.SUCCESS('\n✓ Índice construido exitosamente'))
        self.stdout.write(f"  Total chunks: {stats['total_chunks']}")
        self.stdout.write("  Documentos indexados:")
        for src, count in stats['sources'].items():
            self.stdout.write(f"    - {src}: {count} chunks")