import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# 분석 및 화면설정용 모듈을 불러온다.
import kospi_analysis as ka
from common import load_data, setup_font

# 폰트를 설정하고, 로컬에 있는 지표 CSV 파일을 불러온다.
st.set_page_config(page_title="KOSPI 인사이트", layout="wide")
setup_font()
data = load_data() 

# 사이드바: 기간
with st.sidebar:
    st.header("설정")
    # 불러온 CSV 파일에서 인덱스로 들어 있는 날짜의 최초, 최대 일자를 찾아서 기본 설정 범위로 세탱한다.
    dmin, dmax = data.index.min().date(), data.index.max().date()
    period = st.slider("기간", min_value=dmin, max_value=dmax, value=(dmin, dmax), format="YYYY-MM")

wide = data.loc[str(period[0]):str(period[1])] # 기간설정에서 설정된 기간 동안의 지표 데이터를 wide로 저장한다.
changes = ka.monthly_changes(wide)          # 지표별 월간 변화를 산출해서 데이터프레임으로 반환 받는다. (코스피는 월 수익률 %)
table = ka.summary(changes, lag=0)          # 같은 달 비교 결과

st.title("KOSPI 인사이트 대시보드")
st.caption(f"{period[0]:%Y-%m} ~ {period[1]:%Y-%m} · 월별")

# ── KPI: 최신 달 ──────────────────────────────────────
last = changes.dropna(subset=["KOSPI"]).index.max()
kpis = [("KOSPI", "pt"), ("필라델피아 반도체지수", "pt"), ("원/달러 환율", "원"), ("외국인순매수", "조원")]
for col, (name, unit) in zip(st.columns(len(kpis)), kpis):
    if name not in wide.columns:
        continue
    with col:
        if name == "외국인순매수":
            st.metric(f"{name} ({last:%Y-%m})", f"{wide.loc[last, name] / 1e6:+,.1f} {unit}", border=True)
        else:
            st.metric(f"{name} ({last:%Y-%m})", f"{wide.loc[last, name]:,.0f} {unit}",
                      f"{changes.loc[last, "KOSPI" if name == "KOSPI" else name]:+.1f}% (전월 대비)", border=True)

tab1, tab2, tab3, tab4 = st.tabs(["지표별 상관관계", "지표별 상세내역", "선행지표 가능성 분석", "코스피 연간 수익률 비교"])

# ── 탭 1: 변화율 상관계수 순위 ────────────────────────────────────────
with tab1:
    st.subheader("지표별 코스피 수익률 상관계수 (변화율 기준)")
    st.caption("양수(+)면 같은 방향, 음수(-)면 반대 방향으로 움직이며 0.3보다 작으면 상관 관계가 약한 편으로 판단 /"
            f"변화가 있던 월이 {ka.MIN_MONTHS}개월 미만인 지표(예: 기준금리)는 순위에서 제외")
    fig, ax = plt.subplots(figsize=(8, 0.5 * len(table) + 1))
    colors = ["#c0392b" if v > 0 else "#2e6fb7" for v in table["상관계수"]]
    sns.barplot(data=table, x="상관계수", y="지표", palette=colors, hue="지표", legend=False, ax=ax)
    ax.axvline(0, color="0.4", lw=1)
    ax.set(xlim=(-1, 1), xlabel="상관계수", ylabel="")
    for i, v in enumerate(table["상관계수"]):
        ax.text(v + (0.02 if v >= 0 else -0.02), i, f"{v:.2f}", va="center", ha="left" if v >= 0 else "right", fontsize=10)
    st.pyplot(fig)


# ── 탭 2: 지표별 상세내역 ────────────────────────────
with tab2:
    name = st.selectbox("지표선택", list(table["지표"]))
    st.caption(ka.NOTE.get(name, ""))
    row = table.set_index("지표").loc[name]

    c1, c2, c3 = st.columns(3)
    c1.metric("상관계수(변화율 기준)", f"{row['상관계수']:.2f}", border=True)
    c2.metric("방향 일치율", f"{row['방향 일치율']:.0%}", f"코스피와 {row['관계']}", delta_color="off", border=True)
    c3.metric("지표 상승 / 하락월의 코스피 수익률 평균 비교", f"{row['지표 상승월의 코스피 수익 평균(%)']:+.1f}% / {row['지표 하락월의 코스피 수익 평균(%)']:+.1f}%",
              border=True)

    left, right = st.columns([3, 2])
    with left:
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.plot(wide.index, wide["KOSPI"], color="black", lw=1.5, label="KOSPI")
        ax.set_ylabel("KOSPI")
        ax.grid(axis="y", linestyle="-", alpha=0.5)
        ax.grid(axis="x", visible=False)
        ax.legend()
        ax2 = ax.twinx()
        ax2.plot(wide.index, wide[name], color="#c0392b", lw=1.2, label=name)
        ax2.set_ylabel(name)
        ax2.grid(False)
        ax.set_title(f"KOSPI와 {name}")
        st.pyplot(fig)
    with right:
        # 지표가 오른 달 / 내린 달의 코스피 평균 수익률
        bars = pd.DataFrame({"구분": [f"{name}\n상승월", f"{name}\n하락월"],
                             "코스피 평균 수익률(%)": [row["지표 상승월의 코스피 수익 평균(%)"], row["지표 하락월의 코스피 수익 평균(%)"]]})
        fig, ax = plt.subplots(figsize=(5, 3.3))
        sns.barplot(data=bars, x="구분", y="코스피 평균 수익률(%)", hue="구분",
                    palette=["#c0392b", "#2e6fb7"], legend=False, width=0.5, ax=ax)
        ax.axhline(0, color="0.4", lw=1)
        ax.set(xlabel="", title="지표 상승/하락월 코스피 평균 수익률 비교")
        sns.despine(ax=ax)
        st.pyplot(fig)

# ── 탭 3: 코스피 선행지표 분석 ─────────────────────────
with tab3:
    st.subheader("선행지표 가능성 분석")
    st.caption("동월 변화율 기준으로 높은 상관관계를 보인 지표도 1개월 후, 2개월 후 코스피 수익률과의 상관관계는 낮게 나타나며 방향이 바뀌는 경우도 있음")
    lead = ka.lead_table(changes)
    plot = lead.reset_index(names="지표").melt("지표", var_name="시점별 상관계수", value_name="상관계수")
    fig, ax = plt.subplots(figsize=(9, 0.5 * len(lead) + 1))
    sns.barplot(data=plot, x="상관계수", y="지표", hue="시점별 상관계수", ax=ax, palette=["0.75", "#e67e22", "#c0392b"])
    ax.axvline(0, color="0.4", lw=1)
    ax.set(xlim=(-0.8, 0.8), ylabel="")
    ax.tick_params(axis="x", labelsize=10)
    ax.tick_params(axis="y", labelsize=10)
    st.pyplot(fig)

    best, lag, correlation = ka.best_leading(changes)
    r = ka.compare(changes, best, lag)
    st.markdown(f"#### 선행 지표 후보 : {best} ({lag}개월)")
    st.markdown(f"- {best}가 오르고 {lag}개월 뒤 코스피 평균 수익률 **{r['지표 상승월의 코스피 수익 평균(%)']:+.1f}%** "
                f"(상승월 비율 {r['지표 상승월의 코스피 상승 비중']:.0%})\n"
                f"- {best}가 내리고 {lag}개월 뒤 코스피 평균 수익률 **{r['지표 하락월의 코스피 수익 평균(%)']:+.1f}%** "
                f"(하락월 비율 {r['지표 하락월의 코스피 하락 비중']:.0%})")

    if correlation < 0.3:
        st.caption(f"상관계수({correlation:.2f})는 0.3 미만으로 강도 자체는 약하므로 '참고할 만한 지표'로 확인")
    else:
        st.caption(f"상관계수({correlation:.2f})가 0.3 이상으로 높은 상관성을 나타내므로 '참고 지표'로 확인")

# ── 탭 4: 연간 코스피 수익률 기준 ─────────────────────────────────────
with tab4:
    st.subheader("코스피 연간 수익률 비교")
    st.caption("경기흐름을 잘 나타내는 실물지표인 반도체 및 전체 수출 증가율, 경기선행지수와 코스피 연간 수익률을 비교하면 장기 관점에서의 상관관계를 파악할 수 있음")
    cand = [n for n in ["반도체수출 증가율", "수출 증가율", "경기선행지수 순환변동치"] if n in wide.columns]
    if cand:
        pick = st.radio("비교 지표", cand, horizontal=True)
        yv = ka.yearly_view(wide, [pick]).dropna()
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(yv.index, yv["코스피 연간 수익률(%)"], color="black", lw=1.5)
        ax.axhline(0, color="0.5", lw=0.8)
        ax.set_ylabel("코스피 연간 수익률(%)")
        ax.grid(axis="y", linestyle="-", alpha=0.5)
        ax.grid(axis="x", visible=False)
        ax.legend()
        ax2 = ax.twinx()
        ax2.plot(yv.index, yv[pick], color="#c0392b", lw=1.2)
        ax2.set_ylabel(pick)
        ax2.grid(False)
        ax.set_title(f"코스피 연간 수익률 vs {pick} · 상관 {yv.corr().iloc[0, 1]:.2f}")
        st.pyplot(fig)
