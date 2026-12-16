"""Solar와 1~3단계 도구를 묶은 일정·공부 도우미 에이전트."""

import os
from datetime import date
from pathlib import Path

from dotenv import dotenv_values
from langchain.agents import create_agent
from langchain_upstage import ChatUpstage

from holiday_tools import days_until, get_monthly_special_days
from todo_tools import add_todo, get_todos
from youtube_tools import get_youtube_video_details, search_youtube_videos


HERE = Path(__file__).resolve().parent
for folder in (HERE.parents[2], HERE.parents[1], HERE.parent, HERE):
    env_file = folder / ".env"
    if env_file.exists():
        for key, value in dotenv_values(env_file).items():
            if value:
                os.environ[key] = value


TOOLS = [
    get_monthly_special_days,
    days_until,
    add_todo,
    get_todos,
    search_youtube_videos,
    get_youtube_video_details,
]


def create_study_agent():
    """오늘 날짜를 포함한 시스템 프롬프트로 에이전트를 만든다."""
    today = date.today().isoformat()
    system_prompt = f"""[역할]
너는 취업 준비생의 일정과 공부를 돕는 한국어 도우미다.
오늘 날짜는 {today}다.

[규칙]
- 공휴일·기념일, 남은 날, 할 일, YouTube 정보는 필요할 때 연결된 도구로 확인한다.
- 상대 날짜 표현은 오늘 날짜를 기준으로 해석한다. '이번 달'은 오늘 날짜의 연도와 월이다.
- '그날까지 며칠'이라고 물으면 조회한 공휴일 중 오늘 이후 가장 가까운 날짜를 days_until 도구로 계산한다.
- 도구 결과에 없는 날짜, 할 일, 영상 정보나 수치를 지어내지 않는다.
- 도구가 안내 문장을 반환하면 그 내용을 근거로 답한다.
- 도구를 쓴 뒤 날짜나 정보는 관찰 결과와 일치하게 답한다.

[출력 형식]
한국어로 간결하게 답한다. 공휴일은 날짜와 이름을, 남은 날은 계산된 일수를 함께 제시한다.
YouTube 영상을 선택했다면 검색 결과에 있는 제목, 채널, 주소를 답에 포함한다."""

    model = ChatUpstage(
        model="solar-mini-4-5",
        base_url="https://api.upstage.ai/v1",
    )
    return create_agent(model=model, tools=TOOLS, system_prompt=system_prompt)


def main() -> None:
    """한 질문을 실행하고 반환된 메시지를 순서대로 확인한다."""
    question = "이번 달 공휴일이 언제고, 그날까지 며칠 남았어?"
    today = date.today()
    result = create_study_agent().invoke(
        {"messages": [{"role": "user", "content": question}]}
    )

    print(f"오늘 날짜: {today.isoformat()}")
    print(f"질문: {question}\n")
    for index, message in enumerate(result["messages"], start=1):
        print(f"[{index}] 종류: {type(message).__name__}")
        tool_calls = getattr(message, "tool_calls", [])
        for tool_call in tool_calls:
            print(f"도구 이름: {tool_call['name']}")
            print(f"인자: {tool_call['args']}")
        if getattr(message, "name", None):
            print(f"도구 이름: {message.name}")
        print(f"내용: {message.content}\n")


if __name__ == "__main__":
    main()
