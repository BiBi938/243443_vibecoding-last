# 냉장고를 부탁해 (vibecoding4)

냉장고 사진을 올리면 AI가 식재료를 찾아 주고, 그 재료로 만들 수 있는 레시피를 추천해 주는 Streamlit 웹 앱입니다. 이미지 인식 모델과 텍스트 생성 모델을 OpenRouter API로 연결했고, 로그인하면 마음에 드는 레시피를 저장해 모아 볼 수 있습니다.

## 강의와의 관계

| 강의 (PDF) | 이 폴더에서 한 일 |
| --- | --- |
| 11 API 설정 | OpenRouter API 키 발급, 키를 `.env`에 두고 `.gitignore`로 보호, 이미지·텍스트 모델 연동 테스트(`test_api.py`) |
| 12 API 활용 | 단계별 PRD(`PRD_step1~3.md`) 작성 후 1단계 재료 인식 → 2단계 레시피 생성 → 3단계 로그인·레시피 저장 순서로 구현 |
| (추가) 화면 디자인 | 배치 시안 3개 중 'A. 2단 작업대'를 골라 핑크·하양·주황 체크 테마, 3겹 외곽선 로고, 하트 장식 적용 |
| 13 AI 에이전트 (예정) | 코드 리뷰어 · 최적화 · UX 디자이너 서브에이전트로 이 앱을 검토·개선 |

교재의 `Study-04` 폴더에 해당합니다.

> 교재에서 쓴 무료 모델(`google/gemma-3-27b-it:free`, `deepseek/deepseek-chat-v3.1:free`)은 2026년 12월 기준 무료 제공이 끝나서, 이미지는 `nvidia/nemotron-3.5-super-vl:free`, 텍스트는 `nvidia/nemotron-3-ultra-550b-a55b:free`로 바꿨습니다.

## 화면

| 로그인 | 재료 · 레시피 |
| --- | --- |
| ![로그인](screenshots/01-login.jpg) | ![재료와 레시피](screenshots/02-workbench.jpg) |
| **대시보드** | |
| ![대시보드](screenshots/03-dashboard.jpg) | |

## 실행 (Windows, 이 폴더에서)

```
pip install -r requirements.txt
copy .env.example .env          # .env를 열어 OPENROUTER_API_KEY=발급받은키 입력
python list_free_models.py      # 지금 쓸 수 있는 무료 모델 확인 (키 필요 없음)
python test_api.py              # 두 모델 연동 테스트
streamlit run app.py            # 앱 실행 → http://localhost:8501
```

앱에서 **데모 계정으로 체험하기**(demo / demo1234)를 누르고, 냉장고 사진을 올려 [재료 인식 시작] → [레시피 생성] → [저장] 순서로 씁니다. 단위 테스트는 API 없이 `python -m unittest discover tests`로 돌립니다.

## 기능

- **1단계 재료 인식:** 사진을 1280px 이하 JPEG로 줄여 이미지 모델에 보내고, 재료를 이름 · 양 · 분류(채소, 과일, 달걀 …)로 받아 색 칩으로 보여 줌
- **2단계 레시피 생성:** 인식한 재료를 빼거나 직접 추가하고, 요리 종류 · 난이도 · 시간 · 인분을 골라 레시피 3개를 받음. 레시피마다 재료, 더 필요한 재료, 조리 순서, 예상 시간, 열량
- **3단계 저장:** 로그인 · 회원가입 · 데모 계정. 레시피 저장, 나의 레시피(검색, 요리했어요, 삭제), 대시보드(저장 수, 요리 횟수, 자주 쓴 재료 TOP 5)

## 작동 방식

```
냉장고 사진 ─▶ fridge_ai.recognize_ingredients() ─▶ chat(VISION_MODEL) ─▶ 재료 JSON
재료 + 조건  ─▶ fridge_ai.generate_recipes()      ─▶ chat(TEXT_MODEL)   ─▶ 레시피 JSON 3개
저장 버튼    ─▶ storage.save_recipe()              ─▶ data/recipes.json
```

| 파일 | 역할 |
| --- | --- |
| `PRD_step1~3.md` | 단계별 요구사항과 완료 기준 |
| `app.py` | Streamlit 화면: 로그인, 상단 메뉴, 재료 · 레시피(2단), 대시보드, 나의 레시피 |
| `fridge_ai.py` | 사진 줄이기, 프롬프트, 모델 응답에서 JSON만 꺼내기, 빠진 필드 채우기, 형식이 깨지면 한 번 더 요청 |
| `openrouter_client.py` | `.env`에서 키와 모델 이름 읽기, OpenRouter 요청. 429(서버 혼잡)·5xx는 5초, 15초 뒤 자동 재시도 |
| `storage.py` | 사용자(비밀번호는 PBKDF2 해시)와 레시피를 `data/*.json`에 저장, 대시보드 통계 |
| `theme.py`, `.streamlit/config.toml` | 화면 테마: 색, 로고 SVG, 체크무늬, 하트, 오른쪽 아래 캐릭터 자리(`assets/character.png`) |
| `test_api.py`, `list_free_models.py` | 11장 연동 테스트, 무료 모델 목록 |
| `tests/` | 응답 해석 · 저장소 단위 테스트 16개 |

- API 키와 모델 이름은 코드에 쓰지 않고 `.env`에서 읽습니다. `.env`와 `data/`(사용자 데이터)는 GitHub에 올리지 않습니다.
- 로그인과 저장은 이 컴퓨터 안에서만 동작하는 프로토타입입니다.
