"""OpenRouter API 공통 코드: .env에서 키와 모델 이름을 읽고, 채팅 요청을 보낸다.

키는 코드에 쓰지 않고 항상 .env(OPENROUTER_API_KEY)에서 읽는다.
"""
import base64
import mimetypes
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODELS_URL = "https://openrouter.ai/api/v1/models"
TIMEOUT_SEC = 60
# 무료 모델은 서버가 붐비면 429를 자주 낸다. 이만큼 기다렸다가 다시 보낸다(초). 길이 = 재시도 횟수
RETRY_WAITS_SEC = (5, 15)

# .env는 이 파일과 같은 폴더(vibecoding4)에서 찾는다. 터미널을 어디서 열었는지와 상관없다.
load_dotenv(BASE_DIR / ".env")


class ConfigError(Exception):
    """.env 설정이 빠졌거나 잘못됐을 때"""


class ApiError(Exception):
    """OpenRouter가 오류를 돌려줬을 때. retryable이면 잠시 뒤 다시 보내 볼 만한 오류(429, 5xx)"""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status
        self.retryable = status == 429 or (status is not None and status >= 500)


def get_api_key():
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise ConfigError(
            f"OPENROUTER_API_KEY가 없습니다. {BASE_DIR / '.env'} 파일에 "
            "'OPENROUTER_API_KEY=발급받은키' 한 줄을 넣어 주세요. (.env.example 참고)"
        )
    if not key.startswith("sk-or-"):
        raise ConfigError("OPENROUTER_API_KEY가 'sk-or-'로 시작하지 않습니다. 키를 정확히 복사했는지 확인해 주세요.")
    return key


def get_model(name):
    """name: 'VISION_MODEL' 또는 'TEXT_MODEL'"""
    model = os.getenv(name, "").strip()
    if not model:
        raise ConfigError(f"{name}이 .env에 없습니다. python list_free_models.py로 모델을 찾아 넣어 주세요.")
    return model


def mask(key):
    """화면에 키를 보여 줄 때는 앞뒤 몇 글자만"""
    return f"{key[:8]}...{key[-4:]}" if len(key) > 12 else "****"


def image_to_data_url(path):
    """로컬 이미지 파일을 API에 보낼 수 있는 data URL(base64)로 바꾼다."""
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def chat(model, messages, max_tokens=500, on_retry=None):
    """OpenRouter에 채팅 요청을 보내고 (답변 텍스트, 전체 응답 JSON)을 돌려준다.

    429(요청 한도·서버 혼잡)나 5xx면 RETRY_WAITS_SEC만큼 기다렸다가 다시 보낸다.
    on_retry(시도 번호, 대기 초, 오류)를 넘기면 재시도할 때마다 불린다(화면 안내용).
    """
    for attempt, wait in enumerate((*RETRY_WAITS_SEC, None), start=1):
        try:
            return _chat_once(model, messages, max_tokens)
        except ApiError as error:
            if wait is None or not error.retryable:
                raise
            if on_retry:
                on_retry(attempt, wait, error)
            time.sleep(wait)


def _chat_once(model, messages, max_tokens):
    response = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {get_api_key()}",
            "Content-Type": "application/json",
            "X-Title": "vibecoding4",
        },
        json={"model": model, "messages": messages, "max_tokens": max_tokens},
        timeout=TIMEOUT_SEC,
    )
    try:
        data = response.json()
    except ValueError:
        raise ApiError(f"HTTP {response.status_code}: JSON이 아닌 응답 ({response.text[:200]})", response.status_code)
    if response.status_code != 200 or "error" in data:
        error = data.get("error", {})
        message = error.get("message", response.text[:200]) if isinstance(error, dict) else str(error)
        # 200인데 본문에 error가 든 경우(프로바이더 오류)는 error.code를 상태로 본다.
        code = error.get("code") if isinstance(error, dict) and isinstance(error.get("code"), int) else response.status_code
        raise ApiError(f"HTTP {code}: {message}", code)
    choices = data.get("choices") or []
    if not choices:
        raise ApiError("응답에 choices가 없습니다.")
    return (choices[0].get("message", {}).get("content") or "").strip(), data
