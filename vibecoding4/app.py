"""냉장고를 부탁해 — Streamlit 화면.  실행: streamlit run app.py

1단계: 냉장고 사진을 올리면 이미지 인식 모델이 재료를 찾아 준다.
2단계: 인식한 재료(고치거나 더한 것)로 텍스트 생성 모델이 레시피를 추천한다.
"""
import streamlit as st

from fridge_ai import CATEGORIES, CUISINES, DIFFICULTY_LEVELS, generate_recipes, recognize_ingredients
from openrouter_client import ApiError, ConfigError

MAX_UPLOAD_MB = 10

st.set_page_config(page_title="냉장고를 부탁해", page_icon="🧊", layout="centered")


def init_state():
    st.session_state.setdefault("ingredients", [])     # [{name, quantity, category}]
    st.session_state.setdefault("recognition", None)   # 마지막 인식 정보 {model, seconds, raw, file}
    st.session_state.setdefault("extra_ingredients", [])  # 레시피 화면에서 직접 추가한 재료 이름
    st.session_state.setdefault("recipes", [])         # 마지막으로 생성한 레시피 목록
    st.session_state.setdefault("generation", None)    # 마지막 생성 정보 {model, seconds, raw, ingredients}
    # 레시피 화면에서 고른 재료. None이면 '전부 선택'. 위젯 값은 다른 메뉴로 가면 지워지므로 따로 보관한다.
    st.session_state.setdefault("chosen_ingredients", None)


def show_error(error):
    if isinstance(error, ConfigError):
        st.error(f"설정 오류: {error}")
    elif isinstance(error, ValueError):
        st.warning(str(error))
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
        st.session_state["chosen_ingredients"] = None  # 새로 인식하면 레시피 화면 재료를 다시 전부 선택

    info = st.session_state["recognition"]
    if info and info.get("file") == file.name:
        if not st.session_state["ingredients"]:
            st.warning("재료를 찾지 못했어요. 냉장고 안이 잘 보이는 밝은 사진으로 다시 해 보세요.")
            with st.expander("AI 원문 응답"):
                st.text(info["raw"])
            return
        render_ingredients(st.session_state["ingredients"])
        st.caption(f"모델 {info['model']} · {info['seconds']}초")


def ingredient_options():
    """레시피 화면에서 고를 수 있는 재료 이름: 인식한 재료 + 직접 추가한 재료 (중복 없이)"""
    names = [i["name"] for i in st.session_state["ingredients"]] + st.session_state["extra_ingredients"]
    return list(dict.fromkeys(names))


def add_extra_ingredients():
    text = st.session_state.get("extra_input", "")
    new = [n.strip() for n in text.replace("、", ",").split(",") if n.strip()]
    if new:
        st.session_state["extra_ingredients"] = list(dict.fromkeys(st.session_state["extra_ingredients"] + new))
        # 새로 넣은 재료는 바로 선택된 상태로 둔다.
        current = st.session_state.get("ingredient_picker", ingredient_options())
        st.session_state["chosen_ingredients"] = list(dict.fromkeys(current + new))
        st.session_state["ingredient_picker"] = st.session_state["chosen_ingredients"]
    st.session_state["extra_input"] = ""


def render_recipe(recipe, index):
    meta = [f"⏱ {recipe['time_min']}분" if recipe["time_min"] else None, f"난이도 {recipe['difficulty']}",
            f"🔥 약 {recipe['calories_kcal']}kcal(1인분)" if recipe["calories_kcal"] else None, recipe["cuisine"]]
    with st.expander(f"{index}. {recipe['name']}", expanded=index == 1):
        st.caption(" · ".join(m for m in meta if m))
        if recipe["summary"]:
            st.write(recipe["summary"])
        st.markdown("**재료**")
        st.write(", ".join(recipe["ingredients"]) or "-")
        if recipe["missing"]:
            st.markdown(f"**더 필요한 재료**: {', '.join(recipe['missing'])}")
        st.markdown("**조리 순서**")
        st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(recipe["steps"], start=1)))


def page_recipes():
    st.header("🍳 레시피 생성")
    options = ingredient_options()
    if not options:
        st.info("먼저 [재료 인식]에서 냉장고 사진을 인식하거나, 아래에 재료를 직접 적어 주세요.")
    chosen = st.session_state["chosen_ingredients"]
    chosen = options if chosen is None else [n for n in chosen if n in options]
    if "ingredient_picker" not in st.session_state or st.session_state["ingredient_picker"] != chosen:
        st.session_state["ingredient_picker"] = chosen

    def remember_choice():
        st.session_state["chosen_ingredients"] = st.session_state["ingredient_picker"]

    st.multiselect("쓸 재료 (빼고 싶은 재료는 ×)", options, key="ingredient_picker", on_change=remember_choice)
    st.text_input("재료 직접 추가 (쉼표로 여러 개)", key="extra_input", placeholder="예: 두부, 김치", on_change=add_extra_ingredients)

    col1, col2 = st.columns(2)
    cuisine = col1.selectbox("요리 종류", CUISINES)
    difficulty = col2.selectbox("난이도", DIFFICULTY_LEVELS)
    max_minutes = col1.slider("최대 조리 시간(분)", 15, 120, 30, step=5)
    servings = col2.number_input("인분", 1, 6, 2)

    selected = st.session_state["ingredient_picker"]
    if st.button("레시피 생성", type="primary", disabled=not selected):
        status = st.empty()

        def on_retry(attempt, wait, error):
            status.info(f"AI 서버가 붐벼서 {wait}초 뒤 다시 시도해요 ({attempt}번째 실패)")

        try:
            with st.spinner("AI 요리사가 레시피를 고민하는 중이에요... (30초~1분 걸릴 수 있어요)"):
                result = generate_recipes(selected, cuisine, difficulty, int(max_minutes), int(servings), on_retry=on_retry)
        except Exception as error:
            status.empty()
            show_error(error)
            return
        status.empty()
        st.session_state["recipes"] = result["recipes"]
        st.session_state["generation"] = {**result, "ingredients": list(selected)}
    if not selected:
        st.caption("재료를 하나 이상 골라야 레시피를 만들 수 있어요.")

    info = st.session_state["generation"]
    if info:
        if not st.session_state["recipes"]:
            st.warning("레시피를 정리하지 못했어요. 다시 한 번 눌러 주세요. 아래는 AI 원문이에요.")
            with st.expander("AI 원문 응답"):
                st.text(info["raw"])
            return
        st.subheader(f"추천 레시피 {len(st.session_state['recipes'])}개")
        st.caption(f"재료: {', '.join(info['ingredients'])} · 모델 {info['model']} · {info['seconds']}초")
        for n, recipe in enumerate(st.session_state["recipes"], start=1):
            render_recipe(recipe, n)


PAGES = {"📷 재료 인식": page_recognize, "🍳 레시피 생성": page_recipes}


def main():
    init_state()
    st.title("🧊 냉장고를 부탁해")
    with st.sidebar:
        st.header("메뉴")
        page = st.radio("메뉴", list(PAGES), label_visibility="collapsed")
        if st.session_state["ingredients"]:
            st.caption(f"인식한 재료 {len(st.session_state['ingredients'])}가지")
    PAGES[page]()


main()
