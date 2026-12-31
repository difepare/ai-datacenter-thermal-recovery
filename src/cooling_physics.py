import pandas as pd
from CoolProp.CoolProp import PropsSI

def calculate_w2w_hp_cop(t_source_c: float = 45.0, t_sink_c: float = 65.0, eta_is: float = 0.68) -> float:
    """
    Calcula el COP de una Bomba de Calor Agua-Agua (R1234ze) que eleva el calor
    residual del Data Center (45°C) hacia una red de calefacción (65°C).
    """
    t_evap_k = (t_source_c - 4.0) + 273.15
    t_cond_k = (t_sink_c + 4.0) + 273.15
    fluid = "R1234ze(E)"  # Refrigerante moderno de ultra bajo GWP para bombas de calor industriales

    h1 = PropsSI("H", "T", t_evap_k, "Q", 1.0, fluid)
    s1 = PropsSI("S", "T", t_evap_k, "Q", 1.0, fluid)
    p_cond = PropsSI("P", "T", t_cond_k, "Q", 0.0, fluid)

    h2_is = PropsSI("H", "P", p_cond, "S", s1, fluid)
    h2 = h1 + (h2_is - h1) / eta_is
    h3 = PropsSI("H", "T", t_cond_k, "Q", 0.0, fluid)

    cop = (h2 - h3) / (h2 - h1)
    return round(cop * 0.94, 2)

def simulate_datacenter_cooling(
    weather_csv: str = "data/toronto_weather_2025.csv",
    it_load_mw: float = 5.0,          # Carga crítica de servidores de IA (MW)
    liquid_capture_ratio: float = 0.80,# % calor capturado por Direct-to-Chip (80%)
    t_supply_district_c: float = 65.0  # Temperatura requerida por edificio/red vecina (°C)
) -> pd.DataFrame:
    df = pd.read_csv(weather_csv)
    cop_hp = calculate_w2w_hp_cop(t_source_c=45.0, t_sink_c=t_supply_district_c)

    records = []
    for _, row in df.iterrows():
        t_amb = row["temp_c"]

        # 1. CASO BASE: Enfriamiento 100% por Aire (Chillers + CRAC fans)
        # En Toronto aprovecha economizer cuando T_amb < 10°C, pero en verano sube el PUE
        if t_amb < 5.0:
            pue_air = 1.25
        elif t_amb < 18.0:
            pue_air = 1.38
        else:
            pue_air = 1.55
        cooling_elec_air_mw = it_load_mw * (pue_air - 1.0)

        # 2. CASO DIRECT-TO-CHIP LIQUID COOLING + HEAT REUSE
        # 80% del calor va al circuito líquido (solo requiere bombeo ~2.5% de potencia)
        # 20% residual va a aire con economizer de alta eficiencia
        q_liquid_mw = it_load_mw * liquid_capture_ratio
        q_air_rem_mw = it_load_mw * (1.0 - liquid_capture_ratio)

        pump_power_mw = q_liquid_mw * 0.025
        rem_air_cooling_mw = q_air_rem_mw * (0.12 if t_amb < 12.0 else 0.28)
        cooling_elec_liq_mw = pump_power_mw + rem_air_cooling_mw
        pue_liquid = (it_load_mw + cooling_elec_liq_mw) / it_load_mw

        # Recuperación de calor hacia calefacción vecina (limitada por demanda estacional de Toronto)
        # En invierno (T < 15°C) la red absorbe hasta el 100% del calor; en verano (T >= 15°C) solo 20% (agua caliente sanitaria)
        demand_factor = 1.0 if t_amb <= 5.0 else (0.55 if t_amb < 15.0 else 0.20)
        q_recovered_source_mw = q_liquid_mw * demand_factor

        # Trabajo eléctrico de la bomba de calor agua-agua para elevar de 45°C a 65°C
        hp_elec_mw = q_recovered_source_mw / (cop_hp - 1.0)
        q_delivered_heat_mw = q_recovered_source_mw + hp_elec_mw

        # ERE (Energy Reuse Effectiveness) = (Total DC Energy - Reused Heat) / IT Energy
        ere_liquid = max(0.30, (it_load_mw + cooling_elec_liq_mw - q_recovered_source_mw) / it_load_mw)

        records.append((
            pue_air, pue_liquid, ere_liquid, cooling_elec_air_mw,
            cooling_elec_liq_mw, q_delivered_heat_mw, hp_elec_mw, cop_hp
        ))

    cols = [
        "pue_air", "pue_liquid", "ere_liquid", "cooling_elec_air_mw",
        "cooling_elec_liq_mw", "q_delivered_heat_mw", "hp_elec_mw", "cop_hp"
    ]
    return pd.concat([df, pd.DataFrame(records, columns=cols)], axis=1)

if __name__ == "__main__":
    res = simulate_datacenter_cooling()
    print(f"COP Bomba de Calor Agua-Agua (45°C -> 65°C): {res['cop_hp'].iloc[0]}")
    print(f"PUE Promedio Aire vs. Líquido: {res['pue_air'].mean():.2f} -> {res['pue_liquid'].mean():.2f}")
    print(f"ERE Promedio (con recuperación de calor): {res['ere_liquid'].mean():.2f}")
    print(f"Calor útil entregado a edificios vecinos: {res['q_delivered_heat_mw'].sum():,.0f} MWh_th/año")
