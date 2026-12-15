import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import streamlit as st

from common import UNITS, load_data, setup_font # 설정 파일에서 기본단위, 데이터 불러오기, 폰트설정을 불러온다.

# 대시보드 타이틀 및 폰트를 설정하고, 데이터를 로드한다.
st.set_page_config(page_title="경제지표 분석", layout="wide")
setup_font()
data = load_data() 

# ── 사이드바 ───────────────────────────────────────────
with st.sidebar:
    st.header("설정")
    names = list(data.columns)
    chosen = st.multiselect("지표", names, default=["KOSPI", "필라델피아 반도체지수", "원/달러 환율", "VIX"])

    dmin, dmax = data.index.min().date(), data.index.max().date()
    start_default = max(dmin, (data.index.max() - pd.DateOffset(years=3)).date())
    period = st.slider("기간", min_value=dmin, max_value=dmax, value=(start_default, dmax), format="YYYY-MM")


if not chosen or len(chosen)<4:
    st.info("지표를 4개 이상 선택하세요.")
    st.stop()

view = data.loc[str(period[0]):str(period[1]), chosen] 

st.title("경제지표 분석 대시보드")
st.caption(f"{period[0]:%Y-%m} ~ {period[1]:%Y-%m} · 월별")

# ── KPI 카드: 최신값과 전월 대비 ──────────────────────
# 선택된 지표(chosen)를 한 줄에 4개씩 묶어서 st.metric 카드로 배치
# i는 0, 4, 8.. 순으로 출력하여 각 행에 4개씩 지표가 출력되도록 설정
# 한 줄에 st.metric 카드를 최대 4개까지만 배치해서 그래프 이미지가 너무 작아지지 않도록 설정
# st.columns(4) : 현재 위치에 가로로 똑같은 너비의 4개 컬럼(칸) 객체를 만듬

for i in range(0, len(chosen), 4):
    for col, name in zip(st.columns(4), chosen[i:i+4]):
        s = view[name].dropna()
        unit = UNITS.get(name, "")
        last, prev = s.iloc[-1], s.iloc[-2]
        if unit == "%":
            delta = f"{last - prev:+.2f}%p"            # 금리·증가율은 %p 차이
        elif prev > 0 and last > 0:
            delta = f"{(last / prev - 1) * 100:+.2f}%"  # 주가·환율 등은 증감률
        else:
            delta = f"{last - prev:+,.0f}"              # 외국인순매수처럼 음수가 있는 값은 차이
        col.metric(f"{name} ({s.index[-1]:%Y-%m})", f"{last:,.1f} {unit}", delta, border=True)

# ── 탭 ─────────────────────────────────────────────────
tab_trend, tab_corr = st.tabs(["시계열추이", "상관관계"])

with tab_trend:
    
    # subplot을 이용하여 지표별 그래프를 그릴 수 있는 axes를 만들면서 열은 2개로 고정하고 행을 선택한 지표 개수에 맞게 늘려준다.
    # figsize의 세로축은 늘어나는 지표에 맞춰 늘려준다.
    fig, axes = plt.subplots((len(chosen)+1)//2, 2, figsize=(12, 3*((len(chosen)+1)//2)), squeeze=False)
    for ax, name in zip(axes.flat, chosen):
        sns.lineplot(x=view.index, y=view[name], ax=ax)
        ax.set(title=name, xlabel="", ylabel="")
        #ax.tick_params(axis="x", rotation=45)
        ax.grid(axis="y", linestyle="-", alpha=0.5)  
        ax.grid(axis="x", visible=False)        
        sns.despine(ax=ax)

    for ax in axes.flat[len(chosen):]:
        ax.set_visible(False)

    fig.autofmt_xdate(rotation=45, ha="right")
    fig.tight_layout()
    st.pyplot(fig)

with tab_corr:
    
    if len(chosen) < 2:
        st.info("상관관계 분석은 2개 이상의 지표가 필요합니다.")
    else:
        fig, ax = plt.subplots(figsize=(5, 3))
        hm = sns.heatmap(view.corr(), annot=True, annot_kws={"size": 6}, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, square=True, ax=ax)
        hm.tick_params(axis="x", labelsize=6)  # 가로축 라벨 크기
        hm.tick_params(axis="y", labelsize=6)  # 세로축 라벨 크기
        cbar_ax = hm.figure.axes[-1]
        cbar_ax.tick_params(labelsize=4)
        st.pyplot(fig)

