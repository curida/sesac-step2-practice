"""Embed stage-2 chunks and upsert them into persistent Chroma storage."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document

from embed_chunks import load_embeddings

ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "outputs" / "youth_welfare_2026_chunks.jsonl"
PERSIST_DIRECTORY = ROOT / "chroma_db"
COLLECTION_NAME = "youth_welfare_2026"


def load_chunks(path: Path = INPUT_PATH) -> list[Document]:
    """Read stage-2 JSONL records as LangChain Documents."""
    documents: list[Document] = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            if "page_content" not in record or "metadata" not in record:
                raise ValueError(f"필수 필드가 없습니다: {path.name}:{line_number}")
            documents.append(
                Document(
                    page_content=record["page_content"],
                    metadata=dict(record["metadata"]),
                )
            )
    return documents


def make_chunk_id(document: Document) -> str:
    """Build a stable ID from chunk text and its source metadata."""
    payload = json.dumps(
        {"page_content": document.page_content, "metadata": document.metadata},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_vector_store() -> Chroma:
    """Open the persistent youth-welfare collection using cosine distance."""
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=load_embeddings(),
        persist_directory=str(PERSIST_DIRECTORY),
        collection_configuration={"hnsw": {"space": "cosine"}},
    )


def store_chunks() -> tuple[int, int]:
    """Upsert all stage-2 chunks by stable ID and return input and stored counts."""
    documents = load_chunks()
    ids = [make_chunk_id(document) for document in documents]
    if len(ids) != len(set(ids)):
        raise ValueError("청크 metadata와 내용으로 만든 ID가 중복됩니다.")

    vector_store = load_vector_store()
    vector_store.add_documents(documents=documents, ids=ids)
    stored_count = vector_store._collection.count()
    if stored_count != len(documents):
        raise RuntimeError(
            f"입력 청크 수({len(documents)})와 Chroma 레코드 수({stored_count})가 다릅니다."
        )

    return len(documents), stored_count


def main() -> None:
    input_count, stored_count = store_chunks()
    print(f"입력 청크: {input_count}")
    print(f"고유 ID: {input_count}")
    print(f"Chroma 레코드: {stored_count}")
    print(f"저장 경로: {PERSIST_DIRECTORY}")
    print(f"컬렉션: {COLLECTION_NAME}")
    print("거리 기준: cosine")


if __name__ == "__main__":
    main()
