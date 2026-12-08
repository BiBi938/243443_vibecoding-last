# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

인공지능활용실습 11~13번 실습 폴더(교재의 `Study-04`). OpenRouter API로 이미지 인식 모델과 텍스트 생성 모델을 연결해 '냉장고를 부탁해'(냉장고 사진 → 재료 인식 → 레시피 추천)를 만든다.

- 11번(API 설정): API 키를 `.env`로 안전하게 쓰는 설정과 연동 테스트 (완료)
- 12번(API 활용): PRD 3단계(`PRD_step1~3.md`)로 앱 구현 ← 지금 단계. 기준 문서는 PRD이고, 기능을 바꾸면 PRD도 고친다
- 13번(AI 에이전트): 서브에이전트(코드 리뷰어, 최적화, UX 디자이너)로 검토·개선

## Repository layout

- The git root is the parent directory (`../`). Sibling folders (`vibecoding1/`, `vibecoding2/`, `vibecoding3/`) are independent exercises; don't read or change them unless asked.
- Commit messages are short one-line Korean summaries.

## 화면 디자인 규칙

- 디자인 시안: 캔버스 'A. 2단 작업대 · 핑크 체크'. 상단 로고·가로 메뉴, 재료·레시피 화면은 왼쪽(사진·재료) / 오른쪽(조건·레시피) 2단.
- 색은 `theme.py` 상수와 `.streamlit/config.toml`을 함께 바꾼다. 주황 버튼 위 글씨는 어둡게(흰 글씨는 대비 부족).
- 체크무늬는 화면 전체에 깔지 않는다. 몇 군데에만 쓰고 `fade-blob`/`fade-down`으로 가장자리를 흐리게 한다.
- 카드처럼 흰 바탕이 필요한 컨테이너는 `st.container(border=True, key="card_...")`로 만든다(CSS가 key로 찾음).
- 캐릭터 그림은 Claude가 만들거나 가공하지 않는다. 사용자가 `assets/character.png`로 직접 넣고 관리한다. 화면 캡처에는 넣지 않는다.

## API 키 규칙 (항상 지킴)

- 키는 `.env`의 `OPENROUTER_API_KEY`에만 둔다. 코드, 로그, 커밋, 문서에 키 값을 쓰지 않는다. 화면에 보여 줄 때는 `openrouter_client.mask()`로 가린다.
- `.env`는 `.gitignore`로 막혀 있다. 커밋 전에 `git status`에 `.env`가 보이면 멈춘다.
- 새 설정값이 필요하면 `.env.example`에 빈 값으로 추가한다.
- 모델 이름도 코드에 박지 않고 `.env`의 `VISION_MODEL`, `TEXT_MODEL`에서 읽는다. 무료 모델 목록은 자주 바뀐다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `openrouter_client.py` | `.env` 읽기, 키·모델 확인, `chat()` 요청, 이미지를 data URL로 변환 |
| `list_free_models.py` | 지금 쓸 수 있는 무료 모델 목록 (이미지 입력 가능 / 텍스트 전용) |
| `test_api.py` | 두 모델에 실제 요청을 보내 연동 확인 |
| `api_test_image.png` | 이미지 테스트용 그림 (빨간 원, 파란 사각형) |
| `app.py` | Streamlit 화면 (`streamlit run app.py`) |
| `fridge_ai.py` | AI 기능: 사진 줄이기, 재료 인식, 응답에서 JSON 꺼내기 |
| `theme.py` | 화면 테마(시안 A): CSS, 3겹 외곽선 로고 SVG, 핑크·주황 체크, 하트, 캐릭터 자리 |
| `.streamlit/config.toml` | Streamlit 기본 색(핑크·하양), 업로드 10MB 제한 |
| `assets/character.png` | 오른쪽 아래 캐릭터 그림. 사용자가 직접 넣고 직접 커밋함. 없으면 안 보임 |
| `storage.py` | 3단계 로컬 저장소: 사용자(PBKDF2 해시)·레시피를 `data/*.json`에 저장, 대시보드 통계 |
| `screenshots/` | README용 화면 캡처 |
| `tests/` | API 없이 도는 단위 테스트 (`python -m unittest discover tests`) |
| `data/` | 3단계 사용자·레시피 데이터. git에 올리지 않음. 지우면 초기화(데모 계정은 다시 생김) |
| `입력예제/` | 교재 예제 사진(`냉장고.jpg`). 교재 저장소 것이라 git에 올리지 않음 |

## 실행 (Windows, 이 폴더에서)

```
pip install -r requirements.txt
copy .env.example .env          # 그다음 .env를 열어 키를 넣음
python list_free_models.py      # 무료 모델 확인 (키 필요 없음)
python test_api.py              # 연동 테스트
streamlit run app.py            # 앱 실행 → 브라우저에서 http://localhost:8501
```

테스트가 404(No endpoints)로 실패하면 그 무료 모델이 내려간 것이다. `list_free_models.py`에서 고른 id로 `.env`를 바꾼다. 429(요청 한도·서버 혼잡)와 5xx는 `chat()`이 5초, 15초 기다렸다가 두 번 더 보낸다. 그래도 실패하면 다른 무료 모델로 바꾼다.
