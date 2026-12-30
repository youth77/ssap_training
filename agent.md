# 작업 안내 (AI 에이전트 공통)

AI 연습용 저장소다. 지금은 유튜브 영상 1차 편집 프로그램인 `자동컷편집기`가 들어 있다.

## 자동컷편집기

영상을 올리면 무음과 "어/음"을 자르고, 설명 그림을 넣고, 개인정보를 가린 영상을 만든다.
윈도우 PC에서 `시작.bat`으로 켜는 로컬 웹 앱이다 (Python 3.12, Flask, http://127.0.0.1:8765).

| 파일 (`자동컷편집기/program/`) | 역할 |
|---|---|
| `app.py` | 로컬 서버, 설정, 작업 관리 |
| `index.html` | 화면 전체 (업로드, 진행, 검토, 설정) |
| `engine.py` | 분석과 영상 출력의 전체 흐름, 음성 모델 내려받기 |
| `stt.py` | 받아쓰기. **별도 프로세스**로 실행된다 |
| `cuts.py` | 무음·필러 컷 판단 |
| `privacy.py` | 글자·얼굴 찾기와 모자이크, 말로 나온 번호 가리기 |
| `illust.py` | 손그림 카툰 (Claude API가 SVG로 그림), Claude API 호출 |
| `painter.py` | 실사·세밀 일러스트 (Claude가 장면 선택, OpenAI가 그림) |
| `parts.py` | 카툰 그림 부품과 단어 규칙 |
| `media.py` | ffmpeg 읽기·쓰기 |
| `winfix.py` | 윈도우 DLL 미리 불러오기 |

### 실행

- 윈도우: `자동컷편집기/시작.bat`
- 개발: `cd 자동컷편집기/program && uv run app.py --no-browser`
- 라이브러리를 바꾸면 `pyproject.toml`을 고치고 `uv lock`으로 `uv.lock`도 갱신한다. `시작.bat`은 `uv.lock`에 적힌 버전만 설치한다.
- 자동 테스트는 아직 없다. 고친 뒤에는 짧은 영상으로 끝까지 돌려 확인한다.

### 데이터 위치

- 설정과 API 키, 음성 모델, 작업 사본: `%LOCALAPPDATA%\AutoCut` (저장소 밖)
- 완성 영상: `자동컷편집기/결과/` (git 제외)

### 바꿀 때 지킬 것

- `stt.py`를 `app.py`와 같은 프로세스로 합치지 않는다. 음성 인식과 글자 인식이 서로 다른 버전의 onnxruntime DLL을 써서 윈도우에서 충돌할 수 있다.
- 파일 경로에 한글이 들어간다. OpenCV의 `imread`/`imwrite` 대신 `np.fromfile` + `imdecode`, `imencode` + `tofile`을 쓴다.
- 컷은 프레임 번호로 계산하고 소리를 거기에 맞춘다. 초 단위로 따로 자르면 싱크가 어긋난다.
- 말없이 동작을 보여 주는 구간은 자르지 않는다. 이해를 해치지 않는 것이 짧게 만드는 것보다 먼저다.
- 외부 API로는 개인정보를 가린 대본 글자와 그림 설명만 보낸다. 영상, 소리, 화면은 보내지 않는다.
- Claude가 준 SVG는 `illust.clean_svg`를 거쳐야 화면에 쓴다.
- 서버는 `127.0.0.1`에서만 열고, `app.py`의 `guard` 검사를 유지한다.
- `시작.bat`은 줄바꿈 CRLF, 내용은 영문만 쓴다.

## 저장소 공통 규칙

- 이 저장소는 공개되어 있다. API 키, `.env`, 원본·결과 영상, 회원 정보를 커밋하지 않는다.
- 화면 문구와 문서는 한국어로 쓴다.

## 함께 담은 외부 파일 (`자동컷편집기/program/assets/`)

Gaegu 글꼴(Google Fonts), YuNet 얼굴 찾기(OpenCV Zoo), Silero VAD, EasyOCR 한국어 모델을 ONNX로 변환한 `ko_rec.onnx`. 각 파일은 원저작자의 라이선스를 따른다.
