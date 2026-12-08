---
description: (선생님 모드 1단계) results/ 폴더의 학생 기록 파일을 모아 검사하고 reports/teacher/class-data.json으로 합친다
argument-hint: "(인자 없음)"
---

학생들이 프로필 화면의 EXPORT RECORDS로 낸 `quiz-results-*.json` 파일을 모은다. 학생 기록 파일은 읽기만 하고 고치지 않는다.

## 실행

```bash
node tools/teacher.js collect
```

- 같은 학생이 파일을 여러 번 내도 같은 기록(id)은 한 번만 센다.
- 형식이 다른 파일과 잘못된 기록은 건너뛰고 수를 알려 준다.
- 결과: `reports/teacher/class-data.json`

## 확인과 보고

- 종료 코드가 1이면(모을 기록이 없음) 멈추고, `results/`에 파일을 넣으라고 안내한다. 이 명령어가 `/teacher-dashboard` 안에서 실행됐다면 다음 단계로 가지 않는다.
- 파일 수, 학생 수, 판 수, 건너뛴 파일과 이유를 보고한다.
- 샘플 데이터(`results/sample-*.json`)가 섞여 있으면 "샘플 데이터 포함"이라고 밝힌다.
