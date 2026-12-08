# 인공지능활용실습 바이브코딩 실습 모음

국립목포대학교 컴퓨터공학과 인공지능활용실습 과목에서 Claude Code로 만든 실습 결과물입니다. 강의 PDF 순서대로 실습마다 폴더 하나를 만들어 쌓았습니다. 폴더끼리는 서로 의존하지 않고, 각 폴더의 README에 실행 방법과 화면이 있습니다.

| 폴더 | 만든 것 | 강의 (PDF) | 교재 폴더 | 기술 |
| --- | --- | --- | --- | --- |
| [`vibecoding1/`](vibecoding1/) | 손글씨 숫자 인식 프로그램 | 03 손글씨 인식 프로그램 만들기 | Study-01 | Python, scikit-learn, Tkinter, Flask |
| [`vibecoding2/`](vibecoding2/) | 할 일 관리 앱 | 04 단계별 프롬프트 활용 · 05 작업 재개와 효율성 높이기 · 06 프로젝트 개선과 작업 관리 | Study-02 | HTML, CSS, JavaScript |
| [`vibecoding3/`](vibecoding3/) | 상식 퀴즈 게임 QUIZ SHOW | 07 할루시네이션 없는 AI 콘텐츠 만들기 · 08 자동화로 개발 효율 높이기 · 09 명령어 체이닝을 통한 유지보수 전략 | Study-03 | HTML, CSS, JavaScript, Node.js(도구), Claude Code 커스텀 명령어 |
| [`vibecoding4/`](vibecoding4/) | 냉장고를 부탁해 (사진 → 재료 인식 → 레시피 추천) | 11 API 설정 · 12 API 활용 | Study-04 | Python, Streamlit, OpenRouter API |

- 01~02장(AI 어시스턴트, 프롬프트 활용)은 Claude 사용법 실습이라 폴더가 없습니다.
- 10장(클로디언 활용)은 옵시디언 볼트 안에서 하는 실습이라 이 저장소에 폴더가 없습니다.
- 13장(AI 에이전트)부터는 `vibecoding4`의 앱을 서브에이전트로 검토·개선하는 순서로 이어집니다.

## 공통 규칙

- 폴더마다 `CLAUDE.md`(Claude Code가 읽는 작업 규칙)와 PRD(요구사항 문서)가 있고, 기능을 바꿀 때 함께 고칩니다.
- API 키 같은 비밀값은 `.env`에만 두고 `.gitignore`로 올리지 않습니다.
- 커밋 메시지는 한 줄짜리 한국어 요약으로 씁니다.
