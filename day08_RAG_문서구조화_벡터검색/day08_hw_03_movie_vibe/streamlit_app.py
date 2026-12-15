"""2026 개봉작을 대화로 찾는 Streamlit 화면.

이 폴더에서 실행합니다: uv run python -m streamlit run streamlit_app.py
"""

import streamlit as st

from step6_recommend import create_recommendation_resources, recommend_movies

NOTICE = "This product uses the TMDB API but is not endorsed or certified by TMDB."


@st.cache_resource
def load_recommender():
    """모델과 Chroma를 앱 실행 동안 재사용합니다."""
    return create_recommendation_resources()


def make_reply(messages):
    """마지막 사용자 질문으로 추천 결과를 만듭니다."""
    question = next(
        message["content"]
        for message in reversed(messages)
        if message["role"] == "user"
    )
    return recommend_movies(question, resources=load_recommender())


def render_recommendation(reply):
    st.markdown(reply["answer"])

    conditions = reply["conditions"]
    with st.expander("질문에서 뽑은 조건", expanded=False):
        st.markdown(f"- 의미 검색어: {reply['search_query']}")
        genres = conditions["genre_names_any"]
        st.markdown(f"- 장르: {' 또는 '.join(genres) if genres else '조건 없음'}")
        months = conditions["release_months"]
        month_text = ", ".join(f"{month}월" for month in months) if months else "조건 없음"
        st.markdown(f"- 개봉 월: {month_text}")
        rating = conditions["minimum_vote_average"]
        rating_text = f"{rating:g}점 이상" if rating is not None else "조건 없음"
        st.markdown(f"- 최소 평점: {rating_text}")

    for movie in reply["recommendations"]:
        with st.container(border=True):
            st.markdown(f"#### {movie['title']}")
            genres = ", ".join(movie["genre_names"])
            st.caption(
                f"개봉일 {movie['release_date']} · 장르 {genres} · "
                f"평점 {movie['vote_average']:g}"
            )
            overview = movie["overview"].strip()
            overview_preview = overview[:180].rstrip()
            if len(overview) > 180:
                overview_preview += "…"
            st.write(overview_preview)


def render_message(message):
    with st.chat_message(message["role"]):
        if message["role"] == "assistant" and "recommendation" in message:
            render_recommendation(message["recommendation"])
        else:
            st.markdown(message["content"])


st.set_page_config(page_title="2026 영화 찾기", page_icon=":material/movie:")
st.title("2026 개봉 영화 찾기")
st.caption("보고 싶은 이야기와 조건을 입력하면 2026년 개봉작에서 찾아 추천합니다.")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.chat_message("assistant"):
    st.markdown("보고 싶은 영화의 이야기와 조건을 입력합니다.")

for message in st.session_state.messages:
    render_message(message)

question = st.chat_input("예: 우주를 배경으로 한 긴장감 있는 영화 추천해 줘")
if question:
    user_message = {"role": "user", "content": question}
    st.session_state.messages.append(user_message)
    render_message(user_message)

    with st.chat_message("assistant"):
        with st.spinner("영화를 찾고 있습니다"):
            reply = make_reply(st.session_state.messages)
        render_recommendation(reply)

    st.session_state.messages.append(
        {"role": "assistant", "content": reply["answer"], "recommendation": reply}
    )

st.divider()
st.caption(NOTICE)  # TMDB 이용약관이 요구하는 출처 고지
