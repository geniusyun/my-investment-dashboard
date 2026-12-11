# My Investment Dashboard

Streamlit 기반 한국어 투자 지표 대시보드입니다. 현재 미국 국채금리를 FRED에서 가져오며, RSI 조회는 키움증권 API를 사용합니다.

## 로컬 실행

Python 3.10 이상을 권장합니다.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

프로젝트 루트에 `.env` 파일을 만들고 필요한 키를 설정하세요.

```dotenv
FRED_API_KEY=발급받은_FRED_API_키
KIWOOM_APP_KEY=발급받은_키움_앱_키
KIWOOM_SECRET_KEY=발급받은_키움_시크릿
KIWOOM_BASE_URL=https://api.kiwoom.com
```

앱 실행:

```powershell
streamlit run app.py
```

## 공개 배포 준비 상태

- 미국 국채금리: FRED API 키가 필요합니다. 호스팅 환경의 비밀 변수로 `FRED_API_KEY`를 등록해야 합니다.
- RSI 종목 검색: 현재 앱 서버가 키움 개인 인증정보로 요청을 수행합니다. 공개 배포 전에 키움 API의 상업적 이용, 재배포, 호출량 조건을 확인하고, 개인 계정 키를 공개 서비스의 공용 데이터 소스로 사용해도 되는지 확인해야 합니다.
- 공포·탐욕 지수: 데이터 연동 전입니다.
- 주가 데이터: 이용자에게 제공 가능한 권리를 가진 공급원 및 갱신 구조가 아직 정해지지 않았습니다.

현재 상태 그대로는 공개 서비스 운영 준비가 끝난 것이 아닙니다. 대규모 공개 시 개인용 키움 인증정보를 앱 요청마다 사용하는 방식은 호출량 제한과 계정 운영 측면에서 적합하지 않을 수 있습니다. 공개용 데이터 공급원과 이용 조건을 확정한 뒤, 예약 수집 및 캐시/공용 저장소 구조를 정하고 앱 화면은 그 공용 데이터를 읽도록 전환해야 합니다.

## 운영 전 확인 항목

1. 주가 및 지표 데이터의 재배포·상업적 이용 권한과 표시 요건 확인
2. 개인 API 인증정보 대신 공개 운영용 자격증명 및 안전한 비밀 변수 설정
3. 데이터 수집 주기, 최신 관측 시각, 오류 시 대체 표시 정책 마련
4. 공개 서비스용 영구 저장소 선택 (현재 SQLite 파일은 단일 인스턴스 개발용)
5. 투자 판단 보조 정보임을 명시하고 지표 산식, 출처, 지연 시각을 화면에 표시
6. 개인정보를 수집하기 전 필요한 목적·보관·삭제 안내와 동의 절차 설계
7. 광고를 추가할 때 광고 네트워크 정책과 관련 법규, 투자정보와 광고의 구분 검토

## 공개 웹사이트 (`site/`, 광고 수익용)

Streamlit 앱과 별개로, 검색 노출·광고 게재에 맞춘 정적 사이트입니다. API 키는 빌드 단계에서만 쓰이고 사이트에는 결과 JSON만 올라갑니다.

- `build_site.py`: FRED(미국 금리·기준금리), 한국은행 ECOS(한국 기준금리, 선택), ECB 환율(Frankfurter), Alternative.me(암호화폐 공포·탐욕)를 받아 `site/data/macro.json` 생성. 코스피·코스닥 등 한국거래소 데이터는 상업적 이용에 한국거래소 승인이 필요해 쓰지 않음
- `site/`: 대시보드·금리·환율·가이드·소개·개인정보처리방침 페이지, `robots.txt`, `sitemap.xml`, `ads.txt`
- `.github/workflows/deploy-site.yml`: 매일 08:30 KST 데이터 갱신 후 GitHub Pages 배포

로컬 미리보기:

```powershell
python build_site.py
python -m http.server 8080 -d site
```

`http://localhost:8080/?adpreview` 로 접속하면 광고 슬롯 위치가 점선으로 표시됩니다.

공개 전 교체할 값: `example.com`(모든 HTML의 canonical, `sitemap.xml`, `robots.txt`), `contact@example.com`, 사이트 이름 "마켓보드", AdSense 게시자 ID(`ca-pub-XXXXXXXXXXXXXXXX`, `ads.txt`).

## 비밀정보

`.env`와 데이터베이스 파일은 저장소에 올리지 않습니다. 키를 소스 코드, 로그, 화면에 출력하지 말고, 배포 환경이 제공하는 비밀 변수 저장소를 사용하세요. 키가 저장소에 노출된 적이 있다면 해당 키를 폐기하고 재발급하세요.
