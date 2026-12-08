"""'냉장고를 부탁해' 화면 테마: 핑크·하양·주황 체크, 하트, 3겹 외곽선 로고, 캐릭터 자리.

디자인 시안(A. 2단 작업대 · 핑크 체크)을 Streamlit에 옮긴 것이다. 색을 바꿀 때는 아래 상수와
.streamlit/config.toml의 [theme]을 함께 고친다.
"""
import base64
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
CHARACTER_FILE = BASE_DIR / "assets" / "character.png"   # 사용자가 직접 넣는 캐릭터 그림(배경 없는 PNG)

PINK = "#D6336C"        # 주요 버튼
PINK_DARK = "#9C1F4E"
PINK_TINT = "#FDE7EF"
ORANGE = "#F28A3C"      # 레시피 생성 버튼 (글씨는 어둡게: 흰 글씨는 대비 부족)
INK = "#3A2A30"
MUTED = "#6E5A62"
LINE = "#F1D3DE"
HEART = "#F06A9B"
HEART_LIGHT = "#F9B9CF"

# 하트: 하이라이트 없는 단색, 아래 끝이 휘어진 모양 (viewBox 0 0 24 24)
HEART_PATH = ("M12.2 19.2C9.6 17 3 13.2 3 8.9 3 6.4 4.9 4.6 7.2 4.6c1.8 0 3.4 1.1 4.8 3 1.4-1.9 3-3 4.8-3 "
              "2.3 0 4.2 1.8 4.2 4.3 0 4.1-4.6 7.4-7.4 9.9-.7.7-.8 1.6 0 2.4-1.2-.2-1.6-1-1.4-2Z")

# 로고: 안쪽부터 주황 글씨(+흐린 흰 점 하이라이트) → 흰 외곽선 → 노란 외곽선 → 얇은 검정 외곽선. 글꼴 Jua
LOGO_SVG = '<svg width="{w}" height="{h}" viewBox="0 0 380 80" role="img" aria-label="냉장고를 부탁해" style="display:block"> <defs><radialGradient id="logo-glow"><stop offset="0" stop-color="#FFFFFF" stop-opacity="1"/><stop offset=".35" stop-color="#FFFFFF" stop-opacity=".85"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></radialGradient></defs> <text x="46 92 138 184 207 242 288 334" y="54" text-anchor="middle" font-family="Jua, sans-serif" font-size="46" fill="#2B1B1E" stroke="#2B1B1E" stroke-width="22" stroke-linejoin="round" stroke-linecap="round">냉장고를 부탁해</text> <text x="46 92 138 184 207 242 288 334" y="54" text-anchor="middle" font-family="Jua, sans-serif" font-size="46" fill="#FFD43B" stroke="#FFD43B" stroke-width="18" stroke-linejoin="round" stroke-linecap="round">냉장고를 부탁해</text> <text x="46 92 138 184 207 242 288 334" y="54" text-anchor="middle" font-family="Jua, sans-serif" font-size="46" fill="#FFFFFF" stroke="#FFFFFF" stroke-width="9" stroke-linejoin="round" stroke-linecap="round">냉장고를 부탁해</text> <text x="46 92 138 184 207 242 288 334" y="54" text-anchor="middle" font-family="Jua, sans-serif" font-size="46" fill="#F5531C">냉장고를 부탁해</text> <circle cx="33.0" cy="34.5" r="2.21" fill="url(#logo-glow)"/> <circle cx="85.0" cy="22.5" r="2.21" fill="url(#logo-glow)"/> <circle cx="132.0" cy="23.0" r="2.21" fill="url(#logo-glow)"/> <circle cx="172.0" cy="26.0" r="1.78" fill="url(#logo-glow)"/> <circle cx="231.5" cy="26.5" r="2.21" fill="url(#logo-glow)"/> <circle cx="274.0" cy="22.0" r="2.21" fill="url(#logo-glow)"/> <circle cx="325.0" cy="23.5" r="2.21" fill="url(#logo-glow)"/> </svg>'

# 체크무늬 두 가지 + 가장자리를 흐리게 하는 마스크
CSS = f"""
@import url('https://fonts.googleapis.com/css2?family=Jua&family=Noto+Sans+KR:wght@400;500;700&display=swap');
html, body, .stApp, .stMarkdown, label, button, input, textarea {{ font-family: 'Noto Sans KR', sans-serif; }}
h1, h2, h3, h4 {{ font-family: 'Noto Sans KR', sans-serif !important; color: {INK}; letter-spacing: -0.2px; }}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; }}
/* 화면 폭의 94%까지 쓰되 아주 넓은 모니터에서는 1680px에서 멈춤. 양옆 여백은 화면 폭에 비례 */
.block-container {{ position: relative; z-index: 0; padding: 1.2rem clamp(16px, 3vw, 56px) 240px; max-width: min(1680px, 94vw); }}

.ck-pink {{ background-color: #fff; background-image: linear-gradient(90deg, rgba(236,112,156,.30) 50%, transparent 50%), linear-gradient(rgba(236,112,156,.30) 50%, transparent 50%); background-size: 22px 22px; }}
.ck-orange {{ background-color: #fff; background-image: linear-gradient(90deg, rgba(244,140,62,.28) 50%, transparent 50%), linear-gradient(rgba(244,140,62,.28) 50%, transparent 50%); background-size: 18px 18px; }}
.fade-down {{ -webkit-mask-image: linear-gradient(#000, transparent); mask-image: linear-gradient(#000, transparent); }}
.fade-blob {{ -webkit-mask-image: radial-gradient(closest-side, #000 25%, transparent 100%); mask-image: radial-gradient(closest-side, #000 25%, transparent 100%); }}
.deco {{ position: fixed; pointer-events: none; z-index: -1; }}
.band {{ height: 34px; width: 100vw; margin: 0 0 8px calc(50% - 50vw); }}

/* 카드: key가 card_로 시작하는 테두리 컨테이너 (흰 바탕이라 뒤 체크무늬가 비치지 않음) */
[class*="st-key-card_"] {{ background: #FFFFFF; border-color: {LINE} !important; border-radius: 18px !important; box-shadow: 0 6px 24px rgba(214,51,108,.08); }}
[data-testid="stExpander"] details {{ background: #FFFFFF; border: 1px solid {LINE}; border-radius: 14px; }}
[data-testid="stFileUploaderDropzone"] {{ background: #FFF4F7; border: 2px dashed #EFB3C8; border-radius: 14px; }}

/* 상단 메뉴: 가로 라디오를 알약 모양으로 */
.st-key-page div[role="radiogroup"] {{ gap: 4px; flex-wrap: wrap; }}
.st-key-page [data-testid="stRadioOption"] {{ padding: 8px 16px; border-radius: 999px; margin: 0; cursor: pointer; }}
.st-key-page [data-testid="stRadioOption"] > div > div:not([data-testid]) {{ display: none; }}  /* 동그라미 숨김 */
.st-key-page [data-testid="stRadioOption"]:hover {{ background: #FFF0F5; }}
.st-key-page [data-testid="stRadioOption"]:has(input:checked) {{ background: {PINK_TINT}; }}
.st-key-page [data-testid="stRadioOption"]:has(input:checked) p {{ color: {PINK_DARK}; font-weight: 700; }}

/* 버튼 */
.stButton > button, .stFormSubmitButton > button {{ border-radius: 12px; min-height: 44px; font-weight: 700; }}
.st-key-btn_generate button {{ background: {ORANGE}; border-color: {ORANGE}; color: #2A1405; }}
[class*="st-key-save_"] button {{ border: 1.5px solid {PINK}; color: #C2255C; background: #FFFFFF; }}
.st-key-btn_generate button:hover {{ background: #E57A2A; border-color: #E57A2A; color: #2A1405; }}

/* 재료 칩 */
.chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 6px; }}
.chip {{ padding: 6px 12px; border-radius: 999px; font-size: 14px; background: #FFFFFF; color: {MUTED}; border: 1px solid #EAD9DF; }}
.chip.c-veg {{ background: {PINK_TINT}; color: {PINK_DARK}; border-color: {PINK_TINT}; }}
.chip.c-fruit {{ background: #FFF4E8; color: #8A3E0A; border-color: #F8D2B4; }}
.chip.c-egg, .chip.c-meat, .chip.c-sea, .chip.c-dairy {{ background: #FFEBDD; color: #8A3E0A; border-color: #FFEBDD; }}
.sec-title {{ display: flex; align-items: center; gap: 6px; font-size: 20px; font-weight: 700; color: {INK}; margin: 0 0 4px; }}

.character {{ position: fixed; right: 16px; bottom: 8px; width: 190px; z-index: 2; pointer-events: none; filter: drop-shadow(0 6px 10px rgba(214,51,108,.18)); }}
@media (max-width: 900px) {{ .character {{ width: 120px; opacity: .9; }} .deco.hide-sm {{ display: none; }} }}
"""

CATEGORY_CLASS = {"채소": "c-veg", "과일": "c-fruit", "달걀": "c-egg", "육류": "c-meat", "해산물": "c-sea", "유제품": "c-dairy"}


def heart(size, color=HEART, style=""):
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" aria-hidden="true" style="{style}">'
            f'<path d="{HEART_PATH}" fill="{color}"/></svg>')


def logo(width=300):
    return LOGO_SVG.format(w=width, h=round(width * 80 / 380))


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def apply():
    """모든 화면 맨 앞에서 한 번 부른다: CSS, 배경 체크·하트, 캐릭터."""
    html(f"<style>{CSS}</style>")
    decor = [
        '<div class="deco ck-pink fade-blob hide-sm" style="right:-120px;top:120px;width:420px;height:420px"></div>',
        '<div class="deco ck-orange fade-blob hide-sm" style="left:-90px;bottom:-40px;width:380px;height:380px"></div>',
        f'<div class="deco hide-sm" style="left:26px;top:170px;transform:rotate(-16deg)">{heart(34, HEART_LIGHT)}</div>',
        f'<div class="deco hide-sm" style="left:62px;top:225px;transform:rotate(10deg)">{heart(20)}</div>',
        f'<div class="deco hide-sm" style="right:46px;top:470px;transform:rotate(18deg)">{heart(28)}</div>',
        f'<div class="deco" style="left:42%;bottom:24px;transform:rotate(-8deg)">{heart(16, HEART_LIGHT)}</div>',
    ]
    html("".join(decor))
    if CHARACTER_FILE.exists():
        data = base64.b64encode(CHARACTER_FILE.read_bytes()).decode("ascii")
        html(f'<img class="character" src="data:image/png;base64,{data}" alt="">')


def header_logo(width=300, center=False):
    """로고 + 옆 하트 두 개. center=True면 가운데 정렬(로그인 화면)."""
    markup = (f'<div style="position:relative;display:inline-block;padding-right:22px">{logo(width)}'
              f'<span style="position:absolute;right:0;top:-4px;transform:rotate(14deg)">{heart(22)}</span>'
              f'<span style="position:absolute;right:8px;bottom:-2px;transform:rotate(-12deg)">{heart(13, HEART_LIGHT)}</span></div>')
    if center:
        markup = f'<div style="display:flex;justify-content:center;margin:24px 0 8px">{markup}</div>'
    html(markup)


def band():
    """머리글 아래 식탁보 끝자락 같은 핑크 체크 띠 (아래로 흐려짐)"""
    html('<div class="ck-pink fade-down band" aria-hidden="true"></div>')


def section_title(text, with_heart=False):
    from html import escape
    html(f'<div class="sec-title">{escape(text)}{heart(18) if with_heart else ""}</div>')


def chips(items):
    """재료 목록을 분류별 색 칩으로"""
    from html import escape
    spans = "".join(
        f'<span class="chip {CATEGORY_CLASS.get(i["category"], "")}">{escape(i["name"])}'
        f'{" " + escape(i["quantity"]) if i["quantity"] else ""}</span>' for i in items)
    html(f'<div class="chips">{spans}</div>')
