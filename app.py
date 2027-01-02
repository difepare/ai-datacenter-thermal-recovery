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

st.title("🖥️ AI Data Center Modular Liquid Cooling & Waste Heat Simulator (v3)")
st.markdown(
    "Hourly (**8,760 h**) thermodynamic (`CoolProp` R1234ze) & modular CAPEX evaluator: **Prefab Direct-to-Chip Modules**, "
    "**Thermal Storage Diminishing Returns**, **Last-Mile Piping**, and **District Heating Export**."
)

# --- SIDEBAR PARAMETERS ---
st.sidebar.header("🧩 Prefab Modular Architecture")
num_modules = st.sidebar.slider("Number of Prefab Cooling Modules", 1, 10, 4, step=1)
module_mw = st.sidebar.selectbox("Standard Module Capacity (MW IT)", [1.0, 1.25, 2.0, 2.5], index=1)
it_load_mw = num_modules * module_mw
rack_density_kw = st.sidebar.slider("AI Rack Density (kW / rack)", 30, 120, 60, step=10)
total_racks = int((it_load_mw * 1000) / rack_density_kw)

liq_capture = st.sidebar.slider("Direct-to-Chip Heat Capture (%)", 50, 90, 80, step=5) / 100.0
storage_hrs = st.sidebar.slider("Thermal Buffer Tank Sizing (Hours)", 0, 24, 4, step=2)
t_district = st.sidebar.slider("District Heating Supply Temp (°C)", 55.0, 80.0, 65.0, step=5.0)

st.sidebar.header("🚧 Last-Mile & Economics")
piping_dist = st.sidebar.slider("District Piping Distance (meters)", 0, 2000, 300, step=50)
piping_cost_m = st.sidebar.slider("Trenching & Insulated Pipe ($/m)", 1000, 5000, 2500, step=250)
elec_rate = st.sidebar.slider("Electricity Rate ($ CAD / MWh)", 60.0, 180.0, 110.0, step=5.0)
heat_price = st.sidebar.slider("Heat Export Price ($ CAD / MWh_th)", 20.0, 90.0, 45.0, step=5.0)
capex_mw = st.sidebar.slider("Prefab Module + HP CAPEX ($k/MW)", 250, 800, 450, step=25) * 1000.0

# --- RUN MAIN SIMULATION ---
df_sim = simulate_datacenter_cooling(
    weather_csv="data/toronto_weather_2025.csv",
    it_load_mw=it_load_mw,
    liquid_capture_ratio=liq_capture,
    t_supply_district_c=t_district,
    storage_hours=float(storage_hrs)
)

# Sumar CAPEX del tanque térmico (~$25,000 CAD / MWh_th de almacenamiento)
tank_capex = (it_load_mw * liq_capture * storage_hrs) * 25000.0
econ = evaluate_datacenter_economics(
    df_sim,
    it_load_mw=it_load_mw,
    elec_rate_mwh=elec_rate,
    heat_sale_price_mwh=heat_price,
    incremental_capex_mw=capex_mw,
    piping_distance_m=piping_dist,
    piping_cost_per_m=piping_cost_m
)
total_capex_with_tank = econ["total_capex_cad"] + tank_capex
payback_v3 = total_capex_with_tank / econ["total_annual_benefit_cad"] if econ["total_annual_benefit_cad"] > 0 else float("inf")

# --- KPIS ---
st.subheader(f"⚡ Plant Overview: {num_modules}x {module_mw} MW Modules ({it_load_mw:.1f} MW IT | ~{total_racks} AI Racks)")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Avg PUE (Air → Liquid)", f"{df_sim['pue_liquid'].mean():.2f}", f"Down from {df_sim['pue_air'].mean():.2f}")
c2.metric("Energy Reuse (ERE)", f"{df_sim['ere_liquid'].mean():.2f}", f"W2W HP COP: {df_sim['cop_hp'].iloc[0]:.2f}")
c3.metric("Clean Heat Exported", f"{econ['heat_delivered_mwh']:,.0f} MWh", f"{econ['co2_saved_tons']:,.0f} t CO₂ avoided")
c4.metric("Cooling Water Saved", f"{econ['water_saved_m3']:,.0f} m³", "Zero tower evaporation")

st.subheader("💰 Circular Thermal Economy & Total CAPEX ROI")
f1, f2, f3, f4 = st.columns(4)
f1.metric("Cooling OPEX Savings", f"${econ['cooling_savings_cad']:,.0f}", f"{econ['cooling_elec_saved_mwh']:,.0f} MWh/yr saved")
f2.metric("Net Heat Export Rev.", f"${econ['net_heat_revenue_cad']:,.0f}", f"@ ${heat_price:.0f}/MWh_th")
f3.metric("Total Annual Benefit", f"${econ['total_annual_benefit_cad']:,.0f}", "CAD / year")
f4.metric("Simple Payback", f"{payback_v3:.2f} yrs", f"Total CAPEX: ${total_capex_with_tank/1e6:.2f}M")

st.divider()

# --- CHARTS ---
col1, col2 = st.columns(2)

with col1:
    st.subheader("1. Monthly Heat Utilization vs. Dry-Cooler Rejection")
    df_sim["month"] = pd.to_datetime(df_sim["timestamp"]).dt.strftime("%Y-%m")
    m_heat = df_sim.groupby("month")[["q_delivered_heat_mw", "q_rejected_mw"]].sum().reset_index()
    fig_heat = go.Figure()
    fig_heat.add_trace(go.Bar(x=m_heat["month"], y=m_heat["q_delivered_heat_mw"], name="Exported to District Heating", marker_color="#16a34a"))
    fig_heat.add_trace(go.Bar(x=m_heat["month"], y=m_heat["q_rejected_mw"], name="Rejected via Dry Coolers", marker_color="#94a3b8"))
    fig_heat.update_layout(barmode="stack", xaxis_title="Month", yaxis_title="Thermal Energy (MWh_th)", legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig_heat, use_container_width=True)

with col2:
    st.subheader("2. Thermal Storage Diminishing Returns (0h to 24h)")
    sweep_hours = [0, 2, 4, 8, 12, 24]
    heat_revs = []
    paybacks = []
    for sh in sweep_hours:
        df_s = simulate_datacenter_cooling("data/toronto_weather_2025.csv", it_load_mw, liq_capture, t_district, float(sh))
        ec_s = evaluate_datacenter_economics(df_s, it_load_mw, elec_rate, heat_price, capex_mw, piping_dist, piping_cost_m)
        t_cap = (it_load_mw * liq_capture * sh) * 25000.0
        heat_revs.append(ec_s["net_heat_revenue_cad"] / 1000.0)
        paybacks.append((ec_s["total_capex_cad"] + t_cap) / ec_s["total_annual_benefit_cad"])

    fig_dim = go.Figure()
    fig_dim.add_trace(go.Bar(x=[f"{h}h" for h in sweep_hours], y=heat_revs, name="Net Heat Revenue ($k CAD/yr)", marker_color="#0284c7"))
    fig_dim.add_trace(go.Scatter(x=[f"{h}h" for h in sweep_hours], y=paybacks, name="Simple Payback (yrs)", yaxis="y2", line=dict(color="#e11d48", width=3)))
    fig_dim.update_layout(
        xaxis_title="Thermal Buffer Storage Size (Hours)",
        yaxis=dict(title="Net Heat Revenue ($k CAD/yr)"),
        yaxis2=dict(title="Simple Payback (Years)", overlaying="y", side="right"),
        legend=dict(orientation="h", y=1.12)
    )
    st.plotly_chart(fig_dim, use_container_width=True)
