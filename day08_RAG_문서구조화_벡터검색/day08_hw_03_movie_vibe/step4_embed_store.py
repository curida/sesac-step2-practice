import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_upstage import UpstageEmbeddings

sys.stdout.reconfigure(encoding="utf-8")


def load_movies_to_chroma():
    load_dotenv()
    upstage_api_key = os.getenv("UPSTAGE_API_KEY")
    if not upstage_api_key:
        raise RuntimeError("UPSTAGE_API_KEY가 설정되지 않았습니다.")

    output_dir = Path(__file__).parent / "outputs"
    document_data = json.loads(
        (output_dir / "tmdb_movie_documents.json").read_text(encoding="utf-8")
    )
    documents = [
        Document(page_content=item["page_content"], metadata=item["metadata"])
        for item in document_data
    ]

    embeddings = UpstageEmbeddings(model="solar-embedding-2", api_key=upstage_api_key)
    vector_store = Chroma(
        collection_name="tmdb_movies_2026",
        embedding_function=embeddings,
        persist_directory=str(Path(__file__).parent / "chroma_db"),
        collection_configuration={"hnsw": {"space": "cosine"}},
    )

    stored = vector_store.get(include=["metadatas"])
    existing_tmdb_ids = {
        metadata["tmdb_id"] for metadata in stored["metadatas"] if metadata
    }
    new_documents = [
        document
        for document in documents
        if document.metadata["tmdb_id"] not in existing_tmdb_ids
    ]
    new_ids = [str(document.metadata["tmdb_id"]) for document in new_documents]

    if new_documents:
        vector_store.add_documents(documents=new_documents, ids=new_ids)

    total_count = len(vector_store.get(include=["metadatas"])["ids"])
    print(f"만든 Document 수: {len(documents)}")
    print(f"이번 실행에서 새로 임베딩·적재한 영화 수: {len(new_documents)}")
    print(f"벡터 DB 영화 수: {total_count}")


if __name__ == "__main__":
    load_movies_to_chroma()
