# National SDOH Index & Health Outcomes Dashboard
**Author:** Quinton Banks | [github.com/QBanks002](https://github.com/QBanks002)  
**Stack:** Python · Pandas · Scipy · Seaborn · Tableau Public  
**Status:** Phase 1 Complete (Data Pipeline) | Phase 2 In Progress (Tableau Dashboard)

---

## Project Overview
This project investigates how Social Determinants of Health (SDOH) — food access, poverty, transportation, insurance coverage, housing stability, and education — correlate with county-level health outcomes across the United States.

A composite **SDOH Vulnerability Index** (0–100) is engineered from six weighted factors and mapped against CDC health outcome data for over 3,000 U.S. counties.

---

## Data Sources
All data is pulled directly from official government APIs and repositories.

| Source | Dataset | URL |
|--------|---------|-----|
| CDC | PLACES 2024 County Health Outcomes | `https://data.cdc.gov/resource/swc5-untb.csv` |
| USDA ERS | Food Access Research Atlas 2019 | `https://www.ers.usda.gov/webdocs/DataFiles/80591/FoodAccessResearchAtlasData2019.xlsx` |
| U.S. Census | ACS 5-Year 2022 (Poverty, Housing, Education, Transport) | `https://api.census.gov/data/2022/acs/acs5` |
| U.S. Census | SAHIE 2022 (Health Insurance Coverage) | `https://api.census.gov/data/timeseries/healthins/sahie` |

---

## SDOH Vulnerability Index Methodology

Six SDOH factors are min-max normalized (0–100) and combined via weighted average:

| Factor | Weight | Source |
|--------|--------|--------|
| Poverty Rate (%) | 25% | Census ACS |
| Uninsured Rate (%) | 20% | Census SAHIE |
| Food Desert Score | 20% | USDA FARA |
| Housing Cost Burdened (%) | 15% | Census ACS |
| No Vehicle (%) | 10% | Census ACS |
| Less Than HS Education (%) | 10% | Census ACS |

Counties are then binned into five vulnerability tiers: **Very Low → Low → Moderate → High → Very High**

---

## Health Outcomes Analyzed
- Diabetes Prevalence (%)
- Obesity Prevalence (%)
- Poor Mental Health (%)
- Coronary Heart Disease (%)
- Asthma (%)

---

## Outputs

```
data/
├── sdoh_places_raw.csv          # CDC PLACES health outcomes
├── sdoh_food_access_raw.csv     # USDA food desert aggregated to county
├── sdoh_acs_raw.csv             # ACS poverty, housing, transport, education
├── sdoh_insurance_raw.csv       # SAHIE insurance coverage
├── sdoh_master.csv              # Full merged dataset with SDOH index
├── sdoh_export_tableau.csv      # Tableau-ready flat file
├── sdoh_correlation_matrix.csv  # Pearson r: SDOH factors vs outcomes
├── sdoh_correlation_heatmap.png # Heatmap visualization
├── sdoh_state_summary.csv       # State-level vulnerability averages
└── sdoh_top10_states.png        # Bar chart of most vulnerable states
```

---

## Setup & Run

**1. Get a free Census API key:**  
https://api.census.gov/data/key_signup.html

**2. Install dependencies:**
```bash
pip install -r requirements.txt
```

**3. Add your API key:**  
Open `sdoh_pipeline.py` and replace `YOUR_CENSUS_API_KEY` with your key.

**4. Run the pipeline:**
```bash
python sdoh_pipeline.py
```

---

## Key Findings *(to be updated after first run)*
- Counties with the highest SDOH vulnerability scores show the strongest correlation with diabetes and obesity prevalence
- Food desert score and poverty rate are the two most predictive SDOH factors for poor health outcomes
- Southern states consistently rank highest on the composite vulnerability index

---

## Phase 2 — Tableau Dashboard *(coming soon)*
- Choropleth map: SDOH Vulnerability Index by county
- Factor breakdown tiles
- State comparison bar charts
- Health outcome correlation scatter plots
- Filter by state, tier, and SDOH factor
