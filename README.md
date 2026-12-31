# 🖥️ AI Data Center Liquid Cooling & Waste Heat Recovery Simulator

An hourly (**8,760-hour**) thermodynamic and financial model evaluating **Direct-to-Chip Liquid Cooling** coupled with **Water-to-Water Heat Pump District Heating Export** for high-density AI data centers in **Toronto, Ontario**.

## 🎯 Engineering Problem & Circular Economy Opportunity
High-density AI server racks (40–100+ kW/rack) exceed the heat-rejection limits of traditional air cooling, driving high Power Usage Effectiveness (PUE) and massive evaporative water consumption. 

By shifting to **Direct-to-Chip Liquid Cooling** (capturing 80% of server heat at 45 °C) and upgrading that recovered heat to 65 °C via an ultra-low-GWP **Water-to-Water Heat Pump (`R1234ze(E)`)**, data centers drastically cut cooling electricity while exporting clean, reliable thermal energy to nearby district heating networks, hospitals, or multi-unit residential buildings.

---

## ⚙️ Modeling Methodology

* **Hourly Ambient Profile (`data/toronto_weather_2025.csv`):** Simulates 8,760 hourly ambient temperatures for Toronto, accounting for air-side economizer (*free cooling*) hours and seasonal district heating demand profiles.
* **Cooling & Heat Pump Physics (`src/cooling_physics.py`):**
  * Benchmarks traditional chiller + CRAC air cooling against Direct-to-Chip liquid loops (2.5% pumping power penalty).
  * Models a vapor-compression Water-to-Water Heat Pump (`R1234ze(E)`) using `CoolProp` (`PropsSI`), achieving a **6.55 COP** when boosting 45 °C server return water to 65 °C supply.
  * Computes **Power Usage Effectiveness (PUE)** and **Energy Reuse Effectiveness (ERE)**.
* **Circular Economics & Sustainability (`src/economics.py`):**
  * Quantifies annual cooling electricity OPEX savings, net heat export revenue, Simple Payback, Scope 1/2 CO₂ displacement, and evaporative cooling tower water savings.
* **Interactive Dashboard (`app.py`):** Built with Streamlit and Plotly for sensitivity analysis across AI IT load, liquid capture ratio, supply temperatures, and Ontario energy rates.

---

## 📁 Project Structure

```text
ai-datacenter-thermal-recovery/
├── data/
│   └── toronto_weather_2025.csv   # 8,760 hourly temperature records for Toronto
├── src/
│   ├── cooling_physics.py         # Air vs. Liquid PUE/ERE & CoolProp R1234ze W2W Heat Pump
│   └── economics.py               # Cooling OPEX savings, heat export revenue & CAPEX ROI
├── app.py                         # Interactive Streamlit & Plotly web dashboard
├── requirements.txt
└── README.md
```

---

## 🚀 Quickstart

```bash
git clone https://github.com/difepare/ai-datacenter-thermal-recovery.git
cd ai-datacenter-thermal-recovery
pip install -r requirements.txt
streamlit run app.py
```
