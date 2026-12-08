"""냉장고를 부탁해 — Streamlit 화면.  실행: streamlit run app.py

1단계: 냉장고 사진을 올리면 이미지 인식 모델이 재료를 찾아 준다.
2단계: 인식한 재료(고치거나 더한 것)로 텍스트 생성 모델이 레시피를 추천한다.
3단계: 로그인(데모 계정)하고, 마음에 드는 레시피를 저장해 대시보드·나의 레시피에서 본다.
화면: 디자인 시안 A(2단 작업대 · 핑크 체크). 색·장식은 theme.py.
"""
from html import escape

import streamlit as st

from fridge_ai import CATEGORIES, CUISINES, DIFFICULTY_LEVELS, generate_recipes, recognize_ingredients
import storage
import theme
from openrouter_client import ApiError, ConfigError

MAX_UPLOAD_MB = 10

st.set_page_config(page_title="냉장고를 부탁해", page_icon="🧊", layout="wide", initial_sidebar_state="collapsed")


def init_state():
    st.session_state.setdefault("user", None)          # 로그인한 사용자 {username, nickname}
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
    theme.section_title(f"찾은 재료 {len(items)}가지", with_heart=True)
    ordered = sorted(items, key=lambda i: CATEGORIES.index(i["category"]) if i["category"] in CATEGORIES else len(CATEGORIES))
    theme.chips(ordered)
    st.caption("칩 색은 분류: 핑크 채소 · 주황 과일 · 살구 달걀/육류/해산물/유제품 · 흰색 그 밖")


def recognize_panel():
    theme.section_title("1. 냉장고 사진")
    st.caption("냉장고 안을 찍은 사진을 올리면 AI가 들어 있는 식재료를 찾아 줘요.")

    file = st.file_uploader("냉장고 사진", type=["jpg", "jpeg", "png", "webp"], label_visibility="collapsed")
    if file is None:
        if st.session_state["ingredients"]:
            render_ingredients(st.session_state["ingredients"])
        return

    if file.size > MAX_UPLOAD_MB * 1024 * 1024:
        st.warning(f"사진이 {MAX_UPLOAD_MB}MB보다 커요. 더 작은 사진을 올려 주세요.")
        return

    st.image(file, caption=file.name, width="stretch")

    if st.button("재료 인식 시작", type="primary", width="stretch"):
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


def render_recipe(recipe, index, saveable=False):
    meta = [f"{recipe['time_min']}분" if recipe["time_min"] else None, recipe["difficulty"],
            f"약 {recipe['calories_kcal']}kcal(1인분)" if recipe["calories_kcal"] else None, recipe["cuisine"]]
    with st.container(border=True, key=f"card_recipe_{index}"):
        title_col, button_col = st.columns([5, 1.3], vertical_alignment="center")
        title_col.markdown(f"### {recipe['name']}")
        st.caption(" · ".join(m for m in meta if m))
        if recipe["summary"]:
            st.write(recipe["summary"])
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown("**재료**")
            st.write(", ".join(recipe["ingredients"]) or "-")
            if recipe["missing"]:
                st.markdown(f":orange[더 필요한 재료: {', '.join(recipe['missing'])}]")
        with right:
            st.markdown("**조리 순서**")
            st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(recipe["steps"], start=1)))
        if saveable:
            user = st.session_state["user"]
            saved_names = {r["name"] for r in storage.list_recipes(user["username"])}
            if recipe["name"] in saved_names:
                button_col.button("저장됨", key=f"saved_{index}", disabled=True, width="stretch")
            elif button_col.button("저장", key=f"save_{index}", width="stretch"):
                ingredients = st.session_state["generation"]["ingredients"]
                if storage.save_recipe(user["username"], recipe, ingredients):
                    st.toast(f"'{recipe['name']}'을(를) 나의 레시피에 저장했어요!")
                else:
                    st.toast("이미 같은 이름의 레시피가 저장되어 있어요.")
                st.rerun()


def recipe_conditions():
    """레시피 조건 카드. 고른 재료와 조건, 생성 버튼을 눌렀는지를 돌려준다."""
    options = ingredient_options()
    theme.section_title("2. 레시피 조건")
    if not options:
        st.caption("왼쪽에서 냉장고 사진을 인식하거나, 아래에 재료를 직접 적어 주세요.")
    chosen = st.session_state["chosen_ingredients"]
    chosen = options if chosen is None else [n for n in chosen if n in options]
    if "ingredient_picker" not in st.session_state or st.session_state["ingredient_picker"] != chosen:
        st.session_state["ingredient_picker"] = chosen

    def remember_choice():
        st.session_state["chosen_ingredients"] = st.session_state["ingredient_picker"]

    st.multiselect("쓸 재료 (빼고 싶은 재료는 ×)", options, key="ingredient_picker", on_change=remember_choice)
    st.text_input("재료 직접 추가 (쉼표로 여러 개)", key="extra_input", placeholder="예: 두부, 김치", on_change=add_extra_ingredients)

    c1, c2, c3, c4 = st.columns(4)
    conditions = {
        "cuisine": c1.selectbox("요리 종류", CUISINES),
        "difficulty": c2.selectbox("난이도", DIFFICULTY_LEVELS),
        "max_minutes": c3.selectbox("시간", [15, 30, 45, 60, 90, 120], index=1, format_func=lambda m: f"{m}분 이내"),
        "servings": c4.selectbox("인분", [1, 2, 3, 4, 5, 6], index=1, format_func=lambda n: f"{n}인분"),
    }
    selected = st.session_state["ingredient_picker"]
    clicked = st.button("레시피 생성", key="btn_generate", disabled=not selected, width="stretch")
    if not selected:
        st.caption("재료를 하나 이상 골라야 레시피를 만들 수 있어요.")
    return selected, conditions, clicked


def recipe_panel():
    with st.container(border=True, key="card_conditions"):
        selected, conditions, clicked = recipe_conditions()
    if clicked:
        status = st.empty()

        def on_retry(attempt, wait, error):
            status.info(f"AI 서버가 붐벼서 {wait}초 뒤 다시 시도해요 ({attempt}번째 실패)")

        try:
            with st.spinner("AI 요리사가 레시피를 고민하는 중이에요... (30초~1분 걸릴 수 있어요)"):
                result = generate_recipes(selected, conditions["cuisine"], conditions["difficulty"],
                                          int(conditions["max_minutes"]), int(conditions["servings"]), on_retry=on_retry)
        except Exception as error:
            status.empty()
            show_error(error)
            return
        status.empty()
        st.session_state["recipes"] = result["recipes"]
        st.session_state["generation"] = {**result, "ingredients": list(selected)}

    info = st.session_state["generation"]
    if info:
        if not st.session_state["recipes"]:
            st.warning("레시피를 정리하지 못했어요. 다시 한 번 눌러 주세요. 아래는 AI 원문이에요.")
            with st.expander("AI 원문 응답"):
                st.text(info["raw"])
            return
        theme.section_title(f"추천 레시피 {len(st.session_state['recipes'])}개", with_heart=True)
        st.caption(f"재료: {', '.join(info['ingredients'])} · 모델 {info['model']} · {info['seconds']}초")
        for n, recipe in enumerate(st.session_state["recipes"], start=1):
            render_recipe(recipe, n, saveable=True)


def page_workbench():
    """재료 · 레시피: 왼쪽 사진·재료, 오른쪽 조건·레시피 (시안 A)"""
    left, right = st.columns([5, 7], gap="large")
    with left:
        with st.container(border=True, key="card_photo"):
            recognize_panel()
    with right:
        recipe_panel()


# ----- 3단계: 로그인, 대시보드, 나의 레시피 -----

def login(user):
    st.session_state["user"] = user
    st.session_state["page"] = "재료 · 레시피"


def page_login():
    _, center, _ = st.columns([1, 1.4, 1])
    with center:
        login_card()


def login_card():
    theme.header_logo(width=380, center=True)
    st.write("냉장고 사진으로 재료를 찾고, AI가 추천한 레시피를 모아 보세요.")
    st.info(f"로컬 프로토타입이에요. 테스트 계정: **{storage.DEMO_USERNAME} / {storage.DEMO_PASSWORD}** "
            "(데이터는 이 컴퓨터의 data 폴더에만 저장돼요)")
    if st.button("데모 계정으로 체험하기", type="primary", width="stretch"):
        login(storage.authenticate(storage.DEMO_USERNAME, storage.DEMO_PASSWORD))
        st.rerun()

    tab_login, tab_signup = st.tabs(["로그인", "회원가입"])
    with tab_login:
        with st.form("login_form"):
            username = st.text_input("아이디")
            password = st.text_input("비밀번호", type="password")
            if st.form_submit_button("로그인"):
                try:
                    login(storage.authenticate(username, password))
                    st.rerun()
                except storage.AuthError as error:
                    st.error(str(error))
    with tab_signup:
        with st.form("signup_form"):
            username = st.text_input("아이디 (영문·숫자 3~20자)")
            nickname = st.text_input("닉네임")
            password = st.text_input(f"비밀번호 ({storage.MIN_PASSWORD}자 이상)", type="password")
            confirm = st.text_input("비밀번호 확인", type="password")
            if st.form_submit_button("가입하고 시작하기"):
                try:
                    login(storage.create_user(username, password, nickname, password_confirm=confirm))
                    st.rerun()
                except storage.AuthError as error:
                    st.error(str(error))


def page_dashboard():
    user = st.session_state["user"]
    theme.section_title(f"{user['nickname']} 님의 주방", with_heart=True)
    stats = storage.dashboard_stats(user["username"])
    c1, c2, c3 = st.columns(3)
    c1.metric("저장한 레시피", f"{stats['saved']}개")
    c2.metric("요리한 횟수", f"{stats['cooked']}번")
    c3.metric("인식한 재료(이번 접속)", f"{len(st.session_state['ingredients'])}가지")
    if stats["saved"] == 0:
        st.info("아직 저장한 레시피가 없어요. [재료 · 레시피]에서 사진을 인식하고 마음에 드는 레시피를 저장해 보세요.")
        return
    left, right = st.columns(2)
    with left:
        st.subheader("자주 쓴 재료 TOP 5")
        # 막대 그래프는 이름순으로 정렬돼서 순위가 안 보이므로 번호 목록으로 보여 준다.
        st.markdown("\n".join(f"{n}. **{name}** · 레시피 {count}개" for n, (name, count) in enumerate(stats["top_ingredients"], start=1)))
    with right:
        st.subheader("요리 종류")
        st.bar_chart(stats["cuisines"], horizontal=True)
    st.subheader("최근 저장한 레시피")
    for r in stats["recent"]:
        st.write(f"• **{r['name']}** · {r['saved_at'][:10]} · 요리 {r.get('cooked_count', 0)}번")


def page_my_recipes():
    user = st.session_state["user"]
    theme.section_title("나의 레시피", with_heart=True)
    query = st.text_input("요리명 검색", placeholder="예: 볶음")
    items = storage.list_recipes(user["username"], query)
    if not items:
        st.info("검색 결과가 없어요." if query else "저장한 레시피가 없어요.")
        return
    st.caption(f"{len(items)}개 · 최신순")
    for r in items:
        with st.expander(f"{r['name']} · 요리 {r.get('cooked_count', 0)}번"):
            meta = [f"⏱ {r['time_min']}분" if r.get("time_min") else None, f"난이도 {r.get('difficulty', '-')}", r.get("cuisine"),
                    f"저장 {r['saved_at'][:10]}"]
            st.caption(" · ".join(m for m in meta if m))
            if r.get("summary"):
                st.write(r["summary"])
            st.markdown(f"**재료**: {', '.join(r.get('ingredients', [])) or '-'}")
            if r.get("missing"):
                st.markdown(f"**더 필요한 재료**: {', '.join(r['missing'])}")
            st.markdown("**조리 순서**")
            st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(r.get("steps", []), start=1)))
            st.caption(f"만들 때 고른 재료: {', '.join(r.get('source_ingredients', []))}")
            c1, c2 = st.columns(2)
            if c1.button("🍽 요리했어요", key=f"cook_{r['id']}"):
                count = storage.mark_cooked(user["username"], r["id"])
                st.toast(f"요리 횟수 {count}번!")
                st.rerun()
            confirm_key = f"confirm_delete_{r['id']}"
            if st.session_state.get(confirm_key):
                c2.warning("정말 삭제할까요?")
                if c2.button("삭제", key=f"del_yes_{r['id']}", type="primary"):
                    storage.delete_recipe(user["username"], r["id"])
                    st.session_state.pop(confirm_key, None)
                    st.rerun()
                if c2.button("취소", key=f"del_no_{r['id']}"):
                    st.session_state.pop(confirm_key, None)
                    st.rerun()
            elif c2.button("🗑 삭제", key=f"del_{r['id']}"):
                st.session_state[confirm_key] = True
                st.rerun()


def logout():
    # 다음 사람이 앞 사람의 인식 결과·레시피를 보지 않도록 세션을 비운다.
    for key in list(st.session_state.keys()):
        del st.session_state[key]


PAGES = {
    "대시보드": page_dashboard,
    "재료 · 레시피": page_workbench,
    "나의 레시피": page_my_recipes,
}


def top_bar(user):
    """시안 A의 머리글: 로고 · 가로 메뉴 · 사용자/로그아웃, 그 아래 핑크 체크 띠"""
    logo_col, nav_col, user_col = st.columns([3, 5, 2.2], vertical_alignment="center")
    with logo_col:
        theme.header_logo(width=280)
    with nav_col:
        if st.session_state.get("page") not in PAGES:
            st.session_state["page"] = "재료 · 레시피"
        page = st.radio("메뉴", list(PAGES), key="page", horizontal=True, label_visibility="collapsed")
    with user_col:
        name_col, out_col = st.columns([1.4, 1], vertical_alignment="center")
        name_col.markdown(f"<span style='color:{theme.MUTED};font-size:14px'>{escape(user['nickname'])} 님</span>", unsafe_allow_html=True)
        if out_col.button("로그아웃"):
            logout()
            st.rerun()
    theme.band()
    return page


def main():
    init_state()
    storage.ensure_demo_user()
    theme.apply()
    user = st.session_state["user"]
    if user is None:
        page_login()
        return
    page = top_bar(user)
    PAGES[page]()


main()
