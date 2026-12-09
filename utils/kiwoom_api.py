
import os
import requests

from dotenv import load_dotenv


# 프로젝트의 .env 파일 로드
load_dotenv()


class KiwoomAPI:

    def __init__(self):

        self.app_key = os.getenv("KIWOOM_APP_KEY")
        self.secret_key = os.getenv("KIWOOM_SECRET_KEY")

        self.base_url = os.getenv(
            "KIWOOM_BASE_URL",
            "https://api.kiwoom.com"
        )

        self.access_token = None

    def get_access_token(self):

        if not self.app_key or not self.secret_key:
            raise ValueError(
                ".env 파일의 키움 인증정보를 확인하세요."
            )

        url = f"{self.base_url}/oauth2/token"

        headers = {
            "Content-Type": "application/json;charset=UTF-8"
        }

        body = {
            "grant_type": "client_credentials",
            "appkey": self.app_key,
            "secretkey": self.secret_key
        }

        response = requests.post(
            url,
            headers=headers,
            json=body,
            timeout=15
        )

        response.raise_for_status()

        result = response.json()

        token = result.get("token")

        if not token:
            raise RuntimeError(
                f"토큰 발급 실패: {result}"
            )

        self.access_token = token

        return {
            "success": True,
            "expires_dt": result.get("expires_dt"),
            "token_type": result.get("token_type")
        }

    
    def get_daily_chart(self, stock_code, base_date=None):
        """
        국내 주식 일봉 데이터 조회
        """

        from datetime import datetime

        if not self.access_token:
            raise ValueError("먼저 API 인증을 진행하세요.")

        if base_date is None:
            base_date = datetime.now().strftime("%Y%m%d")

        url = f"{self.base_url}/api/dostk/chart"

        headers = {
            "Content-Type": "application/json;charset=UTF-8",
            "authorization": f"Bearer {self.access_token}",
            "api-id": "ka10081"
        }

        body = {
            "stk_cd": stock_code,
            "base_dt": base_date,
            "upd_stkpc_tp": "1"
        }

        response = requests.post(
            url,
            headers=headers,
            json=body,
            timeout=20
        )

        response.raise_for_status()

        result = response.json()

        if result.get("return_code", 0) != 0:
            raise RuntimeError(
                f"키움 API 오류: {result.get('return_msg')}"
            )

        chart_data = result.get(
            "stk_dt_pole_chart_qry", []
        )

        return chart_data

    
    def get_stock_list(self, market_type):
        """코스피 또는 코스닥 전체 종목 목록 조회"""

        import time

        if not self.access_token:
            raise ValueError("먼저 API 인증을 진행하세요.")

        url = f"{self.base_url}/api/dostk/stkinfo"

        stocks = []
        cont_yn = ""
        next_key = ""

        # 연속조회 최대 10회
        for page in range(10):

            headers = {
                "Content-Type": "application/json;charset=UTF-8",
                "authorization": f"Bearer {self.access_token}",
                "api-id": "ka10099"
            }

            if cont_yn:
                headers["cont-yn"] = cont_yn

            if next_key:
                headers["next-key"] = next_key

            body = {
                "mrkt_tp": str(market_type)
            }

            response = requests.post(
                url,
                headers=headers,
                json=body,
                timeout=20
            )

            print("HTTP 상태 코드:", response.status_code)
            print("응답 내용:", response.text[:2000])

            response.raise_for_status()

            result = response.json()

            print("응답 컬럼:", result.keys())

            if result.get("return_code") not in (None, 0, "0"):
                raise RuntimeError(
                    f"종목 목록 조회 오류: {result.get('return_msg')}"
                )

            page_stocks = result.get("list", [])

            if isinstance(page_stocks, list):
                stocks.extend(page_stocks)

            # 다음 페이지 존재 여부 확인
            cont_yn = response.headers.get("cont-yn", "")
            next_key = response.headers.get("next-key", "")

            if cont_yn != "Y":
                break

            time.sleep(0.25)

        return stocks


