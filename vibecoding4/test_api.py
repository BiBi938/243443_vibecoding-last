"""API 연동 테스트: .env의 키로 이미지 인식 모델과 텍스트 생성 모델에 실제 요청을 보낸다.

    python test_api.py                  # api_test_image.png(빨간 원, 파란 사각형)로 이미지 테스트
    python test_api.py 냉장고.jpg        # 다른 이미지로 테스트

성공하면 OpenRouter 사이트 → 프로필 → Activity에서 두 모델을 쓴 기록을 확인할 수 있다.
"""
import sys
import time

from openrouter_client import BASE_DIR, ApiError, ConfigError, chat, get_api_key, get_model, image_to_data_url, mask


def run(label, model, messages):
    print(f"\n[{label}] 모델: {model}")
    started = time.time()
    try:
        answer, data = chat(model, messages, on_retry=lambda n, wait, err: print(f"  {n}번째 시도 실패({err}) → {wait}초 뒤 다시 시도"))
    except ApiError as error:
        print(f"  실패: {error}")
        if "404" in str(error) or "No endpoints" in str(error):
            print("  → 이 무료 모델은 지금 제공되지 않습니다. python list_free_models.py로 다른 모델을 찾아 .env를 바꿔 주세요.")
        elif "429" in str(error):
            print("  → 요청 한도(분당/하루)에 걸렸습니다. 잠시 뒤 다시 실행하거나 다른 무료 모델로 바꿔 주세요.")
        elif "401" in str(error):
            print("  → 키가 잘못됐거나 만료됐습니다. .env의 OPENROUTER_API_KEY를 확인해 주세요.")
        return False
    usage = data.get("usage") or {}
    print(f"  성공 ({time.time() - started:.1f}초, 토큰 입력 {usage.get('prompt_tokens', '-')} / 출력 {usage.get('completion_tokens', '-')})")
    print(f"  응답: {answer}")
    return True


def main():
    try:
        key = get_api_key()
        vision_model = get_model("VISION_MODEL")
        text_model = get_model("TEXT_MODEL")
    except ConfigError as error:
        print(f"설정 오류: {error}")
        return 1
    print(f"키 확인: {mask(key)} (.env: {BASE_DIR / '.env'})")

    image_path = sys.argv[1] if len(sys.argv) > 1 else BASE_DIR / "api_test_image.png"
    vision_ok = run("1. 이미지 인식", vision_model, [{
        "role": "user",
        "content": [
            {"type": "text", "text": "이 이미지에 보이는 물체를 한국어로 짧게 나열해 줘. 색과 모양도 함께."},
            {"type": "image_url", "image_url": {"url": image_to_data_url(image_path)}},
        ],
    }])
    text_ok = run("2. 텍스트 생성", text_model, [{
        "role": "user",
        "content": "달걀, 대파, 밥으로 만들 수 있는 요리 이름 하나와 조리 순서를 3줄로 알려 줘.",
    }])

    print("\n== 결과 ==")
    print(f"  이미지 인식: {'성공' if vision_ok else '실패'}")
    print(f"  텍스트 생성: {'성공' if text_ok else '실패'}")
    return 0 if vision_ok and text_ok else 1


if __name__ == "__main__":
    sys.exit(main())
