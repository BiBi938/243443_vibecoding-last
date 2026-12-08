---
description: results/ 폴더의 플레이 기록을 모아 플레이어 점수를 집계하고 리더보드(reports/leaderboard.md)를 갱신한다
argument-hint: "[TOP 개수, 비우면 10]"
---

학생들이 프로필 화면의 EXPORT RECORDS로 내보낸 기록 파일을 모아 점수를 집계하고 리더보드를 갱신한다.

## 입력

TOP 개수: $ARGUMENTS

- 비어 있거나 `$ARGUMENTS`가 글자 그대로 남아 있으면 10으로 한다.
- 1~50 사이 정수가 아니면 집계하지 말고 쓸 수 있는 값을 알려 준 뒤 멈춘다.

## 1. 기록 파일 확인

- `results/` 폴더의 `*.json`을 읽는다. 폴더가 없거나 비어 있으면 멈추고, 앱 프로필 화면에서 EXPORT RECORDS로 파일을 받아 `results/`에 넣으라고 안내한다.
- `reports/leaderboard.json`이 이미 있으면 집계 전에 읽어 두고, 보고할 때 순위 변화를 비교하는 데 쓴다.
- 실습용 샘플이 필요하면 `node tools/make-sample-results.js`로 만들 수 있다고 안내한다. 사용자가 원할 때만 실행한다.

## 2. 집계 스크립트 실행

```bash
node tools/leaderboard.js --top <TOP 개수>
```

- 같은 플레이어가 파일을 여러 번 내도 같은 기록(id)은 한 번만 센다.
- 형식이 다른 파일과 잘못된 기록은 건너뛰고 그 수를 보고한다.
- 순위 규칙은 앱과 같다: 점수 높은 순 → 소요 시간 짧은 순 → 먼저 기록한 순.
- 결과: `reports/leaderboard.md`, `reports/leaderboard.json` (선생님 모드 명령어가 이 JSON을 읽는다)

## 3. 보고

1. 플레이어 종합 순위(정답률 순) 상위 5명과 모드별 1위를 한 표로 요약한다.
2. 지난번 `reports/leaderboard.json`이 있었다면, 스크립트 실행 전에 읽어 둔 내용과 비교해 순위가 바뀐 플레이어를 적는다. 처음이면 "첫 집계"라고 적는다.
3. 건너뛴 파일, 중복으로 뺀 기록이 있으면 적는다.
4. 샘플 데이터가 들어 있으면 "샘플 데이터 포함"이라고 밝힌다.
