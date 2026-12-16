"""YouTube 검색과 영상 상세 조회 도구."""

import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool
from pydantic import BaseModel, Field


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPOSITORY_ROOT / ".env")

YOUTUBE_API_URL = "https://www.googleapis.com/youtube/v3"


class SearchYouTubeVideosInput(BaseModel):
    """YouTube 영상 검색 인자."""

    query: str = Field(description="검색할 영상 주제나 검색어")


class GetYouTubeVideoDetailsInput(BaseModel):
    """YouTube 영상 상세 조회 인자."""

    video_id: str = Field(description="검색 결과에 있는 YouTube 영상 ID")


def _get_json(endpoint: str, params: dict) -> tuple[dict | None, str | None]:
    api_key = os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        return None, "YouTube API 키가 없습니다. 저장소 위쪽 .env의 YOUTUBE_API_KEY를 확인해 주세요."

    try:
        response = requests.get(
            f"{YOUTUBE_API_URL}/{endpoint}",
            params={**params, "key": api_key},
            timeout=10,
        )
    except requests.RequestException:
        return None, "YouTube API에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요."

    try:
        data = response.json()
    except ValueError:
        return None, "YouTube API 응답을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."

    if not isinstance(data, dict):
        return None, "YouTube API 응답을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."

    if response.status_code >= 400:
        error = data.get("error", {})
        errors = error.get("errors", []) if isinstance(error, dict) else []
        reasons = {
            item.get("reason")
            for item in errors
            if isinstance(item, dict) and item.get("reason")
        }
        if reasons.intersection({"quotaExceeded", "dailyLimitExceeded"}):
            return None, "YouTube API 일일 할당량을 다 썼습니다. 다음 초기화 이후 다시 시도해 주세요."
        if reasons.intersection({"keyInvalid", "keyExpired"}):
            return None, "YouTube API 키가 유효하지 않습니다. .env의 YOUTUBE_API_KEY를 확인해 주세요."
        if "rateLimitExceeded" in reasons:
            return None, "YouTube API 요청이 너무 많습니다. 잠시 뒤 다시 시도해 주세요."
        return None, "YouTube API 요청을 처리하지 못했습니다. API 설정과 입력값을 확인해 주세요."

    return data, None


@tool(args_schema=SearchYouTubeVideosInput)
def search_youtube_videos(query: str) -> str:
    """검색어로 YouTube 공개 영상을 찾아 제목, 채널, 영상 ID와 주소를 반환한다."""
    if not query.strip():
        return "검색어를 입력해 주세요."

    data, error_message = _get_json(
        "search",
        {
            "part": "snippet",
            "q": query.strip(),
            "type": "video",
            "maxResults": 5,
        },
    )
    if error_message:
        return error_message

    items = data.get("items", [])
    if not isinstance(items, list):
        return "YouTube 검색 결과를 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."

    videos = []
    for item in items:
        if not isinstance(item, dict):
            continue
        video_id_data = item.get("id", {})
        if not isinstance(video_id_data, dict):
            continue
        video_id = video_id_data.get("videoId")
        snippet = item.get("snippet", {})
        if not video_id or not isinstance(snippet, dict):
            continue
        title = snippet.get("title", "제목 정보 없음")
        channel = snippet.get("channelTitle", "채널 정보 없음")
        url = f"https://www.youtube.com/watch?v={video_id}"
        videos.append(
            f"- {title}\n  채널: {channel}\n  영상 ID: {video_id}\n  주소: {url}"
        )

    if not videos:
        return f"'{query}' 검색 결과가 없습니다. 다른 검색어로 시도해 주세요."
    return f"'{query}' 검색 결과:\n" + "\n".join(videos)


@tool(args_schema=GetYouTubeVideoDetailsInput)
def get_youtube_video_details(video_id: str) -> str:
    """YouTube 영상 ID로 조회수, 좋아요 수와 영상 길이를 조회한다."""
    if not video_id.strip():
        return "영상 ID를 입력해 주세요."

    data, error_message = _get_json(
        "videos",
        {
            "part": "statistics,contentDetails",
            "id": video_id.strip(),
        },
    )
    if error_message:
        return error_message

    items = data.get("items", [])
    if not isinstance(items, list) or not items:
        return "해당 영상의 상세 정보를 찾을 수 없습니다. 영상 ID를 확인해 주세요."

    video = items[0]
    if not isinstance(video, dict):
        return "해당 영상의 상세 정보를 읽지 못했습니다. 영상 ID를 확인해 주세요."
    statistics = video.get("statistics", {})
    content_details = video.get("contentDetails", {})
    if not isinstance(statistics, dict):
        statistics = {}
    if not isinstance(content_details, dict):
        content_details = {}

    view_count = statistics.get("viewCount", "제공되지 않음")
    like_count = statistics.get("likeCount", "제공되지 않음")
    duration = content_details.get("duration", "제공되지 않음")
    return (
        f"영상 ID: {video_id}\n"
        f"조회수: {view_count}\n"
        f"좋아요: {like_count}\n"
        f"길이 (ISO 8601): {duration}"
    )
