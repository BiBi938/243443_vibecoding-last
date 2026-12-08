---
description: 일일 업데이트를 한 번에 — 구조 파악, 분포·결손 확인, 중복 체크, 과목마다 새 문제 1개 추가·검증, 백업, 리포트까지 단계마다 검증하며 진행한다
argument-hint: "(인자 없음)"
---

하루치 퀴즈 업데이트를 한 번에 처리한다. 과목마다 가장 모자란 난이도로 새 문제를 1개씩(모두 4개) 넣는다.
단계마다 결과를 확인하고, 하나라도 실패하면 **그 자리에서 멈추고** 작업 전 백업으로 되돌린 뒤 오류를 보고한다.
성공했을 때만 변경 사항이 남는다.

지킬 것 (할루시네이션 방지):

1. 고치기 전에 파일 구조를 직접 확인한다. 기억이나 짐작으로 형식을 정하지 않는다.
2. 작은 단위로 확인한다. 문제는 한 과목씩 넣고, 넣을 때마다 검사한다.
3. 복잡한 일은 단계로 나누고, 단계가 끝날 때마다 아래 '확인' 조건을 본다.

## 0. 작업 전 백업 (되돌리기용)

```bash
node tools/quiz-daily.js backup before
```

- 출력된 백업 폴더(예: `backups/20261208-090000-before`)를 기억해 둔다. 아래에서 `<백업>`이라고 부른다.
- 확인: "백업 완료"가 나오지 않으면 아무것도 고치지 말고 멈춘다.

## ① 퀴즈 데이터 구조 파악

- `questions.js`의 맨 위 주석, 과목마다 첫 문제 하나, `app.js`의 `QUESTIONS_PER_CATEGORY`, `validateQuestions()`를 읽는다.
- 확인: 필드 순서(`id`, `difficulty`, (`year`), `question`, `choices`, `answer`, `explanation`)와 들여쓰기를 보고에 한 줄로 적는다.

## ② 문항 수·분포 확인 / ③ 카테고리 결손 파악

```bash
node tools/quiz-daily.js plan
```

- `validateOk`가 `false`면 이미 데이터가 망가진 상태다. 새 문제를 넣지 말고 `validateErrors`를 보고한 뒤 멈춘다.
- 과목마다 `gap.difficulty`(가장 적은 난이도)와 `nextId`(새 id), `suggestedAnswerIndex`(정답 위치가 가장 적은 칸)를 쓴다.
- 확인: 과목별 현재 개수와 채울 난이도를 표로 적는다.

## ④ 추가 전 중복 체크

- `plan`의 `existing`(과목별 기존 질문·정답)을 보고, 같은 주제나 같은 정답이 되는 문제를 피해 과목마다 주제를 하나씩 정한다.
- `CLAUDE.md`와 `/quiz-add`의 '피할 문제'(시점에 따라 바뀌는 사실, 정의에 따라 답이 갈리는 문제, 업적 논쟁)도 피한다.
- 확인: 과목마다 고른 주제와, 기존 문제 중 가장 가까운 것과 왜 겹치지 않는지 한 줄씩 적는다.

## ⑤ 새 문제 생성 후 형식·규칙 검증

과목 하나씩 다음을 반복한다.

1. `.claude/commands/quiz-add.md`의 '1. 초안 작성 ~ 4. 반영과 기록'을 그대로 따른다. 이때 사용자에게 방식을 묻지 않고 **문제 수 늘리기** 방식으로 한다(이 명령어가 이미 그 선택이다).
   - 난이도: `gap.difficulty`, id: `nextId`, 정답 위치: `suggestedAnswerIndex`
   - 한국사는 `year`를 넣고 배열 안에서 연도순 자리에 넣는다.
   - 출처 2곳 교차검증과 `questions-verification.md` 기록은 빼먹지 않는다. 출처를 확인하지 못하면 주제를 바꾸고, 두 번 바꿔도 안 되면 멈춘다.
2. 네 과목을 모두 넣은 뒤 `app.js`의 `QUESTIONS_PER_CATEGORY`를 `plan`의 `nextPerCategory`로 바꾼다. 하나만 바꾸면 되고, 화면 문구의 문제 수는 앱이 계산한다.
3. `PRD.md`의 문제 수 표기를 새 값으로 고친다. 고치기 전에 `grep -n "문제" PRD.md`로 위치를 찾아 확인한다(과목당 개수, 전체 개수, 난이도 분포).
4. 검사:

   ```bash
   node tools/quiz-check.js --out reports/quiz-check.md
   ```

   - 확인: **PASS**(종료 코드 0)여야 한다. FAIL이면 아래 '실패했을 때'로 간다.
   - 새 문제에 '비슷한 질문' 경고가 나오면 주제를 바꾸고 다시 검사한다.

## ⑥ 전체 데이터 백업

```bash
node tools/quiz-daily.js backup after
```

- 확인: "백업 완료"가 나와야 한다. 업데이트가 끝난 상태를 보관하는 백업이다.

## ⑦ 결과 리포트 출력

```bash
node tools/quiz-daily.js report <백업>
node tools/quiz-stats.js --out reports/quiz-stats.md
```

- `report`는 작업 전 백업과 지금을 비교해 `reports/daily-YYYY-MM-DD.md`를 쓴다. 종료 코드가 1이면(검사 실패나 검증 기록이 없는 새 문제) '실패했을 때'로 간다.
- 사용자에게 보고: 추가한 문제 표(id·과목·난이도·질문·정답), 출처 표, `/quiz-check` 결과, 보기 편향 판정, 리포트·백업 경로.

## 실패했을 때

```bash
node tools/quiz-daily.js restore <백업>
node tools/quiz-check.js
```

- 되돌린 뒤 검사가 PASS인지 확인한다.
- 보고: 몇 번 단계에서 무엇 때문에 멈췄는지, 되돌린 파일 목록, 사용자가 결정해야 할 것.

커밋은 사용자가 요청할 때만 한다.
