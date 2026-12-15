"""
코스피 및 지표 비교 분석

1) 월간 변화 만들기 : 코스피와 각 지표의 전월 대비 변화율, 코스피의 경우는 수익률이라고 할 수 있음 
2) 같은 달 비교    : 코스피 수익률과 지표 변화율의 상관관계를 탐색 (상관계수, 같은 방향의 비율 등)
3) 지표의 코스피 선행 탐색 : 지표의 변화(오르고 내리고) 이후에 코스피가 같은 방향으로 수익/손실을 냈는지 탐색

전문적인 회귀분석 등 전문적인 통계분석은 향후 과제로 추진 예정
"""
import numpy as np
import pandas as pd

TARGET = "KOSPI"
# 지표별 단위에 따라 월간 변화를 설정하는 방식을 정의한다.
#   "pct"  : 전월 대비 변화율(%)   → 주가, 환율 등
#   "diff" : 지난달 대비 차이      → 금리(%), 증가율(%), 특정시점대비 비율값 처럼 이미 비율인 값
#   "level": 값 그대로           → 외국인 순매수처럼 이미 '한 달 동안의 흐름'인 값
HOW = {
    "기준금리": "diff",
    "원/달러 환율": "pct",
    "외국인순매수": "level",
    "국고채 3년물": "diff",
    "수출 증가율": "diff",
    "반도체수출 증가율": "diff",
    "경기선행지수 순환변동치": "diff",
    "소비자심리지수": "diff",
    "소비자물가 상승률": "diff",
    "나스닥 종합": "pct",
    "VIX": "diff",
    "미국채 10년물": "diff",
    "미국 S&P500": "pct",
    "필라델피아 반도체지수": "pct",    
}

# 화면에 보여주는 지표별 요약 설명
NOTE = {
    "필라델피아 반도체지수": "미국 반도체 기업 주가",
    "나스닥 종합": "미국 기술주 주가",
    "미국 S&P500": "미국 대표 주가지수",
    "원/달러 환율": "월/달러 환율은 오르면 원화 약세를 의미",
    "VIX": "미국 증시 '공포지수'",
    "외국인순매수": "외국인의 코스피 시장 순매수 금액",
    "경기선행지수 순환변동치": "몇 달 뒤 경기를 미리 보여 주려고 만든 지수",
    "반도체수출 증가율": "반도체 수출 전년 대비 증가율(%)",
    "수출 증가율": "전체 수출 전년 대비 증가율(%)",
    "소비자심리지수": "소비자가 느끼는 경기에 대한 심리지수",
    "국고채 3년물": "국내 시장금리",
    "미국채 10년물": "미국 시장금리",
    "기준금리": "한국은행 기준금리",
    "소비자물가 상승률": "물가 상승률(%)",
}

def monthly_changes(wide: pd.DataFrame) -> pd.DataFrame:
    # wide는 대시보드 화면 상에서 사용자가 설정한 기간으로 추출한 경제지표 데이터 프레임
    out = pd.DataFrame(index=wide.index)
    out["KOSPI"] = wide["KOSPI"].pct_change() * 100
    for name, how in HOW.items():
        if name not in wide.columns:
            continue
        s = wide[name]
        # 지표 단위가 pct인 경우, 전월대비 변화율(%) 산출하고
        # 지표 자체가 비율인 경우는 차이를 산출한다.
        # 외국인순매수는 그대로 사용하되, 단위를 당초 백만원 단위에서 조원 단위로 변경
        if how == "pct":
            out[name] = s.pct_change() * 100
        elif how == "diff":
            out[name] = s.diff()
        else:
            out[name] = s / 1e6 if name == "외국인순매수" else s  # 백만원 → 조원
    return out


def compare(changes: pd.DataFrame, name: str, lag: int = 0) -> dict:
    # change는 설정 기간의 코스피 및 경제지표 데이터를 가지고 monthly_changes 함수로 지표별 변화율(수익률)을 구해서 반환받은 데이터 프레임
    # 지표와 코스피와 비교. lag=1이면 '지표의 전월 변화'와 '코스피 금월 수익률'을 비교
    # lag =0 이면 '지표의 금월 변화'와 '코스피 금월 수익률'을 비교
    # 전월 지표 비교 시, 첫 행에서 결측값이 나오므로 결측행은 dropna()로 삭제
    pair = pd.DataFrame({"x": changes[name].shift(lag), "k": changes["KOSPI"]}).dropna()

    # 기준금리 같이 몇 개월 이상 변화가 없는 경우, 상관계수와 변화의 일치율을 게산할 떄 왜곡이 생길 수 있어 삭제
    pair = pair[pair["x"] != 0]                        
    # 12개월 미만의 자료로는 통계적 의미가 없다고 판단해서 빈 딕셔너리를 반환
    if len(pair) < 12:
        return {}

    # 지표와 코스피 변화율 간의 상관계수를 산출하고 값이 0보다 크거나 같으면 '같은 방향', 0보다 작으면 '반대방향'으로 판단한다.
    corr = pair["x"].corr(pair["k"])
    relation = "같은방향" if corr >= 0 else "반대방향"

    # 방향성에 대한 일치율을 구한다. 방향이 같은 경우 True로 판단하고 True의 평균(비율), 
    # 방향이 다른 경우 False의 평균(비유) 단, False는 0이므로 계산 시 not을 붙인다.
    # 여기서 np.sign은 양수면 1, 음수면 -1, 0이면 0을 반환하는 함수
    
    # 시기별로 방향성 확인
    same = np.sign(pair["x"]) == np.sign(pair["k"])

    # 상관계수가 0보다 크거나 같으면 같은 방향의 건수 비율, 상관계수가 0보다 작으면 반대 방행의 건수 비율을
    # 산출하여 일치율을 게산한다.
    match = same.mean() if corr >= 0 else (~same).mean()

    # 지표 변화율이 양수일 때, 코스피 수익률 값과 변화율이 음수일 때 코스피 수익률 값을 각각 up, down에 저장
    up, down = pair[pair["x"] > 0]["k"], pair[pair["x"] < 0]["k"]

    return {
        "지표": name,
        "상관계수": corr,
        "관계": relation,
        "방향 일치율": match,            
        "지표 상승월의 코스피 수익 평균(%)": up.mean(), # 지표 변화율 양수일 때 전체 코스피 수익률 평균
        "지표 하락월의 코스피 수익 평균(%)": down.mean(), # 지표 변화율 음수일 대, 전체 코스피 수익률 평균
        "지표 상승월의 코스피 상승 비중": (up > 0).mean(), # 지표 변화율 양수일 때, 코스피 수익률 양수(+)인 경우에 해당하는 비중
        "지표 하락월의 코스피 하락 비중": (down > 0).mean(), # 지표 변화율 음수일 때, 코스피 수익률 음수(-)인 경우에 해당하는 비중
        "개월 수": len(pair),
    }


MIN_MONTHS = 60  # 변화가 있던 달이 적은 지표는 제외

def summary(changes: pd.DataFrame, lag: int = 0) -> pd.DataFrame:
    # change는 설정 기간의 코스피 및 경제지표 데이터를 가지고 monthly_changes 함수로 지표별 변화율(수익률)을 구해서 반환받은 데이터 프레임
    # KOSPI 컬럼을 제외한 지표(컬럼)를 하나씩 꺼내서 compare 함수를 통해 KOSPI와 비교한 결과 딕셔너리를
    # rows 리스트에 담고, 지표별로 compare 결과 행이 60(개월) 이상인 경우만 추출해서 table 데이터 프레임으로 만들고
    # 상관계수(양수, 음수 상관없이)가 큰 순으로 정렬하여 반환한다.

    rows = [compare(changes, c, lag) for c in changes.columns if c != "KOSPI"]
    table = pd.DataFrame([r for r in rows if r and r["개월 수"] >= MIN_MONTHS])
    ret = table.sort_values("상관계수", key=abs, ascending=False).reset_index(drop=True)
    return ret

# 지표별로 당원 변화율과 1, 2개월 후 코스피 수익률 간 상관관계 비교
def lead_table(changes: pd.DataFrame, lags=(0, 1, 2)) -> pd.DataFrame:
    # lags을 통해 지표 변화율 기준 동월, 1개월후, 2개월후 코스피 수익률(변화율) 데이터값 저장 후 
    # 데이터 프레임으로 반환
    data = {}
    for lag in lags:
        s = summary(changes, lag).set_index("지표")["상관계수"]
        data[{0: "동월 코스피", 1: "1개월 후 코스피", 2: "2개월 후 코스피"}.get(lag, f"{lag}개월 후 코스피")] = s
    table = pd.DataFrame(data)
    ret = table.reindex(table["동월 코스피"].abs().sort_values(ascending=False).index)
    return ret

def best_leading(changes: pd.DataFrame) -> tuple:
    # 1개월, 2개월 상관계수 값 중 가장 큰 상관계수값을 가지는 지표이름, 개월수, 상관계수값을 반환
    best, best_lag, best_r = None, 1, 0.0
    for name in changes.columns.drop("KOSPI"):
        for lag in (1, 2):
            r = compare(changes, name, lag)
            if r and r["개월 수"] >= MIN_MONTHS and abs(r["상관계수"]) > abs(best_r):
                best, best_lag, best_r = name, lag, r["상관계수"]
    return best, best_lag, best_r

def yearly_view(wide: pd.DataFrame, names: list) -> pd.DataFrame:
    # 코스피 연간 수익률을 계산해서 데이터 프레임으로 반환
    out = pd.DataFrame({"코스피 연간 수익률(%)": wide["KOSPI"].pct_change(12) * 100})
    for n in names:
        if n in wide.columns:
            out[n] = wide[n]
    return out
