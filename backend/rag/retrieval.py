from typing import Any

from chromadb.api.models.Collection import Collection

from backend.database.models import DocumentAccessLevel, UserRole
from backend.rag.embeddings import get_policy_collection


def allowed_access_levels_for_role(role: str) -> list[str]:
    """Return document visibility levels permitted for the given RBAC role."""
    if role == UserRole.HR_ADMIN.value:
        return [
            DocumentAccessLevel.ALL_EMPLOYEES.value,
            DocumentAccessLevel.MANAGERS_AND_HR.value,
            DocumentAccessLevel.HR_ONLY.value,
        ]
    if role == UserRole.MANAGER.value:
        return [
            DocumentAccessLevel.ALL_EMPLOYEES.value,
            DocumentAccessLevel.MANAGERS_AND_HR.value,
        ]
    return [DocumentAccessLevel.ALL_EMPLOYEES.value]


def retrieve_authorized_chunks(
    query: str,
    user_role: str,
    top_k: int = 4,
    collection: Collection | None = None,
) -> list[dict[str, Any]]:
    """Query ChromaDB and return only chunks the user's role is permitted to view."""
    if not query.strip():
        return []

    target_collection = collection or get_policy_collection()
    total_count = target_collection.count()
    if total_count == 0:
        return []

    allowed_levels = allowed_access_levels_for_role(user_role)
    results = target_collection.query(
        query_texts=[query],
        n_results=min(top_k, total_count),
        where={"access_level": {"$in": allowed_levels}},
        include=["documents", "metadatas", "distances"],
    )

    docs_list = (results.get("documents") or [[]])[0]
    metas_list = (results.get("metadatas") or [[]])[0]
    dists_list = (results.get("distances") or [[]])[0]

    chunks: list[dict[str, Any]] = []
    for text, meta, distance in zip(docs_list, metas_list, dists_list):
        if not meta or meta.get("access_level") not in allowed_levels:
            continue
        chunks.append(
            {
                "document_id": meta.get("document_id"),
                "title": meta.get("title", "HR Policy"),
                "category": meta.get("category", "policy"),
                "access_level": meta.get("access_level"),
                "chunk_index": meta.get("chunk_index", 0),
                "content": text,
                "score": round(max(0.0, 1.0 - float(distance)), 4),
            }
        )
    return chunks
