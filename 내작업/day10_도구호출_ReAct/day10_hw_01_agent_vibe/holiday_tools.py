"""공휴일·기념일 조회와 날짜 계산 도구."""

from datetime import date
import os
from pathlib import Path
from typing import Literal
from urllib.parse import unquote

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool
from pydantic import BaseModel, Field


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPOSITORY_ROOT / ".env")

SPECIAL_DAYS_URL = (
    "http://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService"
)


class MonthlySpecialDaysInput(BaseModel):
    """월별 공휴일이나 기념일 조회 인자."""

    year: int = Field(description="조회할 연도")
    month: int = Field(description="조회할 월 (1~12)")
    kind: Literal["holiday", "anniversary"] = Field(
        description="공휴일은 holiday, 기념일은 anniversary"
    )


class DaysUntilInput(BaseModel):
    """남은 날 계산 인자."""

    target_date: str = Field(description="계산할 날짜 (YYYY-MM-DD)")


@tool(args_schema=MonthlySpecialDaysInput)
def get_monthly_special_days(
    year: int, month: int, kind: Literal["holiday", "anniversary"]
) -> str:
    """연도와 월을 지정해 공휴일 또는 기념일을 찾는다."""
    if month < 1 or month > 12:
        return "월은 1부터 12 사이로 입력해 주세요."

    service_key = os.getenv("DATA_GO_KR_KEY")
    if not service_key:
        return "특일 정보 API 키가 없습니다. 저장소 위쪽 .env의 DATA_GO_KR_KEY를 확인해 주세요."

    operation = "getHoliDeInfo" if kind == "holiday" else "getAnniversaryInfo"
    try:
        response = requests.get(
            f"{SPECIAL_DAYS_URL}/{operation}",
            params={
                "solYear": f"{year:04d}",
                "solMonth": f"{month:02d}",
                "ServiceKey": unquote(service_key),
                "_type": "json",
                "numOfRows": 20,
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
    except requests.RequestException:
        return "특일 정보 API에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요."
    except ValueError:
        return "특일 정보 API 응답을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."

    if not isinstance(data, dict):
        return "특일 정보 API 응답을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."

    api_response = data.get("response", {})
    if not isinstance(api_response, dict):
        return "특일 정보 API 응답을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."
    header = api_response.get("header", {})
    if not isinstance(header, dict):
        return "특일 정보 API 응답을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."
    if header.get("resultCode") != "00":
        return "특일 정보 API가 정상 응답을 주지 않았습니다. API 키와 이용 신청 상태를 확인해 주세요."

    body = api_response.get("body", {})
    if not isinstance(body, dict):
        return "특일 정보 API 응답을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요."
    items_container = body.get("items", {})
    items = items_container.get("item", []) if isinstance(items_container, dict) else []
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        items = []
    items = [item for item in items if isinstance(item, dict)]

    if kind == "holiday":
        items = [item for item in items if item.get("isHoliday") == "Y"]

    label = "공휴일" if kind == "holiday" else "기념일"
    if not items:
        return f"{year}년 {month}월에는 조회된 {label}이 없습니다."

    lines = []
    for item in items:
        raw_date = str(item.get("locdate", ""))
        formatted_date = (
            f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
            if len(raw_date) == 8
            else raw_date
        )
        line = f"- {formatted_date} {item.get('dateName', '이름 없음')}"
        if kind == "anniversary":
            holiday_status = "공휴일" if item.get("isHoliday") == "Y" else "공휴일 아님"
            line += f" ({holiday_status})"
        lines.append(line)

    return f"{year}년 {month}월 {label}:\n" + "\n".join(lines)


@tool(args_schema=DaysUntilInput)
def days_until(target_date: str) -> str:
    """오늘부터 지정한 날짜까지 남은 날을 센다. 오늘은 0일, 내일은 1일이다."""
    try:
        parsed_date = date.fromisoformat(target_date)
        if parsed_date.isoformat() != target_date:
            return "날짜는 YYYY-MM-DD 형식으로 입력해 주세요."
    except (TypeError, ValueError):
        return "실제 달력에 있는 날짜를 YYYY-MM-DD 형식으로 입력해 주세요."

    today = date.today()
    if parsed_date < today:
        return f"{target_date}은 이미 지난 날짜입니다."

    remaining_days = (parsed_date - today).days
    return f"오늘부터 {target_date}까지 {remaining_days}일 남았습니다."


def main() -> None:
    """에이전트 없이 두 도구의 대표 입력을 직접 확인한다."""
    examples = [
        (
            "공휴일이 있는 달",
            get_monthly_special_days,
            {"year": 2026, "month": 12, "kind": "holiday"},
        ),
        (
            "공휴일이 없는 달",
            get_monthly_special_days,
            {"year": 2026, "month": 11, "kind": "holiday"},
        ),
        (
            "없는 월",
            get_monthly_special_days,
            {"year": 2026, "month": 13, "kind": "holiday"},
        ),
        ("지난 날짜", days_until, {"target_date": "2026-12-15"}),
        ("없는 날짜", days_until, {"target_date": "2026-02-30"}),
    ]
    for label, selected_tool, arguments in examples:
        print(f"[{label}]")
        print(selected_tool.invoke(arguments))


if __name__ == "__main__":
    main()
