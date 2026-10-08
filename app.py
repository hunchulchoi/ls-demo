from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

# Streamlit executes this file from the repository root before the project is packaged.
sys.path.insert(0, str(Path(__file__).parent / "src"))

from ls_demo.config import Settings
from ls_demo.csv_source import CSVDataSource
from ls_demo.engine import load_engine
from ls_demo.errors import UserInputError, user_error_message
from ls_demo.interpreter import OpenAIInterpreter
from ls_demo.ls_client import LSSecuritiesClient
from ls_demo.models import MarketDataRequest
from ls_demo.pipeline import run_pipeline
from ls_demo.storage import RunStorage

st.set_page_config(page_title="LS 시계열 분석", page_icon="📈", layout="wide")
st.markdown(
    """
    <style>
    .stMainBlockContainer {
        max-width: 1280px;
        padding-top: 2.5rem;
        padding-bottom: 3rem;
    }
    h1 { font-size: 2rem !important; }
    [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 12px; }
    @media (max-width: 760px) {
        [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]) {
            flex-wrap: wrap;
        }
        [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            width: 100% !important;
            flex: 1 1 100% !important;
            min-width: 0 !important;
        }
        .stMainBlockContainer { padding-top: 1.5rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("LS 시계열 분석")
st.caption("시세를 불러오고 분석 결과와 GPT 해석을 한곳에서 확인하세요.")
st.info(
    "데모 버전입니다. 현재 LLM은 OpenRouter의 무료 모델을 사용하므로 "
    "분석에 시간이 오래 걸리거나 실패할 수 있으며, 분석 품질이 낮을 수 있습니다. "
    "결과는 참고용으로만 사용해 주세요."
)

settings = Settings.from_env()
storage = RunStorage(settings.database_path, settings.runs_path)

if settings.missing_keys(include_ls=False):
    st.error(".env에 OPENAI_API_KEY를 설정하세요.")
    st.stop()

if not settings.engine_entrypoint:
    st.warning("현재 연결 검증용 데모 엔진입니다. 실제 분석 결과로 사용하지 마세요.")

input_column, history_column = st.columns(2, gap="large")
with input_column, st.container(border=True):
    st.subheader("분석 설정")
    st.caption("데이터 입력 방식과 조회 기간을 선택하세요.")
    source_kind = st.radio("데이터 입력", ["LS증권 API", "CSV 파일"], horizontal=True)
    csv_file = None
    if source_kind == "CSV 파일":
        csv_file = st.file_uploader(
            "시계열 CSV",
            type=["csv"],
            help="필수 열: timestamp, open, high, low, close, volume",
        )

    with st.form("analysis", clear_on_submit=False, border=False):
        today = datetime.now(ZoneInfo("Asia/Seoul")).date()
        symbol = st.text_input(
            "종목코드", value="078020", max_chars=6, placeholder="숫자 6자리"
        )
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("시작일", value=today - timedelta(days=365))
        with col2:
            end_date = st.date_input("종료일", value=today)
        submitted = st.form_submit_button("분석 실행", type="primary", use_container_width=True)

history_panel = history_column.container(border=True)
result = None

if submitted:
    request = MarketDataRequest(symbol.strip(), start_date, end_date)
    stage = "engine"
    try:
        with st.status("시세 조회 → 엔진 실행 → GPT 해석", expanded=True) as status:
            engine = load_engine(settings.engine_entrypoint)
            stage = "data"
            if source_kind == "CSV 파일":
                if csv_file is None:
                    raise UserInputError("CSV 파일을 선택하세요.")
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
                    raise UserInputError(".env에 다음 키를 설정하세요: " + ", ".join(missing_ls))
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
    except Exception as exc:  # noqa: BLE001 - UI boundary uses safe messages
        st.error(user_error_message(exc, stage))


with history_panel:
    st.subheader("최근 실행 이력")
    st.caption("최근 20건 · 한국 시간 기준")
    history = storage.recent_runs()
    if history.empty:
        st.info("아직 실행 이력이 없습니다. 왼쪽에서 첫 분석을 실행해 보세요.")
    else:
        summary = history[["created_at", "symbol", "status", "stage"]].copy()
        summary["created_at"] = summary["created_at"].dt.strftime("%m.%d %H:%M:%S")
        summary["status"] = summary["status"].map(
            {"running": "진행 중", "success": "완료", "failed": "실패"}
        ).fillna("확인 필요")
        summary["stage"] = summary["stage"].map(
            {"data": "시세 조회", "engine": "엔진 분석", "llm": "GPT 해석", "complete": "완료"}
        ).fillna("확인 필요")
        st.dataframe(
            summary,
            column_config={
                "created_at": "실행 시간 (KST)",
                "symbol": "종목코드",
                "status": "상태",
                "stage": "단계",
            },
            hide_index=True,
            height=320,
            use_container_width=True,
        )
        with st.expander("실행 상세 보기"):
            runs_by_id = history.set_index("run_id")

            def run_label(run_id: str) -> str:
                run = runs_by_id.loc[run_id]
                return f"{run['created_at']:%Y.%m.%d %H:%M:%S} · {run['symbol']}"

            selected_id = st.selectbox(
                "실행 선택", history["run_id"].tolist(), format_func=run_label
            )
            selected = runs_by_id.loc[selected_id]
            st.caption(f"실행 ID: {selected_id}")
            st.write(f"조회 기간: {selected['start_date']} ~ {selected['end_date']}")
            if selected["status"] == "failed":
                st.error(selected["error_message"])

if result is not None:
    st.divider()
    st.subheader("분석 결과")
    st.caption(f"종목 {symbol.strip()} · 실행 ID: {result.run_id}")
    interpretation_tab, engine_tab, data_tab = st.tabs(["GPT 해석", "엔진 계산 결과", "입력 시세"])
    with interpretation_tab:
        st.write(result.interpretation)
    with engine_tab:
        st.json(result.engine_result)
        st.download_button(
            "엔진 결과 JSON 다운로드",
            json.dumps(result.engine_result, ensure_ascii=False, indent=2, default=str),
            file_name=f"{result.run_id}_engine_result.json",
            mime="application/json",
        )
    with data_tab:
        st.dataframe(result.market_data, hide_index=True, use_container_width=True)
