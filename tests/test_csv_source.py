from datetime import date
from io import BytesIO

from ls_demo.csv_source import CSVDataSource
from ls_demo.models import MarketDataRequest


def test_csv_source_normalizes_and_filters():
    file = BytesIO(
        b"timestamp,open,high,low,close,volume\n2026-01-03,3,4,2,3,30\n2026-01-01,1,2,0,1,10\n"
    )
    frame = CSVDataSource(file).fetch_daily(
        MarketDataRequest("005930", date(2026, 1, 1), date(2026, 1, 2))
    )
    assert len(frame) == 1
    assert frame.iloc[0]["series_id"] == "005930"
