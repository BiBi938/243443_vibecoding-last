---
description: 선생님 모드 통합 명령어 — 결과 수집 → 분석 → 등급·보고서 생성 → CSV 내보내기를 순서대로 실행한다
argument-hint: "(인자 없음)"
---

여러 학생의 퀴즈 결과를 자동으로 모으고, 분석하고, 비교해 보고서로 만든다. 아래 명령어를 **순서대로** 실행한다. 각 단계의 명령어 파일에 적힌 '확인과 보고'를 지키고, 한 단계라도 실패하면 거기서 멈춘 뒤 어느 단계에서 왜 멈췄는지 보고한다(뒤 단계는 실행하지 않는다).

| 순서 | 명령어 | 하는 일 | 결과 |
| --- | --- | --- | --- |
| 1 | `/collect-results` | `results/` 학생 기록 모으기 | `reports/teacher/class-data.json` |
| 2 | `/analyze-results` | 학생별·과목별·문항별 분석 | `reports/teacher/analysis.json` |
| 3 | `/create-report` | 순위·등급 매기고 보고서 생성 | `teacher_report.html` |
| 4 | `/export-report` | 학생별 평가를 CSV로 내보내기 | `report_detailed.csv` |

한 번에 실행하면:

```bash
node tools/teacher.js collect && node tools/teacher.js analyze && node tools/teacher.js report && node tools/teacher.js export
```

`&&`로 이어 두었으므로 앞 단계가 실패하면(종료 코드 1) 뒤 단계는 실행되지 않는다.

## 최종 보고

1. 단계마다 성공/실패 한 줄
2. 반 평균 정답률, 과목별 정답률
3. 학생별 순위·등급 표와 등급 기준
4. 보충이 필요한 문제 상위 5개
5. 만든 파일 경로 (`teacher_report.html`, `report_detailed.csv`)
6. 샘플 데이터가 들어 있으면 "샘플 데이터 기준"이라고 밝힌다

기능 하나를 고칠 때는 해당 단계의 명령어 파일과 `tools/teacher.js`의 그 단계 함수만 고친다. 이 파일은 단계 목록과 순서만 관리한다.
