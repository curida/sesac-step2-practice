from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_upstage import UpstageEmbeddings

from documents import load_movie_documents


HERE = Path(__file__).resolve().parent
COLLECTION_NAME = "movies_2026"
CHROMA_PATH = HERE / "chroma_db"


def make_embeddings() -> UpstageEmbeddings:
    """Create Solar Embedding 2 using the project-level .env key."""
    env_path = find_dotenv(usecwd=False)
    if env_path:
        load_dotenv(env_path)
    return UpstageEmbeddings(
        model="solar-embedding-2",
        base_url="https://api.upstage.ai/v1",
    )


def get_vector_store() -> Chroma:
    """Open the persistent Chroma collection for the 2026 movies."""
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=make_embeddings(),
        persist_directory=str(CHROMA_PATH),
        collection_metadata={"hnsw:space": "cosine"},
    )


def index_movie_documents() -> int:
    """Index all movie Documents by their stable TMDB IDs and return the count."""
    documents = load_movie_documents()
    ids = [str(document.metadata["id"]) for document in documents]
    store = get_vector_store()
    store.add_documents(documents=documents, ids=ids)
    return store._collection.count()


def search_movies(query: str, k: int = 3) -> list[tuple[Document, float]]:
    """Return the k closest movie Documents with relevance scores from 0 to 1."""
    store = get_vector_store()
    return store.similarity_search_with_relevance_scores(query, k=k)


if __name__ == "__main__":
    documents = load_movie_documents()
    count_after_first_load = index_movie_documents()
    count_after_second_load = index_movie_documents()
    print(f"Document 수: {len(documents)}")
    print(f"첫 적재 뒤 벡터 DB 영화 수: {count_after_first_load}")
    print(f"두 번째 적재 뒤 벡터 DB 영화 수: {count_after_second_load}")

    overview = documents[0].page_content.split("줄거리: ", maxsplit=1)[1]
    query = f"이 영화의 줄거리와 갈등을 설명해 줘. {overview[:160]}"
    print(f"\n질문: {query}")
    for rank, (document, score) in enumerate(search_movies(query, k=3), start=1):
        print(f"\n{rank}위 | 유사도: {score:.4f} | 영화: {document.metadata['title']}")
        print(document.page_content)
