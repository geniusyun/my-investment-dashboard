
import pandas as pd

from utils.database import (
    init_db,
    save_stock_list,
    get_stock_list,
    save_price_data,
    get_price_data
)


def main():

    print("1. 데이터베이스 초기화")

    init_db()

    print("2. stock_list.csv 읽기")

    df = pd.read_csv(
        "stock_list.csv",
        dtype=str
    )

    print("CSV 종목 수:", len(df))

    print("3. SQLite DB에 종목 목록 저장")

    saved_count = save_stock_list(df)

    print("저장된 종목 수:", saved_count)

    print("4. DB에서 종목 목록 불러오기")

    stocks = get_stock_list()

    print("DB 종목 수:", len(stocks))

    print("\n종목 목록 상위 10개")

    print(stocks.head(10).to_string(index=False))

    print("\n데이터베이스 저장 테스트 완료")
    
    print("\n5. 삼성전자 주가 데이터 저장")

    price_df = pd.read_csv("samsung_daily.csv")

    saved_prices = save_price_data(
        "005930",
        price_df
    )

    print("저장된 주가 데이터:", saved_prices)

    print("\n6. DB에서 삼성전자 주가 데이터 조회")

    saved_df = get_price_data("005930")

    print("DB에 저장된 삼성전자 데이터:", len(saved_df))

    print(saved_df.tail(5).to_string())


if __name__ == "__main__":
    main()
