from pathlib import Path

from app.database.database import SessionLocal
from app.database.models import KnowledgeChunk
from app.rag.embeddings import generate_embeddings

from app.database.database import init_db


PROJECT_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_BASE_DIR = PROJECT_ROOT / "knowledge_base"

def split_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 150
) -> list[str]:

    text = " ".join(text.split())

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):

        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - overlap

    return chunks


def ingest_documents():

    if not KNOWLEDGE_BASE_DIR.exists():
        raise FileNotFoundError(
            f"Knowledge base directory not found: {KNOWLEDGE_BASE_DIR}"
        )

    files = list(KNOWLEDGE_BASE_DIR.glob("*.txt"))

    if not files:
        print("No .txt files found.")
        return

    with SessionLocal() as db:

        for file_path in files:

            content = file_path.read_text(
                encoding="utf-8"
            ).strip()

            if not content:
                print(f"Skipping empty file: {file_path.name}")
                continue

            chunks = split_text(content)

            # Generate embeddings in manageable batches.
            embedded_chunks = []

            for batch_start in range(0, len(chunks), 50):

                batch = chunks[batch_start:batch_start + 50]

                embeddings = generate_embeddings(batch)

                embedded_chunks.extend(
                    zip(batch, embeddings)
                )

            # Replace previous chunks for this source.
            db.query(KnowledgeChunk).filter(
                KnowledgeChunk.source == file_path.name
            ).delete(synchronize_session=False)

            for index, (chunk, embedding) in enumerate(
                embedded_chunks
            ):

                record = KnowledgeChunk(
                    content=chunk,
                    source=file_path.name,
                    category=file_path.stem,
                    chunk_index=index,
                    embedding=embedding
                )

                db.add(record)

            db.commit()

            print(
                f"Ingested {len(chunks)} chunks from {file_path.name}"
            )


if __name__ == "__main__":
    init_db()
    ingest_documents()