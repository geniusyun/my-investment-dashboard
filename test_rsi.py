
import pandas as pd
from utils.rsi_calculator import calculate_rsi

# 테스트용 종가 데이터
prices = [
    100, 102, 101, 104, 103,
    105, 106, 104, 107, 109,
    108, 110, 112, 111, 113,
    115, 114, 116, 118, 117,
    119, 120, 118, 121, 123,
    122, 124, 126, 125, 127
]

close = pd.Series(prices)

rsi = calculate_rsi(close, period=14)

print("최근 종가:", close.iloc[-1])
print("최근 RSI:", round(rsi.iloc[-1], 2))

print("\n전체 RSI 결과")
print(rsi.tail(10))
