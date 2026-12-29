from pathlib import Path

import pymupdf
from chromadb import EphemeralClient
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from backend.rag.ingestion import chunk_text, extract_text_from_file
from tests.conftest import login_headers


class DeterministicTestEmbedding(EmbeddingFunction[Documents]):
    """Lightweight deterministic embedding function for fast, offline RAG tests."""

    VOCAB = [
        "annual",
        "leave",
        "casual",
        "sick",
        "probation",
        "onboarding",
        "salary",
        "compensation",
        "merit",
        "payroll",
        "benefits",
        "policy",
    ]

    def __init__(self) -> None:
        pass

    @staticmethod
    def name() -> str:
        return "deterministic_test_embedding"

    def __call__(self, input: Documents) -> Embeddings:
        vectors: Embeddings = []
        for text in input:
            lowered = text.lower()
            vec = [float(lowered.count(term)) for term in self.VOCAB]
            if sum(vec) == 0.0:
                vec[0] = 0.01
            vectors.append(vec)
        return vectors


def _make_test_collection(name: str = "test_hr_policies"):
    client = EphemeralClient()
    return client.get_or_create_collection(
        name=name,
        embedding_function=DeterministicTestEmbedding(),
        metadata={"hnsw:space": "cosine"},
    )


def test_extract_text_from_txt_docx_and_pdf(tmp_path: Path) -> None:
    txt_file = tmp_path / "policy.txt"
    txt_file.write_text("Annual leave is 20 days per year.", encoding="utf-8")
    assert "20 days" in extract_text_from_file(txt_file)

    docx_file = tmp_path / "policy.docx"
    docx = DocxDocument()
    docx.add_paragraph("Probation lasts 90 days.")
    docx.save(str(docx_file))
    assert "90 days" in extract_text_from_file(docx_file)

    pdf_file = tmp_path / "policy.pdf"
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Casual leave allowance is 6 days.")
    pdf.save(str(pdf_file))
    pdf.close()
    assert "6 days" in extract_text_from_file(pdf_file)


def test_chunk_text_splits_long_content() -> None:
    long_text = "\n\n".join([f"Paragraph {i}: leave policy details." for i in range(40)])
    chunks = chunk_text(long_text, chunk_size=200, chunk_overlap=30)
    assert len(chunks) > 1


def test_document_upload_rbac_and_retrieval_filtering(
    client: TestClient, tmp_path: Path, monkeypatch
) -> None:
    collection = _make_test_collection("rbac_docs_test")
    monkeypatch.setattr(
        "backend.rag.ingestion.get_policy_collection", lambda: collection
    )
    monkeypatch.setattr(
        "backend.rag.retrieval.get_policy_collection", lambda: collection
    )
    monkeypatch.setattr(
        "backend.core.config.get_settings",
        lambda: type(
            "SettingsProxy",
            (),
            {"HR_POLICIES_DIR": str(tmp_path / "policies")},
        )(),
    )

    from backend.services import document_service

    monkeypatch.setattr(
        document_service,
        "get_settings",
        lambda: type(
            "SettingsProxy",
            (),
            {"HR_POLICIES_DIR": str(tmp_path / "policies")},
        )(),
    )

    emp_headers = login_headers(client, "report", "ReportPass123!")
    mgr_headers = login_headers(client, "manager", "ManagerPass123!")
    admin_headers = login_headers(client, "admin", "AdminPass123!")

    # Employee cannot upload policy documents
    resp_emp_upload = client.post(
        "/api/documents/upload",
        headers=emp_headers,
        data={"title": "Emp Upload", "category": "policy", "access_level": "all_employees"},
        files={"file": ("test.txt", b"Test content", "text/plain")},
    )
    assert resp_emp_upload.status_code == 403

    # Manager cannot upload hr_only documents
    resp_mgr_hr_only = client.post(
        "/api/documents/upload",
        headers=mgr_headers,
        data={"title": "Restricted", "category": "compensation", "access_level": "hr_only"},
        files={"file": ("secret.txt", b"Secret merit salary cap", "text/plain")},
    )
    assert resp_mgr_hr_only.status_code == 403

    # HR Admin uploads one public policy and one HR-only guideline
    r1 = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={
            "title": "Leave Policy",
            "category": "leave",
            "access_level": "all_employees",
        },
        files={
            "file": (
                "leave.txt",
                b"Full-time employees receive 20 days of annual leave.",
                "text/plain",
            )
        },
    )
    assert r1.status_code == 201
    assert r1.json()["chunk_count"] >= 1

    r2 = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={
            "title": "HR Compensation Guidelines",
            "category": "compensation",
            "access_level": "hr_only",
        },
        files={
            "file": (
                "comp.txt",
                b"Confidential salary merit budget cap is 6 percent.",
                "text/plain",
            )
        },
    )
    assert r2.status_code == 201

    # Employee only sees all_employees document
    emp_docs = client.get("/api/documents", headers=emp_headers).json()
    assert [d["title"] for d in emp_docs] == ["Leave Policy"]

    # HR Admin sees both
    admin_docs = client.get("/api/documents", headers=admin_headers).json()
    assert len(admin_docs) == 2

    # Retrieval via retrieval helper enforces document access level
    from backend.rag.retrieval import retrieve_authorized_chunks

    emp_chunks = retrieve_authorized_chunks(
        "What is the salary merit cap?",
        user_role="employee",
        collection=collection,
    )
    assert all(c["access_level"] == "all_employees" for c in emp_chunks)
    assert all("6 percent" not in c["content"] for c in emp_chunks)

    admin_chunks = retrieve_authorized_chunks(
        "What is the salary merit cap?",
        user_role="hr_admin",
        collection=collection,
    )
    assert any("6 percent" in c["content"] for c in admin_chunks)
