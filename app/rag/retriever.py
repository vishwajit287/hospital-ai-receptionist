from app.database.database import SessionLocal
from app.database.models import KnowledgeChunk
from app.rag.embeddings import generate_embedding

SIMILARITY_THRESHOLD = 0.55


def search_hospital_knowledge(
    question: str,
    top_k: int = 5
) -> list[dict]:

    if not question.strip():
        return []

    query_embedding = generate_embedding(question)

    with SessionLocal() as db:
        results = (
            db.query(
                KnowledgeChunk,
                KnowledgeChunk.embedding.cosine_distance(
                    query_embedding
                ).label("distance")
            )
            .order_by(
                KnowledgeChunk.embedding.cosine_distance(
                    query_embedding
                )
            )
            .limit(top_k)
            .all()
        )

        relevant_results = []

        for chunk, distance in results:
            similarity = 1 - distance

            if similarity < SIMILARITY_THRESHOLD:
                continue

            relevant_results.append({
                "content": chunk.content,
                "source": chunk.source,
                "category": chunk.category,
                "similarity": round(similarity, 4)
            })

        return relevant_results