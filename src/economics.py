import pandas as pd

def evaluate_datacenter_economics(
    df: pd.DataFrame,
    it_load_mw: float = 5.0,
    elec_rate_mwh: float = 110.0,       # Tarifa eléctrica industrial Ontario ($/MWh)
    heat_sale_price_mwh: float = 45.0,  # Precio venta calor limpio a red distrital ($/MWh_th)
    incremental_capex_mw: float = 450000.0 # CAPEX incremental Direct-to-Chip + HP ($/MW IT)
) -> dict:
    """Calcula ahorro eléctrico en enfriamiento, ingresos por calor residual, CO2 y Payback."""
    # 1. Ahorro eléctrico del Data Center (Aire vs Líquido)
    cooling_elec_saved_mwh = (df["cooling_elec_air_mw"] - df["cooling_elec_liq_mw"]).sum()
    cooling_savings_cad = cooling_elec_saved_mwh * elec_rate_mwh

    # 2. Economía de la Bomba de Calor de Recuperación (Venta calor - consumo eléctrico HP)
    heat_delivered_mwh = df["q_delivered_heat_mw"].sum()
    hp_elec_consumed_mwh = df["hp_elec_mw"].sum()
    net_heat_revenue_cad = (heat_delivered_mwh * heat_sale_price_mwh) - (hp_elec_consumed_mwh * elec_rate_mwh)

    # 3. Flujo total y Payback
    total_annual_benefit_cad = cooling_savings_cad + net_heat_revenue_cad
    total_capex_cad = it_load_mw * incremental_capex_mw
    simple_payback_yrs = total_capex_cad / total_annual_benefit_cad if total_annual_benefit_cad > 0 else float("inf")

    # 4. Reducción de CO2 (Desplazando calderas de gas natural ~ 0.185 ton CO2/MWh_th + ahorro eléctrico red)
    co2_saved_tons = (heat_delivered_mwh * (0.185 / 0.90)) + ((cooling_elec_saved_mwh - hp_elec_consumed_mwh) * 0.030)

    # 5. Ahorro de Agua (Torres de enfriamiento evaporativas consumen ~1.8 m3/MWh de enfriamiento)
    water_saved_m3 = cooling_elec_saved_mwh * 1.8 * 3.5

    return {
        "cooling_elec_saved_mwh": cooling_elec_saved_mwh,
        "cooling_savings_cad": cooling_savings_cad,
        "heat_delivered_mwh": heat_delivered_mwh,
        "net_heat_revenue_cad": net_heat_revenue_cad,
        "total_annual_benefit_cad": total_annual_benefit_cad,
        "total_capex_cad": total_capex_cad,
        "simple_payback_yrs": simple_payback_yrs,
        "co2_saved_tons": co2_saved_tons,
        "water_saved_m3": water_saved_m3
    }
