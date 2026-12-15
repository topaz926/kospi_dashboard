import argparse, io, os, sys, time
from datetime import date
import pandas as pd
import requests
from dotenv import load_dotenv
import xml.etree.ElementTree as ET
import yfinance as yf

# 각 사이트별 API KEY를 .env 파일에서 불러온다.
# FRED(세인트루이스 연방은행 경제데이터)는 API 방식이 아니고 키워드 조회 후 CSV 파일을 리턴받아 처리하는 방식이다.

load_dotenv()
ECOS_KEY = os.getenv("ECOS_API_KEY") #한국은행 API KEY
KOSIS_KEY = os.getenv("KOSIS_API_KEY") #통계청 API KEY
DATA_GO_KEY = os.getenv("DATA_GO_KR_API_KEY") #공공데이터 API KEY

# 각 사이트 접속 URL
ECOS_URL = "https://ecos.bok.or.kr/api"
KOSIS_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"
CUSTOMS_URL = "https://apis.data.go.kr/1220000/Itemtrade/getItemtradeList"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


# 기본 지표인 한국 기준금리와 원달러 환율 자료를 한국은행(ECOS)에서 불러오는 기존 코드를 딕셔너리로 정리하한다.
ECOS_SERIES = { 
    "base_rate": ("722Y001", ["0101000"]),             # 한국은행 기준금리(연%)
    "usdkrw": ("731Y004", ["0000001", "0000100"]),     # 원/달러 환율 월평균 (0000001=미국달러, 0000100=평균자료)
}

# 분석용 지표에 대한 한국은행 조회 기준 코드를 딕셔너리에 추가한다.
ECOS_SERIES.update({
    "kospi": ("901Y014", ["1070000"]),                 # KOSPI 지수 월 종가
    "foreigner": ("901Y055", ["S22CC", "VA"]),         # KOSPI 외국인 순매수 월 금액 (백만원)
    "ktb3y": ("721Y001", ["5020000"]),                 # 시장금리(월) 국고채 3년
    "exports": ("901Y118", ["T002"]),                  # 수출입총괄 월 수출금액(천불)
    "cli_cycle": ("901Y067", ["I16E"]),                # 경기종합지수 선행지수 순환변동치(2020=100)
    "ccsi": ("511Y002", ["FME", "99988"]),             # 소비자 심리지수(CSI) 전체
})

# 통계청 CPI(소비자물가지수) 지표 기준코드를 딕셔너리로 저장한다.
KOSIS_SERIES = {
    "cpi": {                      # 소비자물가지수 총지수 (2020=100)
        "orgId": "101",           # 통계청
        "tblId": "DT_1J22003",    # 소비자물가지수(2020=100)
        "itmId": "T",             # 항목 : 지수
        "objL1": "T10",           # 분류1 : 전국
    },
}

# 공공데이터 반도체 수출액 지표 기준 코드를 딕셔너리로 저장한다.
CUSTOMS_SERIES = {
    "semi_exports": "8542",       # 전자집적회로(메모리, 디램, 플래시메모리 등)
}

# FRED 미국 주요 지표에 대한 기준 코드와 일간 데이터 기준으로 월 데이터를 추출하는 방식(월말,월평균)을 딕셔너리로 저장한다.
FRED_SERIES = {
    #"sp500": ("SP500", "last"),       # S&P500, 최대 120개월 데이터만 조회 가능해서 Yahoo Finance에서 수집
    "nasdaq": ("NASDAQCOM", "last"),   # 나스닥 종합
    "vix": ("VIXCLS", "mean"),         # VIX(월평균)
    "us10y": ("DGS10", "mean"),        # 미국채 10년물 금리(월평균)
    "usrec": ("USREC", "last"),        # 미국 경기순환 지표 (0 확장, 1 침체 / 전미경제연구소(NBER))
}

# 필라델피아 반도체 지수 코드와 일간 데이터 기준으로 월 데이터를 추출하는 방식(월말,월평균)을 딕셔너리로 저장한다.
YAHOO_SERIES = {
    "sp500" : ("^SPX", "last"),        # S&P500
    "sox": ("^SOX", "last"),           # 필라델피아 반도체지수 (월말 종가)
    
}

# 한국은행 데이터 수집
def fetch_ecos(stat_code, items, start, end, cycle="M"):
    
    # 주소 경로에 인자를 넣는 방식으로 params 설정이 아니고 인자를 URL과 결합한다.
    # 1회 데이터 조회 단위를 10000개로 설정한다.
    
    item_path = "/".join(items)
    url = f"{ECOS_URL}/StatisticSearch/{ECOS_KEY}/json/kr/1/10000/{stat_code}/{cycle}/{start}/{end}/{item_path}"
    
    res = requests.get(url, timeout=10)
    res.raise_for_status()
    data = res.json()

    if "RESULT" in data:
        r = data["RESULT"]
        raise RuntimeError(f"ECOS {stat_code}: {r.get('CODE')} {r.get('MESSAGE')}")

    rows = data["StatisticSearch"]["row"]
    df = pd.DataFrame(rows)[["TIME", "DATA_VALUE"]]
    df["date"] = pd.to_datetime(df["TIME"], format="%Y%m")
    df["value"] = pd.to_numeric(df["DATA_VALUE"], errors="coerce")
    
    return df[["date", "value"]]

# 통계청 데이터 수집
def fetch_kosis(spec, start, end):
    params = {
        "method": "getList",
        "apiKey": KOSIS_KEY,
        "format": "json",
        "jsonVD": "Y",
        "prdSe": "M",
        "startPrdDe": start,
        "endPrdDe": end,
        "smblChk" : "N",
        **spec,
    }
    
    res = requests.get(KOSIS_URL, params=params, timeout=10)
    res.raise_for_status()
    data = res.json()

    if isinstance(data, dict):
        raise RuntimeError(f"KOSIS {spec.get('tblId')}: {data.get('err')} {data.get('errMsg')}")

    df = pd.DataFrame(data)
    if len(df) == 0:
        raise RuntimeError(f"KOSIS {spec.get('tblId')}: 데이터 없음")
    
    if df["PRD_DE"].duplicated().any():
        print(f"[주의] KOSIS {spec.get('tblId')} 같은 달에 값이 여러 개입니다. objL1/itmId를 확인하세요.")
        print(df[["C1_NM", "ITM_NM"]].drop_duplicates().head(10).to_string())
    df["date"] = pd.to_datetime(df["PRD_DE"], format="%Y%m")
    df["value"] = pd.to_numeric(df["DT"], errors="coerce")
    
    return df[["date", "value"]].drop_duplicates("date")

# 공공 데이터 관세청 수출입 품목(반도체) 수집
# 최대 조회 기간 1년이기 때문에 For문을 이용하여 전체 기간을 1년 단위로 끊어서 반복 조회한다
# 조회 결과에 하위품목까지 나와서 월별 합계를 Groupby로 구한다. 
# 결과값이 XML로 오기 때문에 별도의 라이브러리(xml)를 설치하여 이용한다.

def fetch_customs(hs, start, end): 
    rows = []
    
    for y in range(int(start[:4]), int(end[:4]) + 1):
        params = {
            "ServiceKey": DATA_GO_KEY, "strtYymm" : max(start, f"{y}01"), "endYymm" : min(end, f"{y}12"), "hsSgn" : hs
        }
        res = requests.get(CUSTOMS_URL, params=params, timeout=20)
        res.raise_for_status()
        root = ET.fromstring(res.text)
        code = root.findtext(".//resultCode")
        if code not in (None, "00"):
            raise RuntimeError(f"관세청 {hs}: {code} {root.findtext('.//resultMsg')}")
        rows += [{c.tag: c.text for c in item} for item in root.iter("item")]
        time.sleep(0.3)

    df = pd.DataFrame(rows)
    if df.empty:
        raise RuntimeError(f"관세청 {hs}: 데이터 없음")

    df = df[~(df['year']=='총계')]
    df["date"] = pd.to_datetime(df["year"], format="%Y.%m")
    df["value"] = pd.to_numeric(df["expDlr"], errors="coerce")/1e3 #수출금액(달러) 천달러로 변환
    
    return df.groupby("date")["value"].sum()

    
# FRED 데이터 수집
# 일간 데이터 수집 후 월말 또는 월간평균으로 데이터로 저장
# 결과값이 CSV 형태로 오기 때문에 바로 데이터 프레임으로 변환한다. 
    
def fetch_fred(series_id, how, start, end):
    last_day = pd.Period(f"{end[:4]}-{end[4:]}").days_in_month
    params = {"id": series_id, "cosd": f"{start[:4]}-{start[4:]}-01", "coed": f"{end[:4]}-{end[4:]}-{last_day}"}
    res = requests.get(FRED_URL, params=params, timeout=20)
    res.raise_for_status()
    
    df = pd.read_csv(io.StringIO(res.text))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    # 일간 데이터 기준을 월간 데이터로 변형하고 월말 값 또는 평균값으로 매핑한다.
    df = df.dropna().set_index("date")["value"].resample("MS")
    df = df.last() if how == "last" else df.mean()
    
    return df.dropna()

# Yahoo Finance 수집을 위해 yfinance 라이브러리 사용한다.
# 일간 데이터 수집한 후 월말 데이터 저장
# 조회 시작일자, 끝일자의 날짜 형식을 YYYY-MM-DD 형식으로 변환한다.
    
def fetch_yahoo(ticker, how, start, end):
    s_date = f"{start[:4]}-{start[4:]}-01"
    e_date = pd.Period(end, freq="M").end_time.strftime("%Y-%m-%d")
    price = yf.Ticker(ticker).history(start=s_date, end=e_date, auto_adjust=False)
    if price is None or price.empty:
        raise RuntimeError(f"Yahoo {ticker}: 데이터 없음")

    close = price["Close"].dropna()
    close.index = close.index.tz_localize(None)
    close = close.resample("MS")
    close = close.last() if how == "last" else close.mean()
    
    return close.dropna()

frames = {}
start = "199101"
end = "202611"

# 자료를 수집하면서 자료별 전체 데이터 길이를 출력해서 자료별로 차이가 있는지 모니터링 한다.
# 일부 자료는 끝 조회 기준월 자료로 수집되지 않아서 결측 처리된다.

for name, (code, items) in ECOS_SERIES.items():
    try:
        frames[name] = fetch_ecos(code, items, start, end).set_index("date")["value"]
        print(f"[ECOS] {name:10s} {len(frames[name])}개월")
    except Exception as e:
        print(f"[ECOS] {name:10s} 실패 → {e}")
    time.sleep(0.3)

for name, spec in KOSIS_SERIES.items():
    try:
        frames[name] = fetch_kosis(spec, start, end).set_index("date")["value"]
        print(f"[KOSIS] {name:10s} {len(frames[name])}개월")
    except Exception as e:
        print(f"[KOSIS] {name:10s} 실패 → {e}")
    time.sleep(0.3)

for name, hs in CUSTOMS_SERIES.items():
    try:
        frames[name] = fetch_customs(hs, start, end)
        print(f"[관세청] {name:10s} {len(frames[name])}개월")
    except Exception as e:
        print(f"[관세청] {name:10s} 실패 → {e}")

for name, (sid, how) in FRED_SERIES.items():
    try:
        frames[name] = fetch_fred(sid, how, start, end)
        print(f"[FRED] {name:10s} {len(frames[name])}개월")
    except Exception as e:
        print(f"[FRED] {name:10s} 실패 → {e}")
    time.sleep(0.3)

for name, (ticker, how) in YAHOO_SERIES.items():
    try:
        frames[name] = fetch_yahoo(ticker, how, start, end)
        print(f"[Yahoo] {name:10s} {len(frames[name])}개월")
    except Exception as e:
        print(f"[Yahoo] {name:10s} 실패 → {e}")
    time.sleep(0.3)


if not frames:
    sys.exit("수집된 지표가 없습니다.")    
df = pd.DataFrame(frames).sort_index()        
df.index.name = "date"

# CPI 전년동월비(%)(물가상승률) 지표를 추가로 생성한다.
# 직전 12개월 데이터와 비교하기 때문에 처음 12개 행에서 결측치가 발생한다.

for col in ["cpi", "semi_exports", "exports"]:
    df[f"{col}_yoy"] = (df[col].pct_change(12, fill_method=None) * 100).round(2)


# 결측치(미수집 및 물가상승률 생성에 따른 결측치)를 제거하고 csv 파일로 저정한다.
df = df.dropna()
df.to_csv("data/indicators_monthly.csv", encoding="utf-8-sig")

