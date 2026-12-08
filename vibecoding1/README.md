<!-- Created: 2026-09-29 10:05 -->
# Handwritten Digit Recognizer

MNIST로 학습한 MLP 모델로 마우스/터치로 그린 손글씨 숫자(0–9)를 인식하는 프로그램입니다. 데스크톱 버전과 웹 버전 두 가지로 제공됩니다.

## 강의와의 관계

| 강의 (PDF) | 이 폴더에서 한 일 |
| --- | --- |
| 03 손글씨 인식 프로그램 만들기 | Claude Code로 MNIST 손글씨 숫자 인식 모델을 학습하고, 그림판처럼 숫자를 그리면 맞히는 프로그램을 데스크톱·웹 두 가지로 구현. 데스크톱 버전은 PyInstaller로 exe 파일까지 만듦 |

교재의 `Study-01` 폴더에 해당합니다.

## 작동 방식

1. 처음 실행할 때 `mnist_mlp_model.joblib`이 없으면 MNIST 데이터(28×28 손글씨 숫자 7만 장)를 내려받아 MLP(다층 퍼셉트론) 분류기를 학습하고 파일로 저장합니다. 이 저장소에는 학습된 파일이 들어 있어서 바로 실행됩니다.
2. 사용자가 캔버스에 숫자를 그리면, 그림을 MNIST와 같은 모양(가운데 정렬, 28×28, 흑백 반전)으로 바꿉니다.
3. 모델이 0~9 각각의 확률을 계산하고, 가장 높은 숫자와 확률을 보여 줍니다.

| 폴더 | 설명 |
|---|---|
| [`desktop_version/`](desktop_version/) | Tkinter 데스크톱 앱 (PyInstaller로 exe 빌드 가능) |
| [`web_version/`](web_version/) | Flask 서버 + HTML Canvas 웹 앱 |

학습된 모델(`mnist_mlp_model.joblib`)이 각 폴더에 포함되어 있어 바로 실행할 수 있습니다. 모델 파일을 지우면 첫 실행 때 MNIST를 내려받아 다시 학습합니다.

## 설치

```
python -m venv .venv
.venv\Scripts\activate
pip install -r web_version/requirements.txt     # 웹 버전 (데스크톱 의존성 포함)
```

## 실행

**데스크톱 버전**
```
cd desktop_version
python digit_recognition.py
```
exe 빌드: `pyinstaller digit_recognition.spec` → `dist\digit_recognition.exe`

**웹 버전**
```
cd web_version
python app.py
```
브라우저에서 http://localhost:5000 을 엽니다. Windows에서는 `web_version\run_web.bat`을 더블클릭해도 됩니다.
