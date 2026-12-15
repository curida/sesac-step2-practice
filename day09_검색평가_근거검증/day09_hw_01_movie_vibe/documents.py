import json
from pathlib import Path

from langchain_core.documents import Document


DATA_PATH = Path(__file__).parent / "data" / "movies_2026.jsonl"


def load_movie_documents() -> list[Document]:
    """Load the movie JSONL file and create one Document per movie."""
    documents = []

    with DATA_PATH.open(encoding="utf-8") as movie_file:
        for line in movie_file:
            if not line.strip():
                continue

            movie = json.loads(line)
            page_content = "\n".join(
                [
                    f"제목: {movie['title']}",
                    f"원제: {movie['original_title']}",
                    f"장르: {', '.join(movie['genres'])}",
                    f"감독: {', '.join(movie['directors'])}",
                    f"감독 원어 이름: {', '.join(movie['directors_original'])}",
                    f"출연: {', '.join(movie['cast'])}",
                    f"출연 원어 이름: {', '.join(movie['cast_original'])}",
                    f"줄거리: {movie['overview']}",
                ]
            )
            metadata = {
                "id": movie["id"],
                "title": movie["title"],
                "original_title": movie["original_title"],
                "release_date": movie["release_date"],
                "runtime": movie["runtime"],
                "vote_average": movie["vote_average"],
                "vote_count": movie["vote_count"],
                "original_language": movie["original_language"],
                "genres": movie["genres"],
                "directors": movie["directors"],
                "directors_original": movie["directors_original"],
                "cast": movie["cast"],
                "cast_original": movie["cast_original"],
                "poster_path": movie["poster_path"],
            }
            documents.append(Document(page_content=page_content, metadata=metadata))

    return documents


if __name__ == "__main__":
    documents = load_movie_documents()
    movie_count = sum(1 for line in DATA_PATH.read_text(encoding="utf-8").splitlines() if line.strip())
    print(f"영화 수: {movie_count}")
    print(f"Document 수: {len(documents)}")

    english_name_document = next(
        document
        for document in documents
        if any(
            name.isascii() and any(character.isalpha() for character in name)
            for field in ("directors_original", "cast_original")
            for name in document.metadata[field]
        )
    )
    print("영어 이름이 있는 영화의 Document:")
    print(english_name_document)
