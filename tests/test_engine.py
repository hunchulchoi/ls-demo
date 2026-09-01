import pandas as pd
import pytest

from ls_demo.engine import demo_engine


def test_demo_engine_marks_result_as_demo():
    frame = pd.DataFrame({"close": [100, 110]})
    result = demo_engine(frame)
    assert result["engine"] == "DEMO_NOT_FOR_ANALYSIS"
    assert result["close_change_percent"] == pytest.approx(10)
