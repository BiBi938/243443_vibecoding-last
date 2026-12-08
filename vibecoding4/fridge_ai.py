"""'냉장고를 부탁해'의 AI 기능. 화면(app.py)과 나눠 두어 따로 테스트할 수 있게 한다.

- recognize_ingredients(): 냉장고 사진 → 재료 목록 (VISION_MODEL)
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
