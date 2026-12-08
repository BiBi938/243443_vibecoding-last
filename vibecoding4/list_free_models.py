"""지금 OpenRouter에서 무료로 쓸 수 있는 모델을 찾아 보여 준다. (키 없이 실행됨)

    python list_free_models.py          # 이미지 입력 가능 / 텍스트 전용으로 나눠서 보여 줌
    python list_free_models.py gemma    # 이름에 gemma가 들어간 무료 모델만

무료 모델 목록은 자주 바뀐다. PDF에 나온 모델이 테스트에서 실패하면 여기서 고른 id를 .env의
VISION_MODEL(이미지 입력 가능 목록에서) / TEXT_MODEL(아무 목록에서)에 넣는다.
"""
import sys

import requests

from openrouter_client import MODELS_URL, TIMEOUT_SEC


def is_free(model):
    pricing = model.get("pricing") or {}
    return model.get("id", "").endswith(":free") or (
        str(pricing.get("prompt")) in ("0", "0.0") and str(pricing.get("completion")) in ("0", "0.0")
    )


def main():
    keyword = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    models = requests.get(MODELS_URL, timeout=TIMEOUT_SEC).json().get("data", [])
    free = [m for m in models if is_free(m) and keyword in m.get("id", "").lower()]
    vision = [m for m in free if "image" in (m.get("architecture") or {}).get("input_modalities", [])]
    text = [m for m in free if m not in vision]

    for title, group in (("이미지 입력 가능 (VISION_MODEL 후보)", vision), ("텍스트 전용 (TEXT_MODEL 후보)", text)):
        print(f"\n== {title}: {len(group)}개 ==")
        for m in sorted(group, key=lambda m: m["id"]):
            print(f"  {m['id']:<55} 컨텍스트 {m.get('context_length') or '-':>8}")
    print("\n고른 id를 .env에 넣은 뒤 python test_api.py로 실제로 응답하는지 확인하세요.")


if __name__ == "__main__":
    main()
