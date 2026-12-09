
import time
import pandas as pd

from utils.kiwoom_api import KiwoomAPI
from utils.database import (
    init_db,
    get_stock_list,
    save_price_data,
    get_price_data
)


# 처음에는 10개 종목만 테스트
MAX_STOCKS = 10

# API 호출 간격: 초당 5회 제한을 고려해 여유 있게 설정
REQUEST_INTERVAL = 0.3


def to_number(value):

    if value is None:
        return None

    return pd.to_numeric(
        str(value).replace(",", "").replace("+", "").strip(),
        errors="coerce"
    )


def convert_chart_to_dataframe(chart):

    if not chart:
        return pd.DataFrame()

    df = pd.DataFrame(chart)

    df = df.rename(columns={
        "dt": "date",
        "cur_prc": "close",
        "open_pric": "open",
        "high_pric": "high",
        "low_pric": "low",
        "trde_qty": "volume"
    })

    if not {"date", "close"}.issubset(df.columns):
        raise ValueError(
            f"예상하지 못한 API 응답 컬럼: {list(df.columns)}"
        )

    df["date"] = pd.to_datetime(
        df["date"],
        format="%Y%m%d",
        errors="coerce"
    )

    for col in ["close", "open", "high", "low", "volume"]:

        if col in df.columns:
            df[col] = df[col].map(to_number).abs()

    df = (
        df.dropna(subset=["date", "close"])
        .sort_values("date")
        .drop_duplicates(subset=["date"])
        .set_index("date")
    )

    return df


def main():

    print("1. 데이터베이스 초기화")
    init_db()

    print("\n2. DB에서 종목 목록 불러오기")

    stocks = get_stock_list()

    if stocks.empty:
        print("종목 목록이 없습니다. 먼저 test_database.py를 실행하세요.")
        return

    print("전체 등록 종목:", len(stocks))

    # 테스트를 위해 10개만 선택
    targets = stocks.head(MAX_STOCKS)

    print("이번 테스트 대상:", len(targets))

    print("\n3. 키움 API 인증")

    api = KiwoomAPI()
    api.get_access_token()

    print("인증 성공")

    success_count = 0
    fail_count = 0

    print("\n4. 종목별 일봉 데이터 수집 시작")

    for index, row in enumerate(
        targets.itertuples(index=False),
        start=1
    ):

        stock_code = str(row.stock_code).zfill(6)
        stock_name = row.stock_name

        print(
            f"\n[{index}/{len(targets)}] "
            f"{stock_name}({stock_code}) 조회 중..."
        )

        try:

            chart = api.get_daily_chart(stock_code)

            df = convert_chart_to_dataframe(chart)

            if df.empty:
                print("조회된 주가 데이터가 없습니다.")
                fail_count += 1
                continue

            saved_count = save_price_data(
                stock_code,
                df
            )

            success_count += 1

            print("수집 데이터:", len(df))
            print("DB 저장 데이터:", saved_count)
            print("최근 거래일:", df.index[-1].date())
            print("최근 종가:", df["close"].iloc[-1])

        except Exception as e:

            fail_count += 1

            print("수집 실패:", str(e))

        # 다음 API 요청 전 대기
        if index < len(targets):
            time.sleep(REQUEST_INTERVAL)

    print("\n========== 수집 결과 ==========")
    print("성공:", success_count)
    print("실패:", fail_count)

    print("\n5. DB 저장 결과 확인")

    for row in targets.itertuples(index=False):

        stock_code = str(row.stock_code).zfill(6)
        stock_name = row.stock_name

        saved_df = get_price_data(stock_code)

        if not saved_df.empty:
            print(
                f"{stock_name}: "
                f"{len(saved_df)}개 데이터 저장 확인"
            )

    print("\n자동 수집 테스트 완료")


if __name__ == "__main__":
    main()
