import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_upstage import UpstageEmbeddings

sys.stdout.reconfigure(encoding="utf-8")

RESULT_COUNT = 3
COLLECTION_NAME = "tmdb_movies_2026"


def make_vector_store():
    load_dotenv()
    upstage_api_key = os.getenv("UPSTAGE_API_KEY")
    if not upstage_api_key:
        raise RuntimeError("UPSTAGE_API_KEY가 설정되지 않았습니다.")

    embeddings = UpstageEmbeddings(
        model="solar-embedding-2",
        api_key=upstage_api_key,
    )
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(Path(__file__).parent / "chroma_db"),
        collection_configuration={"hnsw": {"space": "cosine"}},
    )


def search_movies(query, where=None, k=RESULT_COUNT, vector_store=None):
    if vector_store is None:
        vector_store = make_vector_store()

    matches = vector_store.similarity_search_with_score(query, k=k, filter=where)
    results = []
    for document, cosine_distance in matches:
        results.append(
            {
                "tmdb_id": document.metadata["tmdb_id"],
                "title": document.metadata["title"],
                "release_date": document.metadata["release_date"],
                "genre_ids": document.metadata["genre_ids"],
                "vote_average": document.metadata["vote_average"],
                "similarity": 1 - cosine_distance,
                "overview": document.page_content,
            }
        )
    return results


def add_genre_names(results, genre_names):
    for result in results:
        result["genre_names"] = [genre_names[genre_id] for genre_id in result["genre_ids"]]
    return results


def save_results(output_dir, filename, result_data):
    path = output_dir / filename
    path.write_text(
        json.dumps(result_data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def print_comparison(unfiltered, filtered):
    print("\n봄 개봉·평점 7점 이상 질문: 필터 없음 / metadata 필터 비교")
    print(f"{'방식':<14} {'제목':<30} {'개봉일':<12} {'평점':>6} {'유사도':>8}")
    for label, results in (("필터 없음", unfiltered), ("필터 적용", filtered)):
        if not results:
            print(f"{label:<14} 결과 없음")
        for result in results:
            print(
                f"{label:<14} {result['title']:<30} {result['release_date']:<12} "
                f"{result['vote_average']:>6.3f} {result['similarity']:>8.4f}"
            )


def run_missions():
    project_dir = Path(__file__).parent
    output_dir = project_dir / "outputs"
    genres = json.loads(
        (output_dir / "tmdb_movie_genres_ko.json").read_text(encoding="utf-8")
    )
    genre_names = {genre["id"]: genre["name"] for genre in genres["genres"]}
    vector_store = make_vector_store()

    missions = [
        {
            "name": "A",
            "question": "우주를 배경으로 한 영화",
            "where": None,
            "filename": "mission_a_results.json",
        },
        {
            "name": "B",
            "question": "우주를 배경으로 한 영화 중 평점이 7점 이상인 작품",
            "where": {"vote_average": {"$gte": 7}},
            "filename": "mission_b_results.json",
        },
        {
            "name": "C",
            "question": "긴장감 있는 영화 중 평점이 7점 이상이고, 스릴러 또는 미스터리 장르인 작품",
            "where": {
                "$and": [
                    {"vote_average": {"$gte": 7}},
                    {
                        "$or": [
                            {"genre_ids": {"$contains": 53}},
                            {"genre_ids": {"$contains": 9648}},
                        ]
                    },
                ]
            },
            "filename": "mission_c_results.json",
        },
    ]

    for mission in missions:
        results = add_genre_names(
            search_movies(
                mission["question"],
                where=mission["where"],
                vector_store=vector_store,
            ),
            genre_names,
        )
        save_results(
            output_dir,
            mission["filename"],
            {
                "mission": mission["name"],
                "question": mission["question"],
                "where": mission["where"],
                "k": RESULT_COUNT,
                "results": results,
            },
        )
        print(f"미션 {mission['name']}: {len(results)}편 저장 ({mission['filename']})")

    spring_question = "봄에 개봉한 평점 7점 이상 영화"
    spring_filter = {
        "$and": [
            {"release_month": {"$in": [3, 4, 5]}},
            {"vote_average": {"$gte": 7}},
        ]
    }
    unfiltered = add_genre_names(
        search_movies(spring_question, vector_store=vector_store), genre_names
    )
    filtered = add_genre_names(
        search_movies(spring_question, where=spring_filter, vector_store=vector_store),
        genre_names,
    )
    filters_match = all(
        result["release_date"][5:7] in ("03", "04", "05")
        and result["vote_average"] >= 7
        for result in filtered
    )
    comparison = {
        "question": spring_question,
        "k": RESULT_COUNT,
        "filter": spring_filter,
        "unfiltered_results": unfiltered,
        "filtered_results": filtered,
        "filtered_results_match_conditions": filters_match,
    }
    save_results(output_dir, "spring_rating_filter_comparison.json", comparison)
    print_comparison(unfiltered, filtered)
    print(f"필터 결과 조건 일치: {filters_match}")
    print("비교 결과 저장: outputs/spring_rating_filter_comparison.json")


if __name__ == "__main__":
    run_missions()
