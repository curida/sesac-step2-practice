import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, Field

from step5_search_missions import add_genre_names, make_vector_store, search_movies

sys.stdout.reconfigure(encoding="utf-8")


class MovieSearchConditions(BaseModel):
    search_query: str = Field(
        description=(
            "줄거리 의미 검색어. 질문에서 장르, 개봉 월, 평점 조건을 빼고 "
            "사용자가 원하는 이야기의 의미를 담습니다. 의미 조건이 없으면 "
            "새로운 줄거리 취향을 만들지 말고 질문 표현을 사용합니다."
        )
    )
    genre_names_any: list[str] = Field(
        default_factory=list,
        description="다음 장르 목록 중 원하는 장르. 여러 개면 하나라도 포함되는 영화입니다.",
    )
    release_months: list[int] = Field(
        default_factory=list,
        description="개봉 월 목록. 계절 표현은 한국 기준 월 숫자로 바꿉니다.",
    )
    minimum_vote_average: float | None = Field(
        default=None,
        description="최소 평점. 기준이 없으면 null입니다.",
    )


class MovieReason(BaseModel):
    tmdb_id: int = Field(description="컨텍스트에 있는 영화의 tmdb_id")
    reason: str = Field(description="해당 영화 줄거리만 근거로 쓴 짧은 한국어 추천 이유")


class GroundedMovieReasons(BaseModel):
    recommendations: list[MovieReason] = Field(
        description="추천 이유 목록. 반드시 컨텍스트에 있는 영화의 tmdb_id만 사용합니다."
    )


def load_genre_maps(output_dir):
    genre_data = json.loads(
        (output_dir / "tmdb_movie_genres_ko.json").read_text(encoding="utf-8")
    )
    id_to_name = {genre["id"]: genre["name"] for genre in genre_data["genres"]}
    name_to_id = {name: genre_id for genre_id, name in id_to_name.items()}
    return id_to_name, name_to_id


def conditions_to_filter(conditions, name_to_id):
    unknown_genres = [
        name for name in conditions.genre_names_any if name not in name_to_id
    ]
    if unknown_genres:
        raise ValueError(f"장르 목록에 없는 이름이 추출되었습니다: {unknown_genres}")

    invalid_months = [
        month for month in conditions.release_months if month < 1 or month > 12
    ]
    if invalid_months:
        raise ValueError(f"개봉 월은 1~12 사이여야 합니다: {invalid_months}")

    rating = conditions.minimum_vote_average
    if rating is not None and (rating < 0 or rating > 10):
        raise ValueError("최소 평점은 0~10 사이여야 합니다.")

    filters = []
    genre_filters = [
        {"genre_ids": {"$contains": name_to_id[name]}}
        for name in dict.fromkeys(conditions.genre_names_any)
    ]
    if len(genre_filters) == 1:
        filters.append(genre_filters[0])
    elif genre_filters:
        filters.append({"$or": genre_filters})

    months = sorted(set(conditions.release_months))
    if months:
        filters.append({"release_month": {"$in": months}})

    if rating is not None:
        filters.append({"vote_average": {"$gte": rating}})

    if not filters:
        return None
    if len(filters) == 1:
        return filters[0]
    return {"$and": filters}


def make_recommendation_answer(recommendations):
    if not recommendations:
        return "조건에 맞는 영화를 찾지 못했습니다."

    sections = []
    for index, movie in enumerate(recommendations, start=1):
        genres = ", ".join(movie["genre_names"])
        sections.append(
            f"{index}. {movie['title']}\n"
            f"추천 이유: {movie['reason']}\n"
            f"개봉일: {movie['release_date']} · 장르: {genres} · "
            f"평점: {movie['vote_average']}"
        )
    return "\n\n".join(sections)


def create_recommendation_resources():
    load_dotenv()
    upstage_api_key = os.getenv("UPSTAGE_API_KEY")
    if not upstage_api_key:
        raise RuntimeError("UPSTAGE_API_KEY가 설정되지 않았습니다.")

    output_dir = Path(__file__).parent / "outputs"
    id_to_name, name_to_id = load_genre_maps(output_dir)
    return {
        "model": ChatUpstage(model="solar-mini-4-5", api_key=upstage_api_key),
        "vector_store": make_vector_store(),
        "id_to_name": id_to_name,
        "name_to_id": name_to_id,
    }


def summarize_found_movies(found_movies):
    return [
        {
            "tmdb_id": movie["tmdb_id"],
            "title": movie["title"],
            "release_date": movie["release_date"],
            "genre_names": movie["genre_names"],
            "vote_average": movie["vote_average"],
            "similarity": movie["similarity"],
        }
        for movie in found_movies
    ]


def recommend_movies(question, resources=None):
    if resources is None:
        resources = create_recommendation_resources()
    id_to_name = resources["id_to_name"]
    name_to_id = resources["name_to_id"]
    genre_names = list(name_to_id)
    model = resources["model"]

    extraction_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "질문에서 줄거리 의미 검색어와 metadata 조건만 추출하세요. "
                "genre_names_any는 아래의 한국어 장르 목록에서만 고르세요. "
                "여러 장르는 질문이 '또는' 관계일 때 목록에 함께 넣으세요. "
                "계절은 한국 기준으로 봄 3~5월, 여름 6~8월, 가을 9~11월, "
                "겨울 12~2월입니다. 추측해서 질문에 없는 장르, 월, 평점을 만들지 마세요. "
                "줄거리 의미 조건이 명시되지 않으면 이야기를 지어내지 말고 "
                "질문의 원래 표현을 검색어로 사용하세요.\n"
                "허용 장르: {genre_names}",
            ),
            ("human", "{question}"),
        ]
    )
    extractor = extraction_prompt | model.with_structured_output(MovieSearchConditions)
    conditions = extractor.invoke(
        {"question": question, "genre_names": ", ".join(genre_names)}
    )
    where = conditions_to_filter(conditions, name_to_id)

    search_query = conditions.search_query.strip() or question
    found_movies = search_movies(
        search_query,
        where=where,
        k=3,
        vector_store=resources["vector_store"],
    )
    add_genre_names(found_movies, id_to_name)

    if not found_movies:
        return {
            "question": question,
            "search_query": search_query,
            "conditions": conditions.model_dump(),
            "where": where,
            "found_movies": [],
            "recommendations": [],
            "answer": make_recommendation_answer([]),
        }

    movie_context = [
        {
            "tmdb_id": movie["tmdb_id"],
            "overview": movie["overview"],
        }
        for movie in found_movies
    ]
    answer_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "검색된 영화만 추천하세요. 각 추천은 제공된 영화의 tmdb_id와 정확히 연결하고, "
                "영화마다 줄거리 overview에 명시된 내용만 근거로 짧은 한국어 이유를 쓰세요. "
                "이유에는 영화 제목, 장르, 개봉일, 평점을 쓰지 마세요. "
                "줄거리에 없는 사실을 보태거나 컨텍스트 밖의 영화 또는 ID를 만들지 마세요. "
                "영화가 질문의 이야기 취향과 맞는 근거가 부족하면 그 영화를 목록에서 빼세요.",
            ),
            (
                "human",
                "사용자 질문:\n{question}\n\n검색된 영화 컨텍스트(JSON):\n{movie_context}",
            ),
        ]
    )
    reason_chain = answer_prompt | model.with_structured_output(GroundedMovieReasons)
    reasons = reason_chain.invoke(
        {
            "question": question,
            "movie_context": json.dumps(movie_context, ensure_ascii=False, indent=2),
        }
    )

    movie_by_id = {movie["tmdb_id"]: movie for movie in found_movies}
    reason_by_id = {}
    for item in reasons.recommendations:
        if item.tmdb_id in movie_by_id and item.tmdb_id not in reason_by_id:
            reason_by_id[item.tmdb_id] = item.reason

    recommendations = []
    for movie in found_movies:
        reason = reason_by_id.get(movie["tmdb_id"])
        if reason:
            recommendations.append(
                {
                    "tmdb_id": movie["tmdb_id"],
                    "title": movie["title"],
                    "reason": reason,
                    "release_date": movie["release_date"],
                    "genre_names": movie["genre_names"],
                    "vote_average": movie["vote_average"],
                    "similarity": movie["similarity"],
                    "overview": movie["overview"],
                }
            )

    return {
        "question": question,
        "search_query": search_query,
        "conditions": conditions.model_dump(),
        "where": where,
        "found_movies": summarize_found_movies(found_movies),
        "recommendations": recommendations,
        "answer": make_recommendation_answer(recommendations),
    }


if __name__ == "__main__":
    question_1 = "평점 7점 이상인 SF 영화 중 주말에 볼 작품을 추천해 줘."
    result = recommend_movies(question_1)
    print(json.dumps(result, ensure_ascii=False, indent=2))
