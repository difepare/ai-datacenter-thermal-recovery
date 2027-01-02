import pandas as pd
import numpy as np
from CoolProp.CoolProp import PropsSI

def calculate_w2w_hp_cop(t_source_c: float = 45.0, t_sink_c: float = 65.0, eta_is: float = 0.68) -> float:
    t_evap_k = (t_source_c - 4.0) + 273.15
    t_cond_k = (t_sink_c + 4.0) + 273.15
    fluid = "R1234ze(E)"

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
    it_load_mw: float = 5.0,
    liquid_capture_ratio: float = 0.80,
    t_supply_district_c: float = 65.0,
    storage_hours: float = 4.0
) -> pd.DataFrame:
    df = pd.read_csv(weather_csv)
    df["hour"] = pd.to_datetime(df["timestamp"]).dt.hour
    cop_hp = calculate_w2w_hp_cop(t_source_c=45.0, t_sink_c=t_supply_district_c)

    q_liquid_mw = it_load_mw * liquid_capture_ratio
    max_storage_mwh = q_liquid_mw * storage_hours
    storage_soc_mwh = max_storage_mwh * 0.5

    # Perfil horario típico de demanda de calefacción urbana (mayor de 6 AM a 10 PM)
    diurnal_profile = np.array([
        0.65, 0.60, 0.60, 0.60, 0.65, 0.80, 1.05, 1.25,
        1.30, 1.25, 1.15, 1.10, 1.05, 1.05, 1.05, 1.10,
        1.20, 1.30, 1.25, 1.15, 1.00, 0.85, 0.75, 0.70
    ])

    records = []
    for _, row in df.iterrows():
        t_amb = row["temp_c"]
        h = int(row["hour"])

        # 1. Caso Base: Aire
        pue_air = 1.25 if t_amb < 5.0 else (1.38 if t_amb < 18.0 else 1.55)
        cooling_elec_air_mw = it_load_mw * (pue_air - 1.0)

        # 2. Caso Direct-to-Chip Liquid Cooling
        q_air_rem_mw = it_load_mw * (1.0 - liquid_capture_ratio)
        pump_power_mw = q_liquid_mw * 0.025
        rem_air_cooling_mw = q_air_rem_mw * (0.12 if t_amb < 12.0 else 0.28)
        cooling_elec_liq_mw = pump_power_mw + rem_air_cooling_mw
        pue_liquid = (it_load_mw + cooling_elec_liq_mw) / it_load_mw

        # 3. Demanda horaria de la red distrital + Buffer de Almacenamiento Térmico
        seasonal_factor = 0.95 if t_amb <= 5.0 else (0.50 if t_amb < 15.0 else 0.18)
        district_demand_mw = q_liquid_mw * seasonal_factor * diurnal_profile[h]

        storage_soc_mwh *= 0.996  # Pérdida aislamiento 0.4%/hora
        available_heat_mw = q_liquid_mw + storage_soc_mwh

        if available_heat_mw >= district_demand_mw:
            q_recovered_source_mw = district_demand_mw
            surplus = q_liquid_mw - district_demand_mw
            if surplus > 0:
                stored = min(surplus, max_storage_mwh - storage_soc_mwh)
                storage_soc_mwh += stored
                q_rejected_mw = surplus - stored
            else:
                storage_soc_mwh = max(0.0, storage_soc_mwh - (district_demand_mw - q_liquid_mw))
                q_rejected_mw = 0.0
        else:
            q_recovered_source_mw = available_heat_mw
            storage_soc_mwh = 0.0
            q_rejected_mw = 0.0

        hp_elec_mw = q_recovered_source_mw / (cop_hp - 1.0)
        q_delivered_heat_mw = q_recovered_source_mw + hp_elec_mw
        ere_liquid = max(0.25, (it_load_mw + cooling_elec_liq_mw - q_recovered_source_mw) / it_load_mw)

        records.append((
            pue_air, pue_liquid, ere_liquid, cooling_elec_air_mw,
            cooling_elec_liq_mw, q_delivered_heat_mw, q_rejected_mw, hp_elec_mw, cop_hp
        ))

    cols = [
        "pue_air", "pue_liquid", "ere_liquid", "cooling_elec_air_mw",
        "cooling_elec_liq_mw", "q_delivered_heat_mw", "q_rejected_mw", "hp_elec_mw", "cop_hp"
    ]
    return pd.concat([df, pd.DataFrame(records, columns=cols)], axis=1)
