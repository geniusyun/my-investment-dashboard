
import time
import pandas as pd

from utils.kiwoom_api import KiwoomAPI
from utils.database import (
    init_db,
    get_stock_list,
    save_price_data,
    get_price_data
)


# None이면 전체 종목 수집
MAX_STOCKS = None

# 기존 DB에 데이터가 있는 종목은 건너뛰기
SKIP_EXISTING = True

# API 요청 간격
REQUEST_INTERVAL = 0.3

# 실패 시 재시도 횟수
MAX_RETRIES = 3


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

    init_db()

    print("1. DB에서 전체 종목 목록 조회")

    stocks = get_stock_list()

    if stocks.empty:
        print("종목 목록이 없습니다.")
        print("먼저 test_database.py를 실행하세요.")
        return

    if MAX_STOCKS is not None:
        stocks = stocks.head(MAX_STOCKS)

    print("전체 대상 종목:", len(stocks))

    print("\n2. 키움 API 인증")

    api = KiwoomAPI()
    api.get_access_token()

    print("인증 성공")

    success_count = 0
    skip_count = 0
    fail_count = 0

    failures = []

    total = len(stocks)
    start_time = time.time()

    print("\n3. 전체 종목 데이터 수집 시작")

    for index, row in enumerate(
        stocks.itertuples(index=False),
        start=1
    ):

        stock_code = str(row.stock_code).zfill(6)
        stock_name = row.stock_name

        # 기존 데이터가 있다면 건너뛰기
        if SKIP_EXISTING:

            existing = get_price_data(stock_code)

            if not existing.empty:
                skip_count += 1

                print(
                    f"[{index}/{total}] "
                    f"{stock_name}: 기존 데이터 존재, 건너뜀"
                )

                continue

        print(
            f"\n[{index}/{total}] "
            f"{stock_name}({stock_code}) 수집 중..."
        )

        collected = False

        for attempt in range(1, MAX_RETRIES + 1):

            try:

                chart = api.get_daily_chart(stock_code)

                df = convert_chart_to_dataframe(chart)

                if df.empty:
                    raise ValueError("조회된 주가 데이터가 없습니다.")

                saved_count = save_price_data(
                    stock_code,
                    df
                )

                success_count += 1
                collected = True

                print(
                    f"성공 | 데이터 {len(df)}개 | "
                    f"DB 저장 {saved_count}개"
                )

                break

            except Exception as e:

                print(
                    f"실패 ({attempt}/{MAX_RETRIES}): {e}"
                )

                if attempt < MAX_RETRIES:
                    time.sleep(attempt * 2)

        if not collected:

            fail_count += 1

            failures.append({
                "종목코드": stock_code,
                "종목명": stock_name
            })

        # 다음 API 요청 전 대기
        time.sleep(REQUEST_INTERVAL)

        # 진행 상황 출력
        elapsed = time.time() - start_time
        processed = success_count + fail_count + skip_count

        print(
            f"진행: {processed}/{total} | "
            f"성공: {success_count} | "
            f"건너뜀: {skip_count} | "
            f"실패: {fail_count} | "
            f"경과 시간: {elapsed / 60:.1f}분"
        )

    print("\n========== 최종 수집 결과 ==========")
    print("전체 대상:", total)
    print("신규 수집 성공:", success_count)
    print("기존 데이터 건너뜀:", skip_count)
    print("수집 실패:", fail_count)

    if failures:

        failure_df = pd.DataFrame(failures)

        failure_df.to_csv(
            "failed_stocks.csv",
            index=False,
            encoding="utf-8-sig"
        )

        print("\n실패 종목 목록: failed_stocks.csv")

    print("\n전체 수집 작업 종료")


if __name__ == "__main__":
    main()
