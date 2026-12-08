"""3단계 프로토타입용 로컬 저장소: 사용자와 저장한 레시피를 data/ 폴더의 JSON 파일에 둔다.

실제 서비스용이 아니다. 이 컴퓨터 안에서만 보이고, data/는 git에 올리지 않는다.
비밀번호는 원문 대신 PBKDF2-SHA256(salt 포함) 해시로 저장한다.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
USERS_FILE = "users.json"
RECIPES_FILE = "recipes.json"
PBKDF2_ROUNDS = 200_000

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo1234"
DEMO_NICKNAME = "데모 요리사"

USERNAME_RE = re.compile(r"^[A-Za-z0-9]{3,20}$")
MIN_PASSWORD = 6


class AuthError(Exception):
    """로그인·회원가입 실패 (화면에 그대로 보여 줄 한국어 메시지)"""


def _path(name):
    return DATA_DIR / name


def _load(name):
    path = _path(name)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        # 파일이 깨졌으면 지우지 않고 옆에 남겨 두고 빈 데이터로 시작한다.
        path.replace(path.with_suffix(f".broken-{datetime.now():%Y%m%d%H%M%S}.json"))
        return {}


def _save(name, data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _path(name).with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, _path(name))  # 쓰다 멈춰도 원래 파일이 깨지지 않게 바꿔치기


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS).hex()


# ----- 사용자 -----

def create_user(username, password, nickname, password_confirm=None):
    username = (username or "").strip()
    nickname = (nickname or "").strip() or username
    if not USERNAME_RE.match(username):
        raise AuthError("아이디는 영문과 숫자로 3~20자여야 해요.")
    if len(password or "") < MIN_PASSWORD:
        raise AuthError(f"비밀번호는 {MIN_PASSWORD}자 이상이어야 해요.")
    if password_confirm is not None and password != password_confirm:
        raise AuthError("비밀번호 확인이 맞지 않아요.")
    users = _load(USERS_FILE)
    if username.lower() in (u.lower() for u in users):
        raise AuthError("이미 있는 아이디예요.")
    salt = secrets.token_hex(16)
    users[username] = {"nickname": nickname[:20], "salt": salt, "hash": _hash(password, salt), "created_at": _now()}
    _save(USERS_FILE, users)
    return public_user(username, users[username])


def public_user(username, record):
    return {"username": username, "nickname": record["nickname"]}


def authenticate(username, password):
    users = _load(USERS_FILE)
    record = users.get((username or "").strip())
    if not record or not hmac.compare_digest(record["hash"], _hash(password or "", record["salt"])):
        raise AuthError("아이디 또는 비밀번호가 맞지 않아요.")
    return public_user(username.strip(), record)


def ensure_demo_user():
    """처음 실행할 때 데모 계정을 만들어 둔다."""
    if DEMO_USERNAME not in _load(USERS_FILE):
        create_user(DEMO_USERNAME, DEMO_PASSWORD, DEMO_NICKNAME)


# ----- 레시피 -----

def list_recipes(username, query=""):
    """이 사용자가 저장한 레시피, 최신순. query가 있으면 요리명에 들어간 것만."""
    # 파일에는 저장한 순서대로 쌓이므로, 같은 초에 저장해도 나중 것이 앞에 오도록 순서를 함께 본다.
    items = list(enumerate(_load(RECIPES_FILE).get(username, [])))
    query = (query or "").strip().lower()
    if query:
        items = [(i, r) for i, r in items if query in r["name"].lower()]
    return [r for _, r in sorted(items, key=lambda pair: (pair[1]["saved_at"], pair[0]), reverse=True)]


def save_recipe(username, recipe, source_ingredients):
    """레시피를 저장한다. 같은 요리명이 이미 있으면 저장하지 않고 False를 돌려준다."""
    data = _load(RECIPES_FILE)
    items = data.setdefault(username, [])
    if any(r["name"].strip() == recipe["name"].strip() for r in items):
        return False
    items.append({
        **recipe,
        "id": uuid.uuid4().hex,
        "source_ingredients": list(source_ingredients),
        "saved_at": _now(),
        "cooked_count": 0,
    })
    _save(RECIPES_FILE, data)
    return True


def _update(username, recipe_id, change):
    data = _load(RECIPES_FILE)
    items = data.get(username, [])
    for i, r in enumerate(items):
        if r["id"] == recipe_id:
            result = change(items, i)
            _save(RECIPES_FILE, data)
            return result
    return None


def mark_cooked(username, recipe_id):
    def change(items, i):
        items[i]["cooked_count"] = items[i].get("cooked_count", 0) + 1
        items[i]["last_cooked_at"] = _now()
        return items[i]["cooked_count"]
    return _update(username, recipe_id, change)


def delete_recipe(username, recipe_id):
    return _update(username, recipe_id, lambda items, i: items.pop(i)) is not None


def ingredient_name(text):
    """'달걀 3개', '당근(중) 1/2개' 같은 재료 줄에서 이름만 꺼낸다."""
    text = re.sub(r"\(.*?\)", "", str(text))
    words = text.split()
    name_words = []
    for w in words:
        if re.match(r"^[\d/.~약적]", w) or re.search(r"\d", w):
            break
        name_words.append(w)
    return " ".join(name_words).strip() or text.strip()


def dashboard_stats(username):
    items = list_recipes(username)
    counter = Counter()
    for r in items:
        # 저장할 때 쓴 재료(사용자가 고른 재료)를 기준으로 센다. 없으면 레시피 재료 줄에서 이름만.
        names = r.get("source_ingredients") or [ingredient_name(x) for x in r.get("ingredients", [])]
        counter.update(list(dict.fromkeys(n for n in names if n)))  # 한 레시피 안 중복은 한 번만, 순서는 유지
    cuisines = Counter(r.get("cuisine") or "기타" for r in items)
    return {
        "saved": len(items),
        "cooked": sum(r.get("cooked_count", 0) for r in items),
        "recent": items[:3],
        "top_ingredients": counter.most_common(5),
        "cuisines": dict(cuisines.most_common()),
    }
