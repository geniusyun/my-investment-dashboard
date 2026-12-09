
import pandas as pd


def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Wilder 방식의 RSI 계산
    close: 종가 데이터
    period: RSI 기간 (기본 14)
    """

    close = pd.to_numeric(close, errors="coerce")
    delta = close.diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = pd.Series(float("nan"), index=close.index)
    avg_loss = pd.Series(float("nan"), index=close.index)

    if len(close) <= period:
        return pd.Series(float("nan"), index=close.index, name="RSI")

    # 최초 평균 상승폭과 하락폭
    avg_gain.iloc[period] = gain.iloc[1:period + 1].mean()
    avg_loss.iloc[period] = loss.iloc[1:period + 1].mean()

    # Wilder smoothing
    for i in range(period + 1, len(close)):
        avg_gain.iloc[i] = (
            avg_gain.iloc[i - 1] * (period - 1)
            + gain.iloc[i]
        ) / period

        avg_loss.iloc[i] = (
            avg_loss.iloc[i - 1] * (period - 1)
            + loss.iloc[i]
        ) / period

    # RSI 계산
    rs = avg_gain / avg_loss

    rsi = 100 - (100 / (1 + rs))

    # 예외 처리
    rsi = rsi.mask(
        (avg_gain == 0) & (avg_loss == 0), 50
    )
    rsi = rsi.mask(
        (avg_gain > 0) & (avg_loss == 0), 100
    )
    rsi = rsi.mask(
        (avg_gain == 0) & (avg_loss > 0), 0
    )

    rsi.name = "RSI"

    return rsi
