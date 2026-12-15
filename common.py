import platform
from pathlib import Path

import pandas as pd
import seaborn as sns
import streamlit as st

DATA_PATH = Path("data/indicators_monthly.csv")

# 컬럼별 라벨 : 지표이름 및 단위 수기 설정
COLUMN_LABELS = {
    "base_rate": ("기준금리", "%"),
    "usdkrw": ("원/달러 환율", "원"),
    "cpi": ("소비자물가지수", "2020=100"),
    "cpi_yoy": ("소비자물가 상승률", "%"),
    "exports": ("수출액", "천달러"),
    "exports_yoy": ("수출 증가율", "%"),
    "kospi": ("KOSPI", "pt"),
    "foreigner": ("외국인순매수", "백만원"),
    "ktb3y": ("국고채 3년물", "%"),
    "semi_exports": ("반도체수출액", "천달러"),
    "semi_exports_yoy": ("반도체수출 증가율", "%"),
    "cli_cycle": ("경기선행지수 순환변동치", "2020=100"),
    "ccsi": ("소비자심리지수", "pt"),
    "sp500": ("미국 S&P500", "pt"),
    "nasdaq": ("나스닥 종합", "pt"),
    "vix": ("VIX", "pt"),
    "us10y": ("미국채 10년물", "%"),
    "sox": ("필라델피아 반도체지수", "pt"),
    "usrec": ("미국 경기순환지표", "0/1"),    
}

# 지표 이름과 단위를 컬럼별 라벨에서 추출해서 딕셔너리로 저장 (컴프리핸션 이용)
UNITS = {name: unit for name, unit in COLUMN_LABELS.values()}

# 시스템 환경을 확인하고 적용 폰트를 설정
# 기본 시스템:폰트명 딕셔너리에서 get 함수로 해당 폰트 찾고, 없으면 "NanumGothic"을 반환
# seaborn 테마 설정으로 스타일과 폰트, 음수값 표현 설정

def setup_font():
    font = {"Windows": "Malgun Gothic", "Darwin": "AppleGothic"}.get(platform.system(), "NanumGothic")
    sns.set_theme(style="whitegrid", font=font, rc={"axes.unicode_minus": False})

@st.cache_data

# csv 파일을 불러와서 date 열을 날짜·시간형(datetime64)으로 파싱(변환) 변경하면서 인덱슽 처리한다.
# 컬럼명을 COLUMN_LABELS을 이용해서 지표이름으로 변경한다.

def read_csv(path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"], index_col="date", encoding="utf-8-sig")
    rename = {eng:kor for eng, (kor, unit) in COLUMN_LABELS.items()}  
    return df.rename(columns=rename)


def load_data() -> pd.DataFrame:
    if not DATA_PATH.exists():
        st.error("data/indicators_monthly.csv 파일이 없습니다.")
        st.stop()
    return read_csv(DATA_PATH)
