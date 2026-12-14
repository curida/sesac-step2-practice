import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")


def collect_2026_movies():
    load_dotenv()
    access_token = os.getenv("TMDB_ACCESS_TOKEN")
    if not access_token:
        raise RuntimeError("TMDB_ACCESS_TOKEN이 설정되지 않았습니다.")

    movies = []
    page = 1

    while len(movies) < 30:
        response = requests.get(
            "https://api.themoviedb.org/3/discover/movie",
            headers={"Authorization": f"Bearer {access_token}"},
            params={
                "language": "ko-KR",
                "primary_release_date.gte": "2026-01-01",
                "primary_release_date.lte": "2026-12-31",
                "sort_by": "popularity.desc",
                "page": page,
            },
        )
        response.raise_for_status()
        results = response.json()["results"]
        movies.extend(
            movie
            for movie in results
            if movie["release_date"].startswith("2026-") and movie["overview"].strip()
        )
        if not results:
            break
        page += 1

    output_path = Path(__file__).parent / "outputs" / "tmdb_movies_2026.json"
    output_path.write_text(
        json.dumps(movies, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"수집 영화 수: {len(movies)}편")
    print(f"첫 영화: {movies[0]['title']} ({movies[0]['release_date']})")
    print(f"모두 2026년 개봉: {all(movie['release_date'].startswith('2026-') for movie in movies)}")
    print(f"줄거리 빈 영화 없음: {all(movie['overview'].strip() for movie in movies)}")


if __name__ == "__main__":
    collect_2026_movies()
