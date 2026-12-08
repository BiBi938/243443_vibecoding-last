# 상식 퀴즈 게임 QUIZ SHOW (vibecoding3)

한국사 · 과학 · 지리 · 일반상식 4과목, 44문제의 4지선다 퀴즈 웹 게임입니다. 문제는 출처 2곳으로 교차검증했고, Claude Code 커스텀 명령어로 문제 추가·검증·통계·선생님 보고서까지 자동화했습니다. `index.html`을 브라우저로 열면 바로 실행됩니다.

## 강의와의 관계

| 강의 (PDF) | 이 폴더에서 한 일 |
| --- | --- |
| 07 할루시네이션 없는 AI 콘텐츠 만들기 | PRD로 퀴즈 게임 구현. `CLAUDE.md`에 교차검증 규칙을 저장하고, 44문제를 출처 2곳으로 확인해 `questions-verification.md`에 기록 |
| 08 자동화로 개발 효율 높이기 | 점수 시스템(난이도 배수, 시간·힌트·콤보 보너스), 게임 모드 3종, 커스텀 명령어 `/quiz-add` · `/quiz-validate` · `/quiz-range` |
| 09 명령어 체이닝을 통한 유지보수 전략 | 프로필 · 통계 대시보드, `/quiz-check && /quiz-stats` 체이닝, 통합 명령어 `/quiz-daily`, 선생님 모드 `/teacher-dashboard`, `/create-report` 상대평가 수정, `/export-report` CSV |

교재의 `Study-03` 폴더에 해당합니다.

## 화면

| 시작 | 문제 풀이 |
| --- | --- |
| ![시작 화면](screenshots/01-start.jpg) | ![문제 풀이](screenshots/02-quiz.jpg) |
| **결과** | **순위표** |
| ![결과 화면](screenshots/03-result.jpg) | ![순위표](screenshots/04-ranking.jpg) |
| **통계 대시보드** | **선생님 보고서** (`teacher_report.html`) |
| ![통계](screenshots/05-stats.jpg) | ![선생님 보고서](screenshots/06-teacher-report.jpg) |

## 실행

- **게임:** `index.html`을 더블클릭합니다. 서버나 설치가 필요 없습니다.
- **커스텀 명령어:** 이 폴더에서 `claude`를 실행한 뒤 `/quiz-check`처럼 입력합니다. 명령어가 쓰는 도구는 Node.js 18 이상만 있으면 됩니다(외부 패키지 없음).

```
node tools/quiz-check.js          # 문제 형식·중복 검증 (오류가 있으면 종료 코드 1)
node tools/quiz-stats.js          # 난이도 분포, 보기 편향, 실제 정답률
node tools/teacher.js collect && node tools/teacher.js analyze && node tools/teacher.js report && node tools/teacher.js export
```

## 게임 기능

- **모드:** 전체도전(44문제), 카테고리별(과목 하나 11문제), 스피드퀴즈(무작위 20문제), 틀린 문제 복습
- **점수:** 정답 10점 × 난이도 배수(EASY ×1, MEDIUM ×1.5, HARD ×2) + 10초 안에 맞히면 +3, 힌트 없이 +2, 연속 정답 3·5·10개째 +2·+5·+10. 문제당 15초
- **힌트(50:50):** 오답 보기 2개를 지움
- **순위표:** 모드별 상위 10개. 점수 → 소요 시간 → 기록 순
- **프로필:** 닉네임 · 아바타 · 반. 순위표와 선생님 보고서에 이름이 올라감
- **통계:** 과목별 · 난이도별 정답률, 모드별 최고 기록, 최근 10판, 자주 틀린 문제
- **기록 내보내기:** 프로필 화면 EXPORT RECORDS로 내 기록을 JSON 파일로 받아 선생님에게 제출

## 작동 방식

| 파일 | 역할 |
| --- | --- |
| `PRD.md` | 기준 문서: 규칙, 기능, 데이터 구조, 화면, 수용 기준 |
| `CLAUDE.md` | Claude Code 작업 규칙과 문제 교차검증 규칙 |
| `index.html` / `style.css` / `app.js` | 게임 화면 7개(시작·퀴즈·결과·틀린 문제·순위·통계·프로필)와 로직 |
| `questions.js` | 문제 데이터 (`QUESTIONS`, `CATEGORIES`) |
| `questions-verification.md` | 문제마다 확인한 주장과 출처 2곳 |
| `.claude/commands/*.md` | 커스텀 명령어 12개. 명령어 하나 = 파일 하나라 필요한 것만 고칠 수 있음 |
| `tools/*.js` | 명령어가 부르는 Node 스크립트. 같은 입력이면 늘 같은 숫자가 나오도록 계산은 스크립트가 맡음 |
| `results/` | 학생 기록 파일을 모으는 곳. `sample-*.json`은 실습용 가상 기록(실제 학생 아님) |
| `reports/` | 검증 · 통계 · 리더보드 · 선생님 모드 중간 결과 |
| `teacher_report.html`, `report_detailed.csv` | 선생님 모드 최종 보고서와 CSV (샘플 데이터 기준) |

**데이터 흐름:** 게임 기록은 브라우저 localStorage(`quiz-records-v2`)에 저장됩니다. 기록마다 문항별 결과(`answers`)가 있어 통계 화면이 과목·난이도별 정답률을 계산합니다. 서버가 없기 때문에 선생님 모드는 학생이 내보낸 JSON 파일을 `results/`에 모아서 씁니다.

**명령어 체이닝:** `/quiz-check`는 오류가 있으면 실패(종료 코드 1)로 끝나므로, `/quiz-add history hard && /quiz-check && /quiz-stats`처럼 이으면 검증에 실패했을 때 뒤 명령이 실행되지 않습니다. `/quiz-daily`는 백업 → 구조·분포·결손 확인 → 중복 체크 → 과목마다 1문제 추가·검증 → 백업 → 리포트를 한 번에 하고, 실패하면 작업 전 백업으로 되돌립니다.

**선생님 모드 등급:** 처음에는 평균 정답률 절대평가였으나 학생들이 C·D·F에 몰려서, `/create-report`만 고쳐 난이도 가중 정답률 순위 기준 상대평가(A 상위 20% · B 50% · C 80% · D 95%까지 · 그 아래 F)로 바꿨습니다.
