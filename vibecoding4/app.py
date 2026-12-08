"""냉장고를 부탁해 — Streamlit 화면.  실행: streamlit run app.py

1단계: 냉장고 사진을 올리면 이미지 인식 모델이 재료를 찾아 준다.
"""
import streamlit as st

from fridge_ai import CATEGORIES, recognize_ingredients
from openrouter_client import ApiError, ConfigError

MAX_UPLOAD_MB = 10

st.set_page_config(page_title="냉장고를 부탁해", page_icon="🧊", layout="centered")


def init_state():
    st.session_state.setdefault("ingredients", [])     # [{name, quantity, category}]
    st.session_state.setdefault("recognition", None)   # 마지막 인식 정보 {model, seconds, raw, file}


def show_error(error):
    if isinstance(error, ConfigError):
        st.error(f"설정 오류: {error}")
    elif isinstance(error, ApiError):
        if error.status == 429:
            st.error("AI 서버가 지금 붐벼서 여러 번 다시 시도했지만 실패했어요. 1~2분 뒤 다시 눌러 주세요. 계속되면 .env의 모델을 바꿔 보세요.")
        elif error.status in (401, 403):
            st.error("API 키가 맞지 않아요. .env의 OPENROUTER_API_KEY를 확인해 주세요.")
        elif error.status == 404:
            st.error("이 무료 모델은 지금 쓸 수 없어요. python list_free_models.py로 다른 모델을 찾아 .env를 바꿔 주세요.")
        else:
            st.error("AI 요청이 실패했어요.")
        st.caption(str(error))
    else:
        st.error(f"예상하지 못한 오류가 났어요: {error}")


def render_ingredients(items):
    st.subheader(f"찾은 재료 {len(items)}가지")
    for category in CATEGORIES:
        group = [i for i in items if i["category"] == category]
        if not group:
            continue
        st.markdown(f"**{category}**")
        st.write(" · ".join(f"{i['name']}" + (f" ({i['quantity']})" if i["quantity"] else "") for i in group))


def page_recognize():
    st.header("📷 재료 인식")
    st.write("냉장고 안을 찍은 사진을 올리면 AI가 들어 있는 식재료를 찾아 줘요.")

    file = st.file_uploader("냉장고 사진", type=["jpg", "jpeg", "png", "webp"])
    if file is None:
        if st.session_state["ingredients"]:
            render_ingredients(st.session_state["ingredients"])
        return

    if file.size > MAX_UPLOAD_MB * 1024 * 1024:
        st.warning(f"사진이 {MAX_UPLOAD_MB}MB보다 커요. 더 작은 사진을 올려 주세요.")
        return

    st.image(file, caption=file.name, width="stretch")

    if st.button("재료 인식 시작", type="primary"):
        status = st.empty()

        def on_retry(attempt, wait, error):
            status.info(f"AI 서버가 붐벼서 {wait}초 뒤 다시 시도해요 ({attempt}번째 실패)")

        try:
            with st.spinner("AI가 냉장고를 살펴보는 중이에요..."):
                result = recognize_ingredients(file.getvalue(), on_retry=on_retry)
        except Exception as error:  # 화면이 멈추지 않도록 모든 오류를 안내로 바꾼다
            status.empty()
            show_error(error)
            return
        status.empty()
        st.session_state["ingredients"] = result["ingredients"]
        st.session_state["recognition"] = {**result, "file": file.name}

    info = st.session_state["recognition"]
    if info and info.get("file") == file.name:
        if not st.session_state["ingredients"]:
            st.warning("재료를 찾지 못했어요. 냉장고 안이 잘 보이는 밝은 사진으로 다시 해 보세요.")
            with st.expander("AI 원문 응답"):
                st.text(info["raw"])
            return
        render_ingredients(st.session_state["ingredients"])
        st.caption(f"모델 {info['model']} · {info['seconds']}초")


def main():
    init_state()
    st.title("🧊 냉장고를 부탁해")
    page_recognize()


main()
