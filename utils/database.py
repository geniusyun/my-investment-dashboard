
import sqlite3
import pandas as pd
from contextlib import contextmanager
from pathlib import Path


# 프로젝트 최상위 폴더 기준 DB 경로
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "investment.db"


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """필요한 테이블 생성"""

    with get_connection() as conn:

        # 종목 목록 테이블
        conn.execute("""
            CREATE TABLE IF NOT EXISTS stocks (
                stock_code TEXT PRIMARY KEY,
                stock_name TEXT NOT NULL,
                market TEXT,
                stock_state TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 일봉 주가 데이터 테이블
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_prices (
                stock_code TEXT NOT NULL,
                date TEXT NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL NOT NULL,
                volume REAL,
                PRIMARY KEY (stock_code, date)
            )
        """)

        conn.commit()


def save_stock_list(df):
    """종목 목록을 DB에 저장"""

    data = df.copy()

    # 키움 API 응답 필드명 차이 대응
    rename_map = {
        "code": "stock_code",
        "stk_cd": "stock_code",
        "name": "stock_name",
        "stk_nm": "stock_name",
        "state": "stock_state",
        "marketName": "market"
    }

    data = data.rename(columns=rename_map)

    required = ["stock_code", "stock_name"]

    if not all(col in data.columns for col in required):
        raise ValueError(
            f"종목코드 또는 종목명이 없습니다. 현재 컬럼: {list(data.columns)}"
        )

    if "시장" in data.columns:
        data["market"] = data["시장"]

    if "market" not in data.columns:
        data["market"] = None

    if "stock_state" not in data.columns:
        data["stock_state"] = None

    data["stock_code"] = (
        data["stock_code"].astype(str).str.zfill(6)
    )

    data = data[
        ["stock_code", "stock_name", "market", "stock_state"]
    ].drop_duplicates(subset=["stock_code"])

    records = [
        tuple(
            None if pd.isna(value)
            else value.item() if hasattr(value, "item")
            else value
            for value in row
        )
        for row in data.itertuples(index=False, name=None)
    ]

    with get_connection() as conn:
        conn.executemany("""
            INSERT INTO stocks (
                stock_code, stock_name, market, stock_state
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(stock_code) DO UPDATE SET
                stock_name = excluded.stock_name,
                market = excluded.market,
                stock_state = excluded.stock_state,
                updated_at = CURRENT_TIMESTAMP
        """, [tuple(row) for row in records])

        conn.commit()

    return len(data)


def get_stock_list(market=None):
    """DB에서 종목 목록 조회"""

    query = """
        SELECT stock_code, stock_name, market, stock_state
        FROM stocks
    """

    params = []

    if market:
        query += " WHERE market = ?"
        params.append(market)

    query += " ORDER BY stock_code"

    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


def save_price_data(stock_code, df):
    """종목의 일봉 데이터를 DB에 저장"""

    data = df.copy()

    if data.index.name == "date":
        data = data.reset_index()

    data["date"] = pd.to_datetime(
        data["date"], errors="coerce"
    ).dt.strftime("%Y-%m-%d")

    data["stock_code"] = str(stock_code).zfill(6)

    for col in ["open", "high", "low", "close", "volume"]:
        if col not in data.columns:
            data[col] = None

    data = data[
        [
            "stock_code", "date",
            "open", "high", "low", "close", "volume"
        ]
    ].dropna(subset=["date", "close"])

    records = [
            tuple(
                None if pd.isna(value)
                else value.item() if hasattr(value, "item")
                else value
                for value in row
            )
            for row in data.itertuples(index=False, name=None)
        ]

    with get_connection() as conn:
        conn.executemany("""
            INSERT INTO daily_prices (
                stock_code, date, open, high, low, close, volume
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(stock_code, date) DO UPDATE SET
                open = excluded.open,
                high = excluded.high,
                low = excluded.low,
                close = excluded.close,
                volume = excluded.volume
        """, [tuple(row) for row in records])

        conn.commit()

    return len(data)


def get_price_data(stock_code):
    """DB에서 종목의 일봉 데이터 조회"""

    query = """
        SELECT date, open, high, low, close, volume
        FROM daily_prices
        WHERE stock_code = ?
        ORDER BY date
    """

    with get_connection() as conn:
        df = pd.read_sql_query(
            query,
            conn,
            params=[str(stock_code).zfill(6)]
        )

    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")

    return df
