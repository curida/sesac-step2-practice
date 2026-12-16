"""Solar 에이전트와 대화하는 일정·공부 도우미 화면."""

import re

import streamlit as st
from langchain_core.messages import AIMessage, ToolMessage

from agent import create_study_agent


YOUTUBE_VIDEO_PATTERN = re.compile(
    r"- (?P<title>.*?)\r?\n\s+채널: (?P<channel>.*?)\r?\n"
    r"\s+영상 ID: (?P<video_id>.*?)\r?\n\s+주소: (?P<url>https?://\S+)"
)


def _message_text(content) -> str:
    """LangChain 메시지 내용을 화면에 표시할 문자열로 바꾼다."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict) and isinstance(block.get("text"), str)
        )
    return str(content)


def _get_turn_details(messages):
    """이번 응답의 도구 기록과 검색된 영상 정보를 모은다."""
    tool_records = []
    records_by_id = {}
    videos = []

    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                record = {
                    "name": call["name"],
                    "args": call["args"],
                    "result": "",
                }
                tool_records.append(record)
                if call.get("id"):
                    records_by_id[call["id"]] = record

        elif isinstance(message, ToolMessage):
            record = records_by_id.get(message.tool_call_id)
            result = _message_text(message.content)
            if record:
                record["result"] = result
            else:
                record = {
                    "name": message.name or "도구",
                    "args": {},
                    "result": result,
                }
                tool_records.append(record)

            if message.name == "search_youtube_videos":
                for match in YOUTUBE_VIDEO_PATTERN.finditer(result):
                    videos.append(
                        {
                            "title": match.group("title"),
                            "channel": match.group("channel"),
                            "video_id": match.group("video_id"),
                            "url": match.group("url"),
                        }
                    )

    return tool_records, videos


def make_reply(agent_messages, question):
    """이전 에이전트 메시지와 질문으로 답·도구·영상 정보를 만든다."""
    result = create_study_agent().invoke(
        {"messages": [*agent_messages, {"role": "user", "content": question}]}
    )
    returned_messages = result["messages"]
    new_messages = returned_messages[len(agent_messages) :]
    answer = next(
        (
            _message_text(message.content)
            for message in reversed(new_messages)
            if isinstance(message, AIMessage) and message.content
        ),
        "답변을 만들지 못했습니다. 다시 질문해 주세요.",
    )
    tool_records, found_videos = _get_turn_details(new_messages)

    # 답변에 추천한 영상 주소가 있으면 그것만 보여 준다. 주소가 없으면 검색 결과를 모두 보여 준다.
    selected_videos = [video for video in found_videos if video["url"] in answer]
    videos_to_show = selected_videos or found_videos

    return {
        "answer": answer,
        "agent_messages": returned_messages,
        "tools": tool_records,
        "videos": videos_to_show,
    }


def _render_chat_message(message):
    """질문 또는 답, 영상, 도구 기록을 채팅 말풍선에 표시한다."""
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] != "assistant":
            return

        for video in message.get("videos", []):
            st.caption(f"{video['title']} · {video['channel']}")
            st.video(video["url"])

        tools = message.get("tools", [])
        if tools:
            with st.expander("사용한 도구"):
                for tool in tools:
                    st.markdown(f"**{tool['name']}**")
                    st.json(tool["args"])
                    st.text(tool["result"])


st.set_page_config(page_title="내 일정과 공부 도우미", page_icon=":material/event:")
st.title("내 일정과 공부 도우미")
st.caption("공휴일, 할 일, 공부할 영상을 찾아 답합니다.")

if "agent_messages" not in st.session_state:
    st.session_state.agent_messages = []
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

with st.chat_message("assistant"):
    st.markdown("공휴일, 할 일, 공부할 영상을 물으면 답합니다.")

for saved_message in st.session_state.chat_messages:
    _render_chat_message(saved_message)

question = st.chat_input("예: 이번 달 공휴일에 볼 면접 준비 영상 하나 찾아 줘")
if question:
    user_message = {"role": "user", "content": question}
    st.session_state.chat_messages.append(user_message)
    _render_chat_message(user_message)

    with st.chat_message("assistant"):
        with st.spinner("답을 만들고 있습니다"):
            reply = make_reply(st.session_state.agent_messages, question)
        st.session_state.agent_messages = reply["agent_messages"]
        assistant_message = {
            "role": "assistant",
            "content": reply["answer"],
            "videos": reply["videos"],
            "tools": reply["tools"],
        }
        st.session_state.chat_messages.append(assistant_message)
        st.markdown(assistant_message["content"])
        for video in assistant_message["videos"]:
            st.caption(f"{video['title']} · {video['channel']}")
            st.video(video["url"])
        if assistant_message["tools"]:
            with st.expander("사용한 도구"):
                for tool in assistant_message["tools"]:
                    st.markdown(f"**{tool['name']}**")
                    st.json(tool["args"])
                    st.text(tool["result"])
