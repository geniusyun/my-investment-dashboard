
import pandas as pd

from utils.kiwoom_api import KiwoomAPI
from utils.rsi_calculator import calculate_rsi


# 종목 목록
STOCKS = {
    "005930": "삼성전자",
    "000660": "SK하이닉스"
}


def to_number(value):
    """키움 API 숫자 데이터 변환"""
    if value is None:
        return None

    return pd.to_numeric(
        str(value).replace(",", "").replace("+", "").strip(),
        errors="coerce"
    )


def get_stock_dataframe(api, stock_code):
    """키움 API에서 일봉 데이터 조회"""

    chart = api.get_daily_chart(stock_code)

    if not chart:
        raise ValueError(f"{stock_code}: 조회 데이터가 없습니다.")

    df = pd.DataFrame(chart)

    df = df.rename(columns={
        "dt": "date",
        "cur_prc": "close",
        "open_pric": "open",
        "high_pric": "high",
        "low_pric": "low",
        "trde_qty": "volume"
    })

    df["date"] = pd.to_datetime(
        df["date"],
        format="%Y%m%d",
        errors="coerce"
    )

    df["close"] = df["close"].map(to_number).abs()

    df = (
        df.dropna(subset=["date", "close"])
        .sort_values("date")
        .drop_duplicates(subset=["date"])
        .set_index("date")
    )

    return df


def get_rsi_values(df):
    """일봉, 주봉, 월봉 RSI 계산"""

    daily = df["close"]

    weekly = daily.resample("W-FRI").last().dropna()
    monthly = daily.resample("ME").last().dropna()

    # 진행 중인 주봉과 월봉은 제외
    latest_date = daily.index[-1]

    if len(weekly) > 0 and weekly.index[-1] > latest_date:
        weekly = weekly.iloc[:-1]

    if len(monthly) > 0 and monthly.index[-1] > latest_date:
        monthly = monthly.iloc[:-1]

    daily_rsi = calculate_rsi(daily)
    weekly_rsi = calculate_rsi(weekly)
    monthly_rsi = calculate_rsi(monthly)

    return {
        "일봉 RSI": daily_rsi.iloc[-1],
        "주봉 RSI": weekly_rsi.iloc[-1] if len(weekly_rsi) else None,
        "월봉 RSI": monthly_rsi.iloc[-1] if len(monthly_rsi) else None
    }


def main():

    api = KiwoomAPI()

    api.get_access_token()

    results = []

    for stock_code, stock_name in STOCKS.items():

        print(f"\n[{stock_name}] 데이터 조회 중...")

        df = get_stock_dataframe(api, stock_code)

        rsi = get_rsi_values(df)

        results.append({
            "종목코드": stock_code,
            "종목명": stock_name,
            "최근 종가": df["close"].iloc[-1],
            "일봉 RSI": round(rsi["일봉 RSI"], 2),
            "주봉 RSI": round(rsi["주봉 RSI"], 2),
            "월봉 RSI": round(rsi["월봉 RSI"], 2)
        })

        print(f"데이터 개수: {len(df)}")
        print(f"최근 거래일: {df.index[-1].date()}")
        print(f"일봉 RSI: {rsi['일봉 RSI']:.2f}")
        print(f"주봉 RSI: {rsi['주봉 RSI']:.2f}")
        print(f"월봉 RSI: {rsi['월봉 RSI']:.2f}")

    result_df = pd.DataFrame(results)

    result_df["일봉 조건"] = result_df["일봉 RSI"] <= 30
    result_df["주봉 조건"] = result_df["주봉 RSI"] <= 30
    result_df["월봉 조건"] = result_df["월봉 RSI"] <= 40

    result_df["3개 조건 동시 충족"] = (
        result_df["일봉 조건"]
        & result_df["주봉 조건"]
        & result_df["월봉 조건"]
    )

    result_df.to_csv(
        "rsi_results.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n========== RSI 분석 결과 ==========")
    print(result_df.to_string(index=False))

    print("\n3개 조건 동시 충족 종목")

    print(
        result_df[result_df["3개 조건 동시 충족"]]["종목명"].tolist()
    )

    print("\n결과 저장 완료: rsi_results.csv")


if __name__ == "__main__":
    main()
