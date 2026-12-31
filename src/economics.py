import pandas as pd

def evaluate_datacenter_economics(
    df: pd.DataFrame,
    it_load_mw: float = 5.0,
    elec_rate_mwh: float = 110.0,
    heat_sale_price_mwh: float = 45.0,
    incremental_capex_mw: float = 450000.0,
    piping_distance_m: float = 300.0,
    piping_cost_per_m: float = 2500.0
) -> dict:
    """Calcula ahorro eléctrico, ingresos por calor residual, CAPEX interno + última milla y Payback."""
    cooling_elec_saved_mwh = (df["cooling_elec_air_mw"] - df["cooling_elec_liq_mw"]).sum()
    cooling_savings_cad = cooling_elec_saved_mwh * elec_rate_mwh

    heat_delivered_mwh = df["q_delivered_heat_mw"].sum()
    hp_elec_consumed_mwh = df["hp_elec_mw"].sum()
    net_heat_revenue_cad = (heat_delivered_mwh * heat_sale_price_mwh) - (hp_elec_consumed_mwh * elec_rate_mwh)

    # CAPEX interno (Direct-to-Chip + W2W HP) + CAPEX Last-Mile Trenching & Piping
    inside_fence_capex = it_load_mw * incremental_capex_mw
    last_mile_capex = piping_distance_m * piping_cost_per_m
    total_capex_cad = inside_fence_capex + last_mile_capex

    total_annual_benefit_cad = cooling_savings_cad + net_heat_revenue_cad
    simple_payback_yrs = total_capex_cad / total_annual_benefit_cad if total_annual_benefit_cad > 0 else float("inf")

    co2_saved_tons = (heat_delivered_mwh * (0.185 / 0.90)) + ((cooling_elec_saved_mwh - hp_elec_consumed_mwh) * 0.030)
    water_saved_m3 = cooling_elec_saved_mwh * 1.8 * 3.5

    return {
        "cooling_elec_saved_mwh": cooling_elec_saved_mwh,
        "cooling_savings_cad": cooling_savings_cad,
        "heat_delivered_mwh": heat_delivered_mwh,
        "net_heat_revenue_cad": net_heat_revenue_cad,
        "total_annual_benefit_cad": total_annual_benefit_cad,
        "inside_fence_capex": inside_fence_capex,
        "last_mile_capex": last_mile_capex,
        "total_capex_cad": total_capex_cad,
        "simple_payback_yrs": simple_payback_yrs,
        "co2_saved_tons": co2_saved_tons,
        "water_saved_m3": water_saved_m3
    }
