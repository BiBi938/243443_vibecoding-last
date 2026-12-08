"""'냉장고를 부탁해'의 AI 기능. 화면(app.py)과 나눠 두어 따로 테스트할 수 있게 한다.

- recognize_ingredients(): 냉장고 사진 → 재료 목록 (VISION_MODEL)
- generate_recipes(): 재료 + 조건 → 레시피 3개 (TEXT_MODEL)
"""
import base64
import io
import json
import re
import time

from PIL import Image, ImageOps

from openrouter_client import chat, get_model

MAX_SIDE_PX = 1280          # 보내기 전에 긴 변을 이만큼으로 줄인다
JPEG_QUALITY = 85
CATEGORIES = ["채소", "과일", "육류", "해산물", "유제품", "달걀", "음료", "양념/소스", "가공식품", "기타"]

INGREDIENT_PROMPT = f"""이 냉장고 사진에서 요리에 쓸 수 있는 식재료를 찾아 줘.
- 사진에 실제로 보이는 것만 적고, 보이지 않는 것은 짐작해서 넣지 마.
- 용기 안이라 무엇인지 알 수 없는 것은 빼.
- 이름은 한국어로 짧게(예: "달걀", "당근", "오렌지 주스").
- 분류(category)는 다음 중 하나: {", ".join(CATEGORIES)}
- 양(quantity)은 보이는 대로 대략(예: "6개", "2개", "1병", "약간").

설명 없이 JSON 배열만 답해. 형식:
[{{"name": "달걀", "quantity": "6개", "category": "달걀"}}]"""


def prepare_image(data: bytes) -> bytes:
    """사진을 EXIF 방향대로 돌리고, 긴 변을 MAX_SIDE_PX 이하로 줄여 JPEG 바이트로 돌려준다."""
    with Image.open(io.BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        img.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=JPEG_QUALITY)
        return out.getvalue()


def strip_reasoning(text: str) -> str:
    """일부 모델이 답 앞에 붙이는 <think>...</think> 추론 내용을 지운다."""
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()


def extract_json(text: str, opener: str = "["):
    """응답 글에서 JSON 배열(또는 객체)만 꺼낸다. 코드 블록이나 앞뒤 설명이 붙어도 된다. 못 찾으면 None."""
    text = strip_reasoning(text)
    candidates = re.findall(r"```(?:json)?\s*(.*?)```", text, flags=re.S) + [text]
    closer = "]" if opener == "[" else "}"
    for chunk in candidates:
        start = chunk.find(opener)
        end = chunk.rfind(closer)
        if start == -1 or end <= start:
            continue
        try:
            return json.loads(chunk[start:end + 1])
        except json.JSONDecodeError:
            continue
    return None


def normalize_ingredients(raw) -> list:
    """모델 응답(JSON 목록 또는 글)을 [{name, quantity, category}] 목록으로 정리한다. 같은 이름은 하나로 합친다."""
    items = []
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, str):
                items.append({"name": entry})
            elif isinstance(entry, dict) and entry.get("name"):
                items.append(entry)
    elif isinstance(raw, str):
        # JSON이 아니면 쉼표·줄바꿈·글머리 기호로 나눠 이름만 쓴다.
        for part in re.split(r"[,\n、]", strip_reasoning(raw)):
            name = re.sub(r"^[\s\-*•\d.)]+", "", part).strip()
            if name and len(name) <= 20:
                items.append({"name": name})

    result, seen = [], set()
    for entry in items:
        name = str(entry.get("name", "")).strip()
        key = name.replace(" ", "")
        if not name or key in seen:
            continue
        seen.add(key)
        category = str(entry.get("category") or "기타").strip()
        result.append({
            "name": name,
            "quantity": str(entry.get("quantity") or "").strip(),
            "category": category if category in CATEGORIES else "기타",
        })
    return result


def recognize_ingredients(image_bytes: bytes, on_retry=None) -> dict:
    """냉장고 사진에서 재료를 인식한다.

    돌려주는 값: {"ingredients": [...], "model": 모델 이름, "seconds": 걸린 시간, "raw": 모델 원문}
    설정 오류는 ConfigError, API 오류는 ApiError로 올라간다(app.py가 안내).
    """
    model = get_model("VISION_MODEL")
    data_url = "data:image/jpeg;base64," + base64.b64encode(prepare_image(image_bytes)).decode("ascii")
    started = time.time()
    answer, _ = chat(model, [{
        "role": "user",
        "content": [
            {"type": "text", "text": INGREDIENT_PROMPT},
            {"type": "image_url", "image_url": {"url": data_url}},
        ],
    }], max_tokens=1500, on_retry=on_retry)
    parsed = extract_json(answer, "[")
    return {
        "ingredients": normalize_ingredients(parsed if parsed is not None else answer),
        "model": model,
        "seconds": round(time.time() - started, 1),
        "raw": answer,
    }


# ----- 2단계: 레시피 생성 -----

CUISINES = ["상관없음", "한식", "양식", "중식", "일식", "간식/디저트"]
DIFFICULTY_LEVELS = ["상관없음", "쉬움", "보통", "어려움"]
RECIPE_COUNT = 3
BASIC_SEASONINGS = "소금, 후추, 설탕, 식용유, 간장, 물"

RECIPE_PROMPT = """너는 집밥 요리사야. 아래 재료로 만들 수 있는 요리 {count}가지를 추천해 줘.

가진 재료: {ingredients}
기본 양념({basics})은 있다고 봐도 돼.
조건: 요리 종류 {cuisine}, 난이도 {difficulty}, 조리 시간 {max_minutes}분 이내, {servings}인분

규칙:
- 가진 재료를 주재료로 써. 가진 재료와 기본 양념이 아닌 재료가 꼭 필요하면 missing에 적어(되도록 적게).
- ingredients에는 양을 함께 적어(예: "달걀 3개").
- steps는 실제로 따라 할 수 있게 순서대로 4~8단계.
- 모두 한국어로.

설명 없이 JSON 배열만 답해. 형식:
[{{"name": "요리명", "summary": "한 줄 소개", "cuisine": "한식", "time_min": 20, "difficulty": "쉬움",
  "calories_kcal": 450, "ingredients": ["달걀 3개"], "missing": [], "steps": ["..."]}}]"""


def _to_int(value, default=None):
    match = re.search(r"\d+", str(value)) if value is not None else None
    return int(match.group()) if match else default


def _to_list(value):
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [v.strip() for v in re.split(r"\n|(?<=\.)\s+(?=\d)", value) if v.strip()]
    return []


def normalize_recipes(raw) -> list:
    """모델이 준 레시피 목록을 정리한다. 빠진 필드는 기본값으로 채우고, 이름이나 조리 순서가 없는 항목은 뺀다."""
    if isinstance(raw, dict):
        raw = raw.get("recipes") or [raw]
    if not isinstance(raw, list):
        return []
    recipes = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        steps = [re.sub(r"^\s*\d+[.)]\s*", "", s) for s in _to_list(entry.get("steps"))]
        if not name or not steps:
            continue
        difficulty = str(entry.get("difficulty") or "").strip()
        cuisine = str(entry.get("cuisine") or "").strip()
        recipes.append({
            "name": name,
            "summary": str(entry.get("summary") or "").strip(),
            "cuisine": cuisine if cuisine in CUISINES[1:] else "기타",
            "time_min": _to_int(entry.get("time_min")),
            "difficulty": difficulty if difficulty in DIFFICULTY_LEVELS[1:] else "보통",
            "calories_kcal": _to_int(entry.get("calories_kcal")),
            "ingredients": _to_list(entry.get("ingredients")),
            "missing": _to_list(entry.get("missing")),
            "steps": steps,
        })
    return recipes


def generate_recipes(ingredients, cuisine="상관없음", difficulty="상관없음", max_minutes=30, servings=2, on_retry=None) -> dict:
    """재료와 조건으로 레시피를 만든다. 해석에 실패하면 한 번 더 요청한다.

    돌려주는 값: {"recipes": [...], "model", "seconds", "raw"} — recipes가 비면 raw로 원문을 보여 준다.
    """
    names = [i["name"] if isinstance(i, dict) else str(i) for i in ingredients]
    names = [n for n in dict.fromkeys(n.strip() for n in names) if n]
    if not names:
        raise ValueError("재료를 하나 이상 골라 주세요.")
    model = get_model("TEXT_MODEL")
    prompt = RECIPE_PROMPT.format(
        count=RECIPE_COUNT, ingredients=", ".join(names), basics=BASIC_SEASONINGS,
        cuisine=cuisine, difficulty=difficulty, max_minutes=max_minutes, servings=servings,
    )
    started = time.time()
    answer = ""
    for _ in range(2):  # 형식이 깨지면 한 번 더
        # 추론 모델은 답 전에 생각하는 데 토큰을 쓰므로 넉넉히 준다.
        answer, _resp = chat(model, [{"role": "user", "content": prompt}], max_tokens=4000, on_retry=on_retry)
        recipes = normalize_recipes(extract_json(answer, "[") or extract_json(answer, "{"))
        if recipes:
            break
    return {"recipes": recipes, "model": model, "seconds": round(time.time() - started, 1), "raw": answer}
