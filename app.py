import sys
import os
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

sys.path.append(os.path.join(os.path.dirname(__file__), "src"))
from cooling_physics import simulate_datacenter_cooling
from economics import evaluate_datacenter_economics

st.set_page_config(page_title="AI Data Center Liquid Cooling & Heat Reuse Simulator", layout="wide")

st.title("🖥️ AI Data Center Liquid Cooling & Waste Heat Recovery Simulator (v2)")
st.markdown(
    "Hourly (**8,760 h**) thermodynamic (`CoolProp` R1234ze) and financial model comparing **Air Cooling** vs. "
    "**Direct-to-Chip Liquid Cooling + Water-to-Water Heat Pump District Heating Export** (including last-mile piping CAPEX)."
)

# --- SIDEBAR PARAMETERS ---
st.sidebar.header("🖥️ AI Data Center Specs")
it_load_mw = st.sidebar.slider("Critical AI IT Load (MW)", 1.0, 25.0, 5.0, step=1.0)
liq_capture = st.sidebar.slider("Direct-to-Chip Heat Capture (%)", 50, 90, 80, step=5) / 100.0
t_district = st.sidebar.slider("District Heating Supply Temp (°C)", 55.0, 80.0, 65.0, step=5.0)

st.sidebar.header("🚧 Last-Mile District Interconnection")
piping_dist = st.sidebar.slider("District Piping Distance (meters)", 0, 2000, 300, step=50)
piping_cost_m = st.sidebar.slider("Trenching & Insulated Pipe ($ CAD / m)", 1000, 5000, 2500, step=250)

st.sidebar.header("💲 Energy & Carbon Economics")
elec_rate = st.sidebar.slider("Industrial Electricity Rate ($ CAD / MWh)", 60.0, 180.0, 110.0, step=5.0)
heat_price = st.sidebar.slider("Recovered Heat Export Price ($ CAD / MWh_th)", 20.0, 90.0, 45.0, step=5.0)
capex_mw = st.sidebar.slider("Inside-the-Fence Liquid + HP ($k/MW)", 250, 800, 450, step=25) * 1000.0

# --- RUN SIMULATION ---
df_sim = simulate_datacenter_cooling(
    weather_csv="data/toronto_weather_2025.csv",
    it_load_mw=it_load_mw,
    liquid_capture_ratio=liq_capture,
    t_supply_district_c=t_district
)

# Calcular calor total disponible vs. absorbido vs. rechazado en verano
df_sim["q_total_liquid_avail_mw"] = it_load_mw * liq_capture
df_sim["q_rejected_drycooler_mw"] = (df_sim["q_total_liquid_avail_mw"] - (df_sim["q_delivered_heat_mw"] - df_sim["hp_elec_mw"])).clip(lower=0.0)

econ = evaluate_datacenter_economics(
    df_sim,
    it_load_mw=it_load_mw,
    elec_rate_mwh=elec_rate,
    heat_sale_price_mwh=heat_price,
    incremental_capex_mw=capex_mw,
    piping_distance_m=piping_dist,
    piping_cost_per_m=piping_cost_m
)

# --- ROW 1: THERMODYNAMIC & SUSTAINABILITY KPIS ---
st.subheader("⚡ Thermodynamic, PUE/ERE & Water Performance")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Avg PUE (Air → Liquid)", f"{df_sim['pue_liquid'].mean():.2f}", f"Down from {df_sim['pue_air'].mean():.2f} (Air)")
c2.metric("Energy Reuse (ERE)", f"{df_sim['ere_liquid'].mean():.2f}", f"W2W HP COP: {df_sim['cop_hp'].iloc[0]:.2f}")
c3.metric("Clean Heat Exported", f"{econ['heat_delivered_mwh']:,.0f} MWh", f"{econ['co2_saved_tons']:,.0f} t CO₂ avoided")
c4.metric("Cooling Water Saved", f"{econ['water_saved_m3']:,.0f} m³", "Zero cooling tower loss")

# --- ROW 2: FINANCIAL KPIS ---
st.subheader("💰 Circular Thermal Economy & Total CAPEX ROI")
f1, f2, f3, f4 = st.columns(4)
f1.metric("Cooling OPEX Savings", f"${econ['cooling_savings_cad']:,.0f}", f"{econ['cooling_elec_saved_mwh']:,.0f} MWh/yr saved")
f2.metric("Net Heat Export Rev.", f"${econ['net_heat_revenue_cad']:,.0f}", f"@ ${heat_price:.0f}/MWh_th")
f3.metric("Total Annual Benefit", f"${econ['total_annual_benefit_cad']:,.0f}", "CAD / year")
f4.metric("Simple Payback", f"{econ['simple_payback_yrs']:.2f} yrs", f"Total CAPEX: ${econ['total_capex_cad']/1e6:.2f}M")

st.divider()

# --- CHARTS ---
col1, col2 = st.columns(2)

with col1:
    st.subheader("1. Monthly Cooling Power: Air vs. Direct-to-Chip (MWh)")
    df_sim["month"] = pd.to_datetime(df_sim["timestamp"]).dt.strftime("%Y-%m")
    m_cool = df_sim.groupby("month")[["cooling_elec_air_mw", "cooling_elec_liq_mw"]].sum().reset_index()
    m_cool = m_cool.rename(columns={
        "cooling_elec_air_mw": "Traditional Air Cooling",
        "cooling_elec_liq_mw": "Direct-to-Chip Liquid"
    })
    fig_cool = px.bar(
        m_cool, x="month", y=["Traditional Air Cooling", "Direct-to-Chip Liquid"],
        barmode="group",
        labels={"value": "Cooling Electricity (MWh)", "month": "Month", "variable": "Technology"},
        color_discrete_map={"Traditional Air Cooling": "#e74c3c", "Direct-to-Chip Liquid": "#0284c7"}
    )
    fig_cool.update_layout(legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig_cool, use_container_width=True)

with col2:
    st.subheader("2. Monthly Heat Utilization vs. Dry-Cooler Rejection (MWh_th)")
    m_heat = df_sim.groupby("month")[["q_delivered_heat_mw", "q_rejected_drycooler_mw"]].sum().reset_index()
    fig_heat = go.Figure()
    fig_heat.add_trace(go.Bar(
        x=m_heat["month"], y=m_heat["q_delivered_heat_mw"],
        name="Exported to District Heating", marker_color="#16a34a"
    ))
    fig_heat.add_trace(go.Bar(
        x=m_heat["month"], y=m_heat["q_rejected_drycooler_mw"],
        name="Rejected via Dry Coolers", marker_color="#94a3b8"
    ))
    fig_heat.update_layout(
        barmode="stack",
        xaxis_title="Month",
        yaxis_title="Thermal Energy (MWh_th)",
        legend=dict(orientation="h", y=1.12)
    )
    st.plotly_chart(fig_heat, use_container_width=True)
