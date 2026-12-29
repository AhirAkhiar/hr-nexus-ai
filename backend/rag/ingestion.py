from pathlib import Path

import pymupdf
from chromadb.api.models.Collection import Collection
from docx import Document as DocxDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import Session

from backend.database.models import HRDocument
from backend.rag.embeddings import get_policy_collection

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def extract_text_from_file(file_path: Path) -> str:
    """Extract plain text from PDF, DOCX, TXT, or MD files."""
    if not file_path.exists():
        raise FileNotFoundError(f"Document file not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported document type '{suffix}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}"
        )

    if suffix == ".pdf":
        pages: list[str] = []
        with pymupdf.open(file_path) as pdf:
            for page in pdf:
                text = page.get_text("text")
                if text:
                    pages.append(text.strip())
        return "\n\n".join(pages).strip()

    if suffix == ".docx":
        doc = DocxDocument(str(file_path))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs).strip()

    return file_path.read_text(encoding="utf-8", errors="replace").strip()


def chunk_text(
    text: str, chunk_size: int = 800, chunk_overlap: int = 120
) -> list[str]:
    """Split extracted document text into overlapping semantic chunks."""
    if not text.strip():
        return []
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return [chunk.strip() for chunk in splitter.split_text(text) if chunk.strip()]


def ingest_document(
    db: Session,
    document: HRDocument,
    collection: Collection | None = None,
) -> int:
    """Extract, chunk, embed, and store an HRDocument in ChromaDB."""
    target_collection = collection or get_policy_collection()
    text = extract_text_from_file(Path(document.file_path))
    chunks = chunk_text(text)

    if not chunks:
        document.chunk_count = 0
        db.commit()
        return 0

    # Remove old chunks for this document if re-ingesting
    existing = target_collection.get(where={"document_id": document.id})
    if existing and existing.get("ids"):
        target_collection.delete(ids=existing["ids"])

    ids = [f"doc_{document.id}_chunk_{idx}" for idx in range(len(chunks))]
    metadatas = [
        {
            "document_id": document.id,
            "title": document.title,
            "category": document.category,
            "access_level": document.access_level,
            "chunk_index": idx,
        }
        for idx in range(len(chunks))
    ]
    target_collection.upsert(ids=ids, documents=chunks, metadatas=metadatas)

    document.chunk_count = len(chunks)
    db.commit()
    db.refresh(document)
    return len(chunks)


def delete_document_chunks(
    document_id: int, collection: Collection | None = None
) -> None:
    """Delete all vector chunks belonging to a given HRDocument."""
    target_collection = collection or get_policy_collection()
    existing = target_collection.get(where={"document_id": document_id})
    if existing and existing.get("ids"):
        target_collection.delete(ids=existing["ids"])
