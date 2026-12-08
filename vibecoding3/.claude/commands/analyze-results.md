---
description: (선생님 모드 2단계) 모은 기록으로 학생별·과목별·문항별 성적을 분석해 reports/teacher/analysis.json에 저장한다
argument-hint: "(인자 없음)"
---

`/collect-results`가 만든 `reports/teacher/class-data.json`을 분석한다.

## 실행

```bash
node tools/teacher.js analyze
```

계산하는 것:

- **학생별**: 판 수, 정답률(맞힌 문제/푼 문제), 난이도 가중 정답률(HARD 정답을 2배, MEDIUM을 1.5배로 셈. 배수는 `app.js`의 `DIFFICULTIES`), 모드별 최고 점수, 과목별 정답률, 강점·약점 과목(3문제 이상 푼 과목 중), 평균 응답 시간, 힌트 사용률, 시간 초과 수, 자주 틀린 문제
- **반 전체**: 평균 정답률, 과목별·난이도별 정답률, 기간
- **문항별**: 반 정답률. 50% 미만은 '보충이 필요한 문제'

## 확인과 보고

- `class-data.json`이 없다는 오류가 나오면 `/collect-results`를 먼저 실행하라고 안내하고 멈춘다.
- 반 평균 정답률, 과목별 정답률 표, 보충이 필요한 문제 목록을 보고한다.
- 숫자는 스크립트 출력만 쓴다. 직접 다시 세지 않는다.
