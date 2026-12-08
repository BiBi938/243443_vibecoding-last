---
description: (선생님 모드 4단계) teacher_report.html의 학생별 평가 내용을 report_detailed.csv로 내보낸다 (엑셀에서 바로 열림)
argument-hint: "(인자 없음)"
---

선생님 보고서(`teacher_report.html`)의 학생별 평가를 CSV 파일로 내보낸다.

## 실행

```bash
node tools/teacher.js export
```

- 보고서를 만들 때 함께 저장한 `reports/teacher/graded.json`을 읽는다. 이 파일은 `teacher_report.html`과 같은 데이터라서, HTML을 다시 읽어 숫자를 뽑지 않아도 값이 정확히 같다.
- 결과: `report_detailed.csv` (UTF-8 BOM, 엑셀에서 두 번 클릭해 열면 한글이 깨지지 않음)
- 열: 순위, 닉네임, 반, 판 수, 푼 문제, 맞힌 문제, 정답률, 가중 정답률, 등급, 과목별 정답률, 모드별 최고 점수, 평균 응답, 힌트 사용, 시간 초과, 최고 콤보, 강점·약점 과목, 자주 틀린 문제, 최근 플레이, 코멘트
- 표 아래에 등급 기준과 (있으면) 샘플 데이터 안내 줄이 붙는다.

PDF가 필요하면 `teacher_report.html`을 브라우저로 열고 인쇄 → 'PDF로 저장'을 고르라고 안내한다. 보고서에 인쇄용 스타일이 들어 있다.

## 확인과 보고

- `graded.json`이 없다는 오류가 나오면 `/create-report`를 먼저 실행하라고 안내하고 멈춘다.
- 내보낸 학생 수와 열 수, 파일 경로를 보고한다.
