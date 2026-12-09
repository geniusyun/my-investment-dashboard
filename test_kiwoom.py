
from utils.kiwoom_api import KiwoomAPI


try:
    api = KiwoomAPI()

    result = api.get_access_token()

    print("================================")
    print("키움증권 API 인증 테스트")
    print("================================")

    print("인증 결과:", "성공" if result["success"] else "실패")
    print("토큰 유형:", result["token_type"])
    print("토큰 만료일:", result["expires_dt"])

    print("================================")

except Exception as e:
    print("API 인증 오류:", str(e))
