"""청년 복지 안내서 검색 결과와 원본 쪽수를 보여 주는 Streamlit 대화 화면."""

import streamlit as st

from answer_question import answer_question


def make_reply(messages):
    """Pass the latest user question to the stage-6 grounded answer function."""
    return answer_question(messages[-1]["content"])


st.set_page_config(page_title="청년 복지 안내", page_icon=":material/chat:")
st.title("청년 복지서비스 안내")
st.caption("청년 고용·주거 지원 안내서에서 관련 내용을 찾아 원본 쪽수와 함께 답합니다.")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.chat_message("assistant"):
    st.markdown("청년 고용, 주거 지원에 관해 궁금한 것을 입력합니다.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("예: 청년월세 지원은 얼마까지 받을 수 있어?")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("안내서 근거를 찾고 있습니다"):
            reply = make_reply(st.session_state.messages)
        st.markdown(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})
