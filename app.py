from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import streamlit as st

# Streamlit executes this file from the repository root before the project is packaged.
sys.path.insert(0, str(Path(__file__).parent / "src"))

from ls_demo.config import Settings
from ls_demo.csv_source import CSVDataSource
from ls_demo.engine import load_engine
from ls_demo.interpreter import OpenAIInterpreter
from ls_demo.ls_client import LSSecuritiesClient
from ls_demo.models import MarketDataRequest
from ls_demo.pipeline import run_pipeline
from ls_demo.storage import RunStorage

st.set_page_config(page_title="LS 시계열 분석", page_icon="📈", layout="wide")
st.title("LS 시계열 분석 MVP")
st.caption("LS증권 데이터 → Python 엔진 → GPT 해석 순서로 실행합니다.")

settings = Settings.from_env()
storage = RunStorage(settings.database_path, settings.runs_path)

if settings.missing_keys(include_ls=False):
    st.error(".env에 OPENAI_API_KEY를 설정하세요.")
    st.stop()

if not settings.engine_entrypoint:
    st.warning("현재 연결 검증용 데모 엔진입니다. 실제 분석 결과로 사용하지 마세요.")

source_kind = st.radio("데이터 입력", ["LS증권 API", "CSV 파일"], horizontal=True)
csv_file = st.file_uploader(
    "시계열 CSV (timestamp, open, high, low, close, volume)",
    type=["csv"],
    disabled=source_kind != "CSV 파일",
)

with st.form("analysis", clear_on_submit=False):
    today = datetime.now().astimezone().date()
    symbol = st.text_input("종목코드", value="078020", max_chars=6)
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("시작일", value=today - timedelta(days=365))
    with col2:
        end_date = st.date_input("종료일", value=today)
    submitted = st.form_submit_button("분석 실행", type="primary", use_container_width=True)

if submitted:
    request = MarketDataRequest(symbol.strip(), start_date, end_date)
    try:
        with st.status("시세 조회 → 엔진 실행 → GPT 해석", expanded=True) as status:
            engine = load_engine(settings.engine_entrypoint)
            if source_kind == "CSV 파일":
                if csv_file is None:
                    raise ValueError("CSV 파일을 선택하세요.")
                source = CSVDataSource(csv_file)
                result = run_pipeline(
                    request,
                    source,
                    engine,
                    OpenAIInterpreter(
                        settings.openai_api_key,
                        settings.openai_model,
                        settings.openai_base_url,
                    ),
                    storage,
                )
            else:
                missing_ls = settings.missing_keys(include_ls=True)
                if missing_ls:
                    raise ValueError(".env에 다음 키를 설정하세요: " + ", ".join(missing_ls))
                with LSSecuritiesClient(settings.ls_app_key, settings.ls_app_secret) as source:
                    result = run_pipeline(
                        request,
                        source,
                        engine,
                        OpenAIInterpreter(
                            settings.openai_api_key,
                            settings.openai_model,
                            settings.openai_base_url,
                        ),
                        storage,
                    )
            status.update(label="분석 완료", state="complete")
        st.success(f"실행 ID: {result.run_id}")
        st.subheader("엔진 계산 결과")
        st.json(result.engine_result)
        st.subheader("GPT 해석")
        st.write(result.interpretation)
        st.subheader("입력 시세")
        st.dataframe(result.market_data, use_container_width=True)
        st.download_button(
            "엔진 결과 JSON 다운로드",
            json.dumps(result.engine_result, ensure_ascii=False, indent=2, default=str),
            file_name=f"{result.run_id}_engine_result.json",
            mime="application/json",
        )
    except Exception as exc:  # noqa: BLE001 - UI boundary shows stage failures
        st.error(f"실행 실패: {exc}")


with st.expander("최근 실행 이력"):
    st.dataframe(storage.recent_runs(), use_container_width=True)
