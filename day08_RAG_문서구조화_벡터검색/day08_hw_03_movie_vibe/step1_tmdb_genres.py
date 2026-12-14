import json
import os
from pathlib import Path
import sys

import requests
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")


def fetch_movie_genres():
    load_dotenv()
    access_token = os.getenv("TMDB_ACCESS_TOKEN")
    print(f"TMDB_ACCESS_TOKEN 설정 여부: {'예' if access_token else '아니요'}")

    if not access_token:
        return

    response = requests.get(
        "https://api.themoviedb.org/3/genre/movie/list",
        headers={"Authorization": f"Bearer {access_token}"},
        params={"language": "ko-KR"},
    )
    print(f"장르 목록 응답 상태 코드: {response.status_code}")
    response.raise_for_status()

    data = response.json()
    output_path = Path(__file__).parent / "outputs" / "tmdb_movie_genres_ko.json"
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    print("한국어 장르 이름:")
    for genre in data["genres"]:
        print(f"- {genre['name']}")


if __name__ == "__main__":
    fetch_movie_genres()
