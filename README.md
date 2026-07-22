# National SDOH Index & Health Outcomes Dashboard

**Author:** Quinton Banks | [github.com/QBanks002](https://github.com/QBanks002) | [LinkedIn](https://linkedin.com/in/quinton-j-banks)  
**Stack:** Python · Pandas · SciPy · Seaborn · Tableau Public  
**Status:** Complete

---

## Live Dashboard

**[View on Tableau Public →](https://public.tableau.com/views/NationalSDOHIndexHealthOutcomesDashboard/NationalSDOHIndexHealthOutcomesDashboard?:language=en-US&:sid=&:redirect=auth&:display_count=n&:origin=viz_share_link)**

![Dashboard Preview](assets/dashboard_preview.png)

---

## Project Overview

This project investigates how Social Determinants of Health (SDOH) — food access, poverty, transportation, insurance coverage, housing stability, and education — correlate with county-level health outcomes across the United States.

A composite **SDOH Vulnerability Index** (0–100) is engineered from six weighted factors across 3,132 U.S. counties and mapped against CDC chronic disease prevalence data. The result is a fully interactive national dashboard that allows users to explore which communities bear the greatest social burden and how that burden connects to measurable health outcomes.

---

## Key Findings

- **Poverty is the strongest single predictor** of poor health outcomes — Pearson r = 0.681 with diabetes prevalence, 0.613 with poor mental health, and 0.517 with obesity across 3,132 counties
- **Food desert exposure correlates significantly** with diabetes (r = 0.399) and heart disease (r = 0.298), but weaker than poverty — suggesting food access policy alone is insufficient without addressing material deprivation
- **The urban health paradox** is clearly visible in the data: counties with high no-vehicle rates and high housing cost burden (urban concentrations) show counterintuitively better outcomes on some measures due to proximity to healthcare infrastructure — a finding that underscores why composite indexes outperform single-factor analyses
- **DC ranks highest** on the composite vulnerability index (57.51) driven by urban concentration effects, followed by NM, KY, LA, and DE — revealing two structurally distinct vulnerability types: dense urban poverty and rural Appalachian/Southern poverty requiring different policy interventions
- **3,132 counties analyzed** across all 50 states and DC with data cleaned from four independent government sources

---

## Dashboard Features

| Panel | Description |
|-------|-------------|
| **County Vulnerability Map** | Choropleth map of SDOH Vulnerability Index by county — click any state to filter all panels |
| **SDOH Factor Profile** | Horizontal bar chart showing each factor vs. national average — updates on map selection |
| **Health Outcome Scatter** | Interactive scatter of selected health outcome vs. SDOH Index with trend line and R² — switch outcomes via dropdown |
| **State Rankings** | Top N most vulnerable states — adjustable via slider parameter |

---

## Data Sources

All data pulled directly from official government APIs and repositories. Pipeline includes a 3-source fallback chain for CDC data due to federal data availability changes in 2025.

| Source | Dataset | Access |
|--------|---------|--------|
| CDC | PLACES 2024 County Health Outcomes | Zenodo EDGI Archive (CC0) / Socrata API |
| USDA ERS | Food Access Research Atlas 2019 | Direct download via ERS |
| U.S. Census Bureau | ACS 5-Year 2022 — Poverty, Housing, Education, Transport | Census API |
| U.S. Census Bureau | SAHIE 2022 — Health Insurance Coverage | Census API |

---

## SDOH Vulnerability Index Methodology

Six SDOH factors are min-max normalized (0–100) and combined via weighted average. Higher score = greater social vulnerability.

| Factor | Weight | Rationale |
|--------|--------|-----------|
| Poverty Rate (%) | 25% | Strongest empirical predictor of health outcomes |
| Uninsured Rate (%) | 20% | Direct barrier to care access |
| Food Desert Score | 20% | Composite of low-access population shares |
| Housing Cost Burdened (%) | 15% | Material deprivation and financial stress |
| No Vehicle (%) | 10% | Transportation barrier to care |
| Less Than HS Education (%) | 10% | Health literacy and long-term income proxy |

Counties are binned into five tiers: **Very Low → Low → Moderate → High → Very High**

---

## Health Outcomes Analyzed

- Diabetes Prevalence (%)
- Obesity Prevalence (%)
- Poor Mental Health (%)
- Coronary Heart Disease (%)
- Asthma (%)

---

## Correlation Results

Pearson r — SDOH Factors vs. Health Outcomes across 3,132 U.S. counties:

|  | Diabetes | Obesity | Poor Mental Health | Heart Disease | Asthma |
|--|----------|---------|-------------------|---------------|--------|
| **SDOH Vulnerability Index** | 0.249 | 0.168 | 0.311 | 0.138 | 0.413 |
| **Poverty Rate** | 0.681 | 0.517 | 0.613 | 0.430 | 0.467 |
| **Uninsured Rate** | -0.406 | -0.228 | -0.276 | -0.222 | 0.034 |
| **Food Desert Score** | 0.399 | 0.294 | 0.339 | 0.298 | 0.296 |
| **Housing Cost Burdened** | -0.082 | -0.037 | -0.040 | -0.056 | -0.011 |
| **No Vehicle** | -0.162 | -0.270 | -0.103 | -0.249 | -0.083 |
| **< HS Education** | -0.525 | -0.616 | -0.307 | -0.560 | -0.214 |

*Negative correlations on urbanization-linked factors (no vehicle, housing cost burden, education) reflect the urban health paradox — see Key Findings.*

---

## Repository Structure

```
sdoh-health-outcomes/
├── sdoh_pipeline.py              # Full data pipeline (fetch, clean, merge, index, export)
├── requirements.txt              # Python dependencies
├── README.md                     # This file
├── .gitignore
├── assets/
│   └── dashboard_preview.png     # Dashboard screenshot
└── data/
    └── sdoh_export_tableau_clean.csv   # Clean Tableau-ready dataset (3,132 counties)
```

---

## Pipeline Outputs

```
data/
├── sdoh_places_raw.csv           # CDC PLACES health outcomes by county
├── sdoh_food_access_raw.csv      # USDA FARA food desert scores aggregated to county
├── sdoh_acs_raw.csv              # ACS poverty, housing, transport, education
├── sdoh_insurance_raw.csv        # SAHIE uninsured rate by county
├── sdoh_master.csv               # Full merged dataset with SDOH index and tiers
├── sdoh_export_tableau_clean.csv # Final clean Tableau-ready flat file
├── sdoh_correlation_matrix.csv   # Pearson r matrix: SDOH factors vs health outcomes
├── sdoh_correlation_heatmap.png  # Correlation heatmap visualization
├── sdoh_state_summary.csv        # State-level average vulnerability rankings
└── sdoh_top10_states.png         # Bar chart: top 10 most vulnerable states
```

---

## Setup & Run

**1. Get a free Census API key**
```
https://api.census.gov/data/key_signup.html
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```

**3. Add your API key**

Open `sdoh_pipeline.py` and replace `YOUR_CENSUS_API_KEY` on line 44 with your key.

**4. Run the pipeline**
```bash
python sdoh_pipeline.py
```

The pipeline includes automatic fallback sources for CDC data and caches downloaded files — re-runs skip steps 1 and 2 automatically.

**5. Load into Tableau**

Connect Tableau to `data/sdoh_export_tableau_clean.csv` to reproduce the dashboard.

---

## Analytical Notes & Limitations

- **Temporal mismatch:** FARA food access data is from 2019; CDC PLACES and Census data are 2022. A 3-year lag on food access measures should be noted in any policy application.
- **Ecological fallacy:** All correlations are county-level aggregates. Individual-level relationships may differ and should not be inferred directly from these findings.
- **Suppressed values:** Census uses sentinel value `-666,666,666` for suppressed/unreliable county estimates. These were identified and removed during cleaning.
- **Urban/rural confounding:** Several SDOH factors (no vehicle, housing cost burden) are structurally higher in urban counties that also have better health access — this confounding is discussed in the Key Findings section.

---

## Tech Stack

| Tool | Use |
|------|-----|
| Python 3.x | Data pipeline |
| Pandas | Data cleaning and merging |
| SciPy | Pearson correlation analysis |
| Seaborn / Matplotlib | Correlation heatmap and charts |
| Requests | API calls and streaming file downloads |
| Tableau Public | Interactive dashboard |
| U.S. Census API | ACS and SAHIE data |
| Zenodo (EDGI Archive) | CDC PLACES fallback source |
