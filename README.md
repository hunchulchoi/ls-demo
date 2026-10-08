# LS 시계열 분석 MVP

LS증권 시세 데이터를 Python 분석 엔진에 먼저 입력하고, 계산 결과만 OpenAI API로
해석하는 로컬 실행 도구입니다.

> 현재 저장소에는 클라이언트의 55개 수식 엔진이 없습니다. 기본 데모 엔진은 연결
> 검증용이며 실제 분석 결과로 사용하면 안 됩니다.

## 실행 순서

1. LS증권 API 또는 CSV에서 일봉 데이터를 읽습니다.
2. 표준 OHLCV 형식으로 정리하고 실행 폴더에 저장합니다.
3. Python 분석 엔진을 실행하고 결과를 JSON으로 저장합니다.
4. 저장된 엔진 결과를 OpenAI API에 보내 해석합니다.
5. 해석 결과와 실행 상태를 파일 및 DuckDB에 저장합니다.

OpenAI 호출이 실패해도 1~3단계 결과는 삭제되지 않습니다.

## 설치 및 실행

Python 3.11 이상과 `uv`가 필요합니다.

```bash
cp .env.example .env
# .env에 실제 키 입력
uv sync --dev
uv run streamlit run app.py
```

브라우저가 자동으로 열리지 않으면 터미널에 표시된 Local URL을 여세요.

## Docker 및 Traefik 실행

운영 서버에서는 기존 `traefik_default` 네트워크를 사용해
`https://ls-demo.devfor.link`로 연결합니다.

```bash
docker compose up -d --build
docker compose ps
```

`.env`는 이미지에 포함되지 않고 컨테이너 실행 시에만 주입됩니다. DuckDB와 실행
결과는 각각 호스트의 `data/`, `runs/`에 보존됩니다.

## 환경 변수

```dotenv
LS_APP_KEY=
LS_APP_SECRET=
OPENAI_API_KEY=
OPENAI_MODEL=gpt-5-mini
OPENAI_BASE_URL=
ENGINE_ENTRYPOINT=
```

`.env`는 Git에 포함되지 않습니다. 키를 수정한 뒤에는 앱을 재시작하세요.
OpenRouter 키(`sk-or-v1-...`)는 별도 설정이 없으면 OpenRouter 주소를 자동 사용합니다.
명시적으로 설정하려면 `OPENAI_BASE_URL=https://openrouter.ai/api/v1`을 입력하고,
`OPENAI_MODEL`에는 OpenRouter에서 사용하는 모델 ID를 입력하세요.

## 실제 분석 엔진 연결

엔진 함수는 `pandas.DataFrame` 하나를 받고 JSON으로 저장할 수 있는 `dict`를 반환해야
합니다. 입력 열은 다음과 같습니다.

```text
timestamp, open, high, low, close, volume, series_id
```

예를 들어 `client_engine.py`에 `run_analysis(data)` 함수가 있다면:

```dotenv
ENGINE_ENTRYPOINT=client_engine:run_analysis
```

55개 수식의 중간값과 최종값은 반환 딕셔너리에 모두 포함해야 합니다. 실제 엔진을
연결할 때 기존 단독 실행 결과와 동일한지 기준 CSV로 비교해야 합니다.

## CSV 입력

LS API 키가 준비되지 않아도 다음 헤더의 CSV로 전체 흐름을 확인할 수 있습니다.

```csv
timestamp,open,high,low,close,volume
2026-08-31,100,110,95,105,123456
```

## 저장 위치

- `data/ls_demo.duckdb`: 실행 시각, 종목, 단계, 성공·실패 상태
- `runs/<실행 ID>/market_data.csv`: 엔진에 전달된 시세
- `runs/<실행 ID>/engine_result.json`: 엔진 계산 결과
- `runs/<실행 ID>/interpretation.txt`: GPT 해석 결과

`data`와 `runs`는 로컬 실행 결과이며 Git에 포함되지 않습니다.

최근 실행 이력의 시간은 한국 시간(`Asia/Seoul`)으로 표시합니다. DB의 실행 시각은
UTC로 저장하며, 기존 이력도 한국 시간으로 변환합니다. 화면과 이력에는 단계별
오류 안내를 표시하고, 외부 API 응답이나 예외 원문은 표시하지 않습니다.

## MVP 제한

- 국내주식 단일 종목 일봉만 지원합니다.
- 주문 및 자동매매 기능은 없습니다.
- 실시간·분봉·자동 반복 실행은 지원하지 않습니다.
- LS증권의 장기간 연속조회는 실제 키로 추가 검증해야 합니다.
