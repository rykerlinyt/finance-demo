import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy.stats import norm
from scipy.optimize import brentq

# --- 頁面設定 (專業風格) ---
st.set_page_config(page_title="Structured Product Pricing Model", layout="wide")

# CSS 優化：調整字體與間距，提升閱讀性
st.markdown("""
    <style>
    .main {
        background-color: #f5f5f5;
    }
    h1, h2, h3 {
        font-family: 'Arial', sans-serif;
        color: #2c3e50;
    }
    .stMetric {
        background-color: #ffffff;
        padding: 10px;
        border-radius: 5px;
        border: 1px solid #e0e0e0;
    }
    </style>
    """, unsafe_allow_html=True)

st.title("Index-Linked Product Structuring & Analysis")
st.markdown("Financial Engineering Department | FY2026 Proposal")
st.markdown("---")

# --- 側邊欄：全域市場參數 (Global Market Assumptions) ---
st.sidebar.header("Market Assumptions")
st.sidebar.markdown("Based on USD Market Data")

# 基礎參數
r_rf = st.sidebar.number_input("Risk-Free Rate (USD SOFR/Treasury) %", value=3.64, step=0.01, format="%.2f") / 100
div_q = st.sidebar.number_input("Underlying Dividend Yield (S&P 500) %", value=1.14, step=0.01, format="%.2f") / 100
sigma = st.sidebar.slider("Implied Volatility (VIX) %", 10, 35, 15) / 100
T = st.sidebar.number_input("Tenor (Years)", value=1.0, step=0.5)

st.sidebar.markdown("---")
st.sidebar.info("Parameters effective for both structures.")

# --- 共用函數：Black-Scholes 定價 ---
def bs_price(S, K, T, r, q, sigma, option_type='call'):
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    if option_type == 'call':
        return S * np.exp(-q * T) * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
    else:
        return K * np.exp(-r * T) * norm.cdf(-d2) - S * np.exp(-q * T) * norm.cdf(-d1)

# --- 核心邏輯計算 ---
S0 = 100
market_move = np.linspace(-0.25, 0.25, 200) # 市場情境 -25% to +25%

# --- 建立分頁籤 (Tabs) ---
tab1, tab2, tab3 = st.tabs(["Option 1: Principal Protected", "Option 2: Buffered/Capped", "Comparative Analysis"])

# ==========================================
# TAB 1: 方案一 (保本型)
# ==========================================
with tab1:
    st.header("Option 1: Principal Protected Note (PPN)")
    st.markdown("**Strategy:** Zero Coupon Bond + Long Call Option")
    
    col_input, col_kpi = st.columns([1, 2])
    
    with col_input:
        st.subheader("Structure Inputs")
        r_bond = st.number_input("Target Bond Yield (Issuer Funding Cost) %", value=5.00, step=0.01, format="%.2f") / 100
        
    # 計算邏輯
    bond_price = S0 / ((1 + r_bond) ** T)
    budget = S0 - bond_price
    call_atm_price = bs_price(S0, S0, T, r_rf, div_q, sigma, 'call')
    pr = budget / call_atm_price
    
    with col_kpi:
        st.subheader("Key Performance Indicators")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Option Budget", f"${budget:.2f}")
        k2.metric("ATM Call Price", f"${call_atm_price:.2f}")
        k3.metric("Participation Rate (PR)", f"{pr:.1%}")
        k4.metric("Capital Protection", "100%")

    # 方案一 Payoff 計算
    payoff_opt1 = [S0 + (S0 * pr * max(0, pct)) - S0 for pct in market_move] # 轉為淨利 (Net P&L)
    
    # 繪圖
    fig1 = go.Figure()
    fig1.add_trace(go.Scatter(x=market_move*100, y=np.array(payoff_opt1), mode='lines', name='Option 1 Return', line=dict(color='#2E86C1', width=3)))
    fig1.add_trace(go.Scatter(x=market_move*100, y=market_move*100, mode='lines', name='Underlying Index', line=dict(color='gray', dash='dot')))
    fig1.update_layout(
        title="Payoff Profile: Principal Protected Note",
        xaxis_title="Index Performance (%)",
        yaxis_title="Net Return (%)",
        template="plotly_white",
        height=450
    )
    st.plotly_chart(fig1, use_container_width=True)

# ==========================================
# TAB 2: 方案二 (緩衝/區間型)
# ==========================================
with tab2:
    st.header("Option 2: Buffered Return / Capped Participation")
    st.markdown("**Strategy:** Long Asset + Long Put (Buffer) + Short Call (Cap)")
    
    col_input2, col_kpi2 = st.columns([1, 2])
    
    with col_input2:
        st.subheader("Structure Inputs")
        buffer_pct = st.slider("Downside Buffer Protection %", 0, 20, 10) / 100
        
    # 計算邏輯 (Zero Cost Collar Logic)
    # 這裡採用簡化邏輯：我們持有資產(有股息)，買入 Put(保護)，賣出 Call(上限)。
    # 方程式：Call_Price = Put_Price - (Dividend Benefit if considered or embedded)
    # 為求保守與專業，我們假設 Option Cost Netting：Price(Put) = Price(Call)
    
    floor_strike = S0 * (1 - buffer_pct)
    put_price = bs_price(S0, floor_strike, T, r_rf, div_q, sigma, 'put')
    
    # 求解 Cap Strike
    def find_cap_strike(K_cap):
        c_price = bs_price(S0, K_cap, T, r_rf, div_q, sigma, 'call')
        return c_price - put_price # 目標是差值為 0

    try:
        cap_strike = brentq(find_cap_strike, S0, S0*2.0)
        cap_pct = (cap_strike / S0) - 1
    except:
        cap_strike = S0
        cap_pct = 0
        
    with col_kpi2:
        st.subheader("Key Performance Indicators")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Buffer Level", f"{buffer_pct:.0%}")
        c2.metric("Put Option Cost", f"${put_price:.2f}")
        c3.metric("Implied Cap Level", f"{cap_pct:.2%}", delta="Upside Limit")
        c4.metric("Max Drawdown", f"-{(1-buffer_pct)*100:.0f}%", delta_color="inverse")

    # 方案二 Payoff 計算
    # Return = Min(Cap, Max(Floor, Index_Return)) + Dividends (Optionally)
    # 專業呈現通常顯示 Price Return (因 ETF 股息可能反映在淨值或再投入，這裡簡化顯示結構損益)
    payoff_opt2 = []
    for pct in market_move:
        idx_val = S0 * (1 + pct)
        # 結構：持有現貨 + Put payoff - Call payoff
        struct_val = idx_val + max(0, floor_strike - idx_val) - max(0, idx_val - cap_strike)
        # 淨回報
        net_ret = (struct_val - S0) / S0 * 100
        payoff_opt2.append(net_ret)

    # 繪圖
    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=market_move*100, y=payoff_opt2, mode='lines', name='Option 2 Return', line=dict(color='#C0392B', width=3)))
    fig2.add_trace(go.Scatter(x=market_move*100, y=market_move*100, mode='lines', name='Underlying Index', line=dict(color='gray', dash='dot')))
    
    # 標示 Cap 和 Buffer 區域
    fig2.add_shape(type="rect", x0=-25, y0=-(1-buffer_pct)*100, x1=25, y1=cap_pct*100, 
                   fillcolor="green", opacity=0.1, line_width=0, layer="below")
    
    fig2.update_layout(
        title=f"Payoff Profile: Buffered Note (Buffer {buffer_pct:.0%} / Cap {cap_pct:.1%})",
        xaxis_title="Index Performance (%)",
        yaxis_title="Net Return (%)",
        template="plotly_white",
        height=450
    )
    st.plotly_chart(fig2, use_container_width=True)

# ==========================================
# TAB 3: 綜合比較分析
# ==========================================
with tab3:
    st.header("Comparative Analysis & Scenario Stress Test")
    
    # 1. 綜合圖表
    fig_comp = go.Figure()
    fig_comp.add_trace(go.Scatter(x=market_move*100, y=np.array(payoff_opt1), mode='lines', name=f'Option 1: PPN (PR {pr:.0%})', line=dict(color='#2E86C1', width=4)))
    fig_comp.add_trace(go.Scatter(x=market_move*100, y=payoff_opt2, mode='lines', name=f'Option 2: Buffer (Cap {cap_pct:.1%})', line=dict(color='#C0392B', width=4)))
    fig_comp.add_trace(go.Scatter(x=market_move*100, y=market_move*100, mode='lines', name='Benchmark (S&P 500)', line=dict(color='gray', dash='dot')))
    
    # 標註 Sweet Spot (方案二優於方案一的區間)
    # 找出交叉點簡單邏輯：在 0 到 Cap 之間，Option 2 斜率是 1，Option 1 斜率是 PR (<1)，所以 Option 2 勝
    fig_comp.add_shape(type="rect", x0=0, y0=0, x1=cap_pct*100, y1=cap_pct*100, 
                       fillcolor="#C0392B", opacity=0.05, line_width=0, layer="below")
    fig_comp.add_annotation(x=cap_pct*50, y=cap_pct*80, text="Outperformance Zone", showarrow=False, font=dict(color='#C0392B'))

    fig_comp.update_layout(
        title="Head-to-Head Payoff Comparison",
        xaxis_title="Index Performance (%)",
        yaxis_title="Net Return (%)",
        template="plotly_white",
        hovermode="x unified",
        height=500
    )
    st.plotly_chart(fig_comp, use_container_width=True)
    
    # 2. 情境數據表
    st.subheader("Scenario Analysis Matrix")
    
    scenarios = [-0.20, -0.10, -0.05, 0.00, 0.05, 0.10, 0.15, 0.20, 0.25]
    data = []
    
    for s in scenarios:
        # Opt 1
        ret1 = max(0, s * pr)
        # Opt 2
        struct_val2 = S0*(1+s) + max(0, floor_strike - S0*(1+s)) - max(0, S0*(1+s) - cap_strike)
        ret2 = (struct_val2 - S0)/S0
        
        diff = ret2 - ret1
        winner = "Option 2" if diff > 0.001 else "Option 1" if diff < -0.001 else "Neutral"
        
        data.append({
            "Market Scenario": f"{s:+.0%}",
            "Option 1 (PPN)": f"{ret1:+.2%}",
            "Option 2 (Buffer)": f"{ret2:+.2%}",
            "Spread (Op2 - Op1)": f"{diff:+.2%}",
            "Winner": winner
        })
        
    df_res = pd.DataFrame(data)
    
    # 使用 Pandas Styler 進行專業格式化
    def color_winner(val):
        color = '#d4edda' if val == "Option 2" else '#cce5ff' if val == "Option 1" else ''
        return f'background-color: {color}'
        
    st.table(df_res.style.applymap(color_winner, subset=['Winner']))
    
    st.markdown("""
    **Executive Summary:**
    * **Option 1 (PPN)** offers absolute safety but limited upside participation (approx. 60% participation rate). Best for highly risk-averse clients.
    * **Option 2 (Buffer)** outperforms in the **Mild Bull Market (0% to 18%)**, offering 100% participation up to the Cap.
    * **Recommendation:** Under current low volatility environment, Option 2 offers a superior Risk/Reward profile for clients willing to accept defined downside risk (Buffer).
    """)