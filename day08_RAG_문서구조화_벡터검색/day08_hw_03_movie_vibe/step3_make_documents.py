import json
import sys
from pathlib import Path

from langchain_core.documents import Document

sys.stdout.reconfigure(encoding="utf-8")


def build_movie_documents():
    output_dir = Path(__file__).parent / "outputs"
    movies = json.loads((output_dir / "tmdb_movies_2026.json").read_text(encoding="utf-8"))
    genres = json.loads((output_dir / "tmdb_movie_genres_ko.json").read_text(encoding="utf-8"))
    genre_names = {genre["id"]: genre["name"] for genre in genres["genres"]}

    documents = []
    for movie in movies:
        documents.append(
            Document(
                page_content=movie["overview"],
                metadata={
                    "tmdb_id": movie["id"],
                    "title": movie["title"],
                    "genre_ids": movie["genre_ids"],
                    "release_date": movie["release_date"],
                    "release_month": int(movie["release_date"][5:7]),
                    "vote_average": float(movie["vote_average"]),
                },
            )
        )

    document_data = [
        {"page_content": document.page_content, "metadata": document.metadata}
        for document in documents
    ]
    output_path = output_dir / "tmdb_movie_documents.json"
    output_path.write_text(
        json.dumps(document_data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    first_document = documents[0]
    first_genres = [genre_names[genre_id] for genre_id in first_document.metadata["genre_ids"]]
    print(f"Document 수: {len(documents)}")
    print(f"첫 Document: {json.dumps(document_data[0], ensure_ascii=False, indent=2)}")
    print(f"첫 영화의 한국어 장르 이름: {', '.join(first_genres)}")
    print("metadata 값 종류:")
    for field, value in first_document.metadata.items():
        value_type = "list[int]" if field == "genre_ids" else type(value).__name__
        print(f"- {field}: {value_type}")


if __name__ == "__main__":
    build_movie_documents()
