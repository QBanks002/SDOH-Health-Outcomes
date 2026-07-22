"""
=============================================================================
NATIONAL SDOH INDEX & HEALTH OUTCOMES DASHBOARD
Phase 1: Data Pipeline
Author: Quinton Banks | github.com/QBanks002
=============================================================================

DATA SOURCES (all official government / archived public sources):
  1. CDC PLACES 2024 — County Health Outcomes
       Primary:   https://chronicdata.cdc.gov/resource/swc5-untb.csv  (Socrata)
       Fallback 1: https://zenodo.org/records/14774046                  (EDGI archive, CC0)
       Fallback 2: https://midb.uspatial.umn.edu/hcdp/...               (UMN mirror)
  2. USDA Food Access Research Atlas 2019
       https://www.ers.usda.gov/webdocs/DataFiles/80591/FoodAccessResearchAtlasData2019.xlsx
  3. U.S. Census ACS 5-Year 2022
       https://api.census.gov/data/2022/acs/acs5
  4. U.S. Census SAHIE 2022
       https://api.census.gov/data/timeseries/healthins/sahie

OUTPUT FILES (saved to ./data/):
  sdoh_places_raw.csv | sdoh_food_access_raw.csv | sdoh_acs_raw.csv
  sdoh_insurance_raw.csv | sdoh_master.csv | sdoh_export_tableau.csv
  sdoh_correlation_matrix.csv | sdoh_correlation_heatmap.png
  sdoh_state_summary.csv | sdoh_top10_states.png
=============================================================================
"""

import io
import os
import time
import warnings
import requests
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────
OUTPUT_DIR = "data"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Free key → https://api.census.gov/data/key_signup.html
CENSUS_API_KEY = "YOUR_CENSUS_API_KEY"

# PLACES source URLs — tried in order until one succeeds
PLACES_SOURCES = [
    {
        "label": "CDC chronicdata.cdc.gov (Socrata)",
        "type": "socrata",
        "base": "https://chronicdata.cdc.gov/resource/swc5-untb.csv",
        "select": (
            "stateabbr,statedesc,countyfips,countyname,"
            "diabetes_crudeprev,obesity_crudeprev,mhlth_crudeprev,"
            "chd_crudeprev,casthma_crudeprev"
        ),
    },
    {
        "label": "Zenodo EDGI Archive (CC0, GIS-friendly CSV)",
        "type": "direct_csv",
        "url": (
            "https://zenodo.org/records/14774046/files/"
            "PLACES__County_Data__GIS_Friendly_Format___2024_release_20250130.csv"
            "?download=1"
        ),
    },
    {
        "label": "UMN Spatial Data Hub mirror",
        "type": "direct_csv",
        "url": (
            "https://midb.uspatial.umn.edu/hcdp/dataset/"
            "places-county-data-gis-friendly-format/resource/"
            "920d2d93-a4fc-4984-befc-9b690c3c00a2/download/"
            "places_healthoutcomes_county_2024.csv"
        ),
    },
]

# FARA sources — ZIP first (8.65MB), XLSX fallback (81MB).
FOOD_ACCESS_SOURCES = [
    {
        "label": "USDA ERS — ZIP/CSV (primary, 8.65 MB)",
        "type":  "zip_csv",
        "url":   "https://www.ers.usda.gov/media/5627/food-access-research-atlas-data-download-2019.zip",
        "csv":   "Food Access Research Atlas.csv",
    },
    {
        "label": "USDA ERS — XLSX (fallback, 81 MB)",
        "type":  "xlsx_direct",
        "url":   "https://www.ers.usda.gov/media/5626/food-access-research-atlas-data-download-2019.xlsx",
        "sheet": "Food Access Research Atlas",
    },
]
ACS_BASE_URL  = "https://api.census.gov/data/2022/acs/acs5"
SAHIE_URL     = "https://api.census.gov/data/timeseries/healthins/sahie"

# Column maps for GIS-friendly format (Zenodo / UMN) vs Socrata open-data format
GIS_COL_MAP = {
    "StateAbbr":         "stateabbr",
    "StateDesc":         "statedesc",
    "CountyFIPS":        "countyfips",
    "CountyName":        "countyname",
    "DIABETES_CrudePrev":"diabetes_crudeprev",
    "OBESITY_CrudePrev": "obesity_crudeprev",
    "MHLTH_CrudePrev":   "mhlth_crudeprev",
    "CHD_CrudePrev":     "chd_crudeprev",
    "CASTHMA_CrudePrev": "casthma_crudeprev",
}
OUTCOME_COLS = [
    "diabetes_crudeprev", "obesity_crudeprev",
    "mhlth_crudeprev",    "chd_crudeprev", "casthma_crudeprev",
]

# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def safe_get(url, params=None, retries=3, delay=3, timeout=60):
    """GET with retry + back-off."""
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, timeout=timeout,
                             headers={"User-Agent": "sdoh-pipeline/1.0"})
            r.raise_for_status()
            return r
        except requests.exceptions.RequestException as e:
            print(f"    Attempt {attempt+1}/{retries} failed: {e}")
            if attempt < retries - 1:
                time.sleep(delay * (attempt + 1))
    return None


def stream_download(url, retries=3, delay=3, timeout=30, chunk_size=1024 * 512):
    """
    Streaming GET with live progress. Use for large binary files (xlsx, zip).
    connect timeout=30s; read timeout=None so chunks never stall mid-transfer.
    """
    for attempt in range(retries):
        try:
            with requests.get(
                url,
                stream=True,
                timeout=(timeout, None),
                headers={"User-Agent": "sdoh-pipeline/1.0"},
            ) as r:
                r.raise_for_status()
                total    = int(r.headers.get("Content-Length", 0))
                total_mb = total / 1_048_576
                downloaded, chunks = 0, []
                for chunk in r.iter_content(chunk_size=chunk_size):
                    if chunk:
                        chunks.append(chunk)
                        downloaded += len(chunk)
                        dl_mb = downloaded / 1_048_576
                        if total:
                            pct = downloaded / total * 100
                            print(f"\r    Downloading… {dl_mb:.1f} / {total_mb:.1f} MB  ({pct:.0f}%)", end="", flush=True)
                        else:
                            print(f"\r    Downloading… {dl_mb:.1f} MB received", end="", flush=True)
                print()
                return b"".join(chunks)
        except requests.exceptions.RequestException as e:
            print(f"\n    Attempt {attempt+1}/{retries} failed: {e}")
            if attempt < retries - 1:
                time.sleep(delay * (attempt + 1))
    return None


def fips_pad(series):
    return series.astype(str).str.zfill(5)


def section(title):
    print(f"\n{'='*62}\n  {title}\n{'='*62}")


# ─────────────────────────────────────────────────────────────────────────────
# 1. CDC PLACES — Health Outcomes  (fallback chain)
# ─────────────────────────────────────────────────────────────────────────────
def _fetch_socrata(source):
    """Page through Socrata CSV endpoint."""
    rows, offset, limit = [], 0, 5000
    while True:
        url = (
            f"{source['base']}?$limit={limit}&$offset={offset}"
            f"&$select={source['select']}"
        )
        print(f"    Fetching rows {offset}–{offset+limit} …")
        r = safe_get(url)
        if r is None:
            return None
        chunk = pd.read_csv(io.StringIO(r.text), dtype={"countyfips": str})
        if chunk.empty:
            break
        rows.append(chunk)
        if len(chunk) < limit:
            break
        offset += limit
        time.sleep(0.4)
    return pd.concat(rows, ignore_index=True) if rows else None


def _fetch_direct_csv(source):
    """Streaming download of a large CSV (GIS-friendly format)."""
    print(f"    Downloading from {source['url'][:70]}…")
    data = stream_download(source["url"])
    if data is None:
        return None
    df = pd.read_csv(io.StringIO(data.decode("utf-8", errors="replace")), dtype=str)
    # Rename GIS columns → standard names
    df = df.rename(columns=GIS_COL_MAP)
    # Keep only columns we need (ignore extras)
    needed = ["stateabbr", "statedesc", "countyfips", "countyname"] + OUTCOME_COLS
    available = [c for c in needed if c in df.columns]
    return df[available]


def fetch_places():
    section("1 of 4 | CDC PLACES — Health Outcomes")

    df = None
    for source in PLACES_SOURCES:
        print(f"\n  Trying: {source['label']}")
        try:
            if source["type"] == "socrata":
                df = _fetch_socrata(source)
            else:
                df = _fetch_direct_csv(source)
        except Exception as e:
            print(f"    Error: {e}")
            df = None

        if df is not None and not df.empty:
            print(f"  ✓ Success via {source['label']}")
            break
        print(f"  ✗ Source unavailable, trying next…")

    if df is None or df.empty:
        raise RuntimeError(
            "All PLACES sources failed. Check your internet connection "
            "or manually download the CSV from:\n"
            "  https://zenodo.org/records/14774046\n"
            "Save as data/sdoh_places_raw.csv and re-run."
        )

    df["countyfips"] = fips_pad(df["countyfips"])
    df[OUTCOME_COLS] = df[OUTCOME_COLS].apply(pd.to_numeric, errors="coerce")

    out = os.path.join(OUTPUT_DIR, "sdoh_places_raw.csv")
    df.to_csv(out, index=False)
    print(f"  ✓ {len(df):,} counties | saved → {out}")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# 2. USDA FARA — Food Desert Data
# ─────────────────────────────────────────────────────────────────────────────
def _load_fara_xlsx(content, sheet):
    """Read FARA xlsx bytes into a DataFrame."""
    return pd.read_excel(
        io.BytesIO(content),
        sheet_name=sheet,
        dtype={"CensusTract": str},
    )


def fetch_food_access():
    import zipfile
    section("2 of 4 | USDA Food Access Research Atlas 2019")

    raw = None
    for source in FOOD_ACCESS_SOURCES:
        print(f"\n  Trying: {source['label']}")
        print(f"    URL: {source['url']}")
        data = stream_download(source["url"])
        if data is None:
            print("  ✗ Failed, trying next…")
            continue
        try:
            if source["type"] == "xlsx_direct":
                raw = _load_fara_xlsx(data, source["sheet"])
            elif source["type"] == "zip_csv":
                with zipfile.ZipFile(io.BytesIO(data)) as zf:
                    csv_name = source.get("csv", "Food Access Research Atlas.csv")
                    if csv_name not in zf.namelist():
                        raise ValueError(f"Expected '{csv_name}' not found. ZIP contains: {zf.namelist()}")
                    raw = pd.read_csv(
                        io.BytesIO(zf.read(csv_name)),
                        dtype={"CensusTract": str},
                        encoding="latin-1",   # USDA CSVs sometimes use latin-1
                        low_memory=False,
                    )
            print(f"  ✓ Success via {source['label']}")
            break
        except Exception as e:
            print(f"  ✗ Parse error: {e}, trying next…")
            raw = None

    if raw is None:
        raise RuntimeError(
            "All USDA FARA sources failed.\n"
            "Manually download from:\n"
            "  https://www.ers.usda.gov/data-products/food-access-research-atlas/download-the-data/\n"
            "Save the xlsx as data/fara_manual.xlsx and re-run."
        )

    raw["countyfips"] = raw["CensusTract"].str.zfill(11).str[:5]

    # Columns to aggregate — handle missing gracefully
    agg_map = {
        "lalowihalfshare":  "pct_low_access_half_mi",
        "lalowi10share":    "pct_low_access_10mi",
        "lavehicles":       "pct_no_vehicle_low_access",
        "lasnap10share":    "pct_snap_low_access",
    }
    available = {k: v for k, v in agg_map.items() if k in raw.columns}

    county = (
        raw.groupby("countyfips")[list(available.keys())]
        .mean()
        .rename(columns=available)
        .reset_index()
    )

    for col in available.values():
        county[col] = pd.to_numeric(county[col], errors="coerce")

    county["food_desert_score"] = (
        county[list(available.values())].mean(axis=1) * 100
    ).round(2)

    out = os.path.join(OUTPUT_DIR, "sdoh_food_access_raw.csv")
    county.to_csv(out, index=False)
    print(f"  ✓ {len(county):,} counties | saved → {out}")
    return county


# ─────────────────────────────────────────────────────────────────────────────
# 3. Census ACS 5-Year 2022 — Poverty, Housing, Transport, Education
# ─────────────────────────────────────────────────────────────────────────────
def fetch_acs():
    section("3 of 4 | Census ACS 5-Year 2022")
    print(f"  Source: {ACS_BASE_URL}/profile")

    if CENSUS_API_KEY == "YOUR_CENSUS_API_KEY":
        raise RuntimeError(
            "\n  Census API key not set!\n"
            "  Get a free key at: https://api.census.gov/data/key_signup.html\n"
            "  Then replace YOUR_CENSUS_API_KEY in the CONFIG section at the top of this file."
        )

    variables = {
        "DP03_0119PE": "pct_poverty",
        "DP03_0021PE": "pct_no_vehicle",
        "DP04_0142PE": "pct_housing_cost_burdened",
        "DP02_0066PE": "pct_less_than_hs",
    }

    params = {
        "get":  f"NAME,{','.join(variables.keys())}",
        "for":  "county:*",
        "key":  CENSUS_API_KEY,
    }

    r = safe_get(f"{ACS_BASE_URL}/profile", params=params)
    if r is None:
        raise RuntimeError("Census ACS API call failed — no response.")

    # Diagnose bad responses before trying to parse JSON
    if r.status_code != 200:
        raise RuntimeError(f"Census ACS API returned HTTP {r.status_code}:\n{r.text[:300]}")
    if not r.text.strip() or r.text.strip()[0] != "[":
        raise RuntimeError(
            f"Census ACS API returned unexpected content (check your API key):\n{r.text[:300]}"
        )

    data = r.json()
    df   = pd.DataFrame(data[1:], columns=data[0])
    df["countyfips"] = fips_pad(df["state"] + df["county"])
    df = df.rename(columns=variables)

    keep = ["countyfips", "NAME"] + list(variables.values())
    df   = df[[c for c in keep if c in df.columns]]
    for col in variables.values():
        df[col] = pd.to_numeric(df[col], errors="coerce")

    out = os.path.join(OUTPUT_DIR, "sdoh_acs_raw.csv")
    df.to_csv(out, index=False)
    print(f"  ✓ {len(df):,} counties | saved → {out}")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# 4. Census SAHIE 2022 — Health Insurance Coverage
# ─────────────────────────────────────────────────────────────────────────────
def fetch_insurance():
    section("4 of 4 | Census SAHIE — Uninsured Rate")
    print(f"  Source: {SAHIE_URL}")

    if CENSUS_API_KEY == "YOUR_CENSUS_API_KEY":
        raise RuntimeError(
            "\n  Census API key not set!\n"
            "  Get a free key at: https://api.census.gov/data/key_signup.html\n"
            "  Then replace YOUR_CENSUS_API_KEY in the CONFIG section at the top of this file."
        )

    params = {
        "get":    "NAME,PCTIC_PT",
        "for":    "county:*",
        "time":   "2022",
        "AGECAT": "0",
        "SEXCAT": "0",
        "IPRCAT": "0",
        "key":    CENSUS_API_KEY,
    }

    r = safe_get(SAHIE_URL, params=params)
    if r is None:
        raise RuntimeError("Census SAHIE API call failed — no response.")

    if r.status_code != 200:
        raise RuntimeError(f"Census SAHIE API returned HTTP {r.status_code}:\n{r.text[:300]}")
    if not r.text.strip() or r.text.strip()[0] != "[":
        raise RuntimeError(
            f"Census SAHIE API returned unexpected content (check your API key):\n{r.text[:300]}"
        )

    data = r.json()
    df   = pd.DataFrame(data[1:], columns=data[0])
    df["countyfips"]  = fips_pad(df["state"] + df["county"])
    df["pct_uninsured"] = pd.to_numeric(df["PCTIC_PT"], errors="coerce")
    df = df[["countyfips", "pct_uninsured"]]

    out = os.path.join(OUTPUT_DIR, "sdoh_insurance_raw.csv")
    df.to_csv(out, index=False)
    print(f"  ✓ {len(df):,} counties | saved → {out}")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# 5. MERGE
# ─────────────────────────────────────────────────────────────────────────────
def merge_datasets(places, food, acs, insurance):
    section("MERGING ALL DATASETS ON FIPS")

    master = (
        places
        .merge(food,      on="countyfips", how="left")
        .merge(acs,       on="countyfips", how="left")
        .merge(insurance, on="countyfips", how="left")
    )

    sdoh_cols = [
        "food_desert_score", "pct_poverty", "pct_no_vehicle",
        "pct_housing_cost_burdened", "pct_less_than_hs", "pct_uninsured",
    ]
    before  = len(master)
    master  = master.dropna(subset=sdoh_cols)
    dropped = before - len(master)
    print(f"  Dropped {dropped} rows with missing SDOH values")
    print(f"  ✓ Master: {len(master):,} counties")
    return master


# ─────────────────────────────────────────────────────────────────────────────
# 6. SDOH VULNERABILITY INDEX
# ─────────────────────────────────────────────────────────────────────────────
def build_vulnerability_index(df):
    section("BUILDING SDOH VULNERABILITY INDEX (0–100)")

    weights = {
        "pct_poverty":               0.25,
        "pct_uninsured":             0.20,
        "food_desert_score":         0.20,
        "pct_housing_cost_burdened": 0.15,
        "pct_no_vehicle":            0.10,
        "pct_less_than_hs":          0.10,
    }

    df = df.copy()
    for col, _ in weights.items():
        mn, mx = df[col].min(), df[col].max()
        df[f"{col}_norm"] = ((df[col] - mn) / (mx - mn) * 100).round(4)

    df["sdoh_vulnerability_index"] = sum(
        df[f"{col}_norm"] * w for col, w in weights.items()
    ).round(2)

    df["vulnerability_tier"] = pd.qcut(
        df["sdoh_vulnerability_index"],
        q=5,
        labels=["Very Low", "Low", "Moderate", "High", "Very High"],
    )

    print("  Tier distribution:")
    print(df["vulnerability_tier"].value_counts().sort_index().to_string())
    print(f"\n  Mean: {df['sdoh_vulnerability_index'].mean():.1f}  "
          f"| Min: {df['sdoh_vulnerability_index'].min():.1f}  "
          f"| Max: {df['sdoh_vulnerability_index'].max():.1f}")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# 7. CORRELATION ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────
def run_correlation_analysis(df):
    section("CORRELATION ANALYSIS: SDOH vs Health Outcomes")

    sdoh_factors = [
        "sdoh_vulnerability_index",
        "pct_poverty", "pct_uninsured", "food_desert_score",
        "pct_housing_cost_burdened", "pct_no_vehicle", "pct_less_than_hs",
    ]
    health_outcomes = [
        "diabetes_crudeprev", "obesity_crudeprev",
        "mhlth_crudeprev", "chd_crudeprev", "casthma_crudeprev",
    ]
    outcome_labels = ["Diabetes", "Obesity", "Poor Mental\nHealth",
                      "Heart\nDisease", "Asthma"]
    factor_labels  = [
        "SDOH Vuln. Index", "Poverty %", "Uninsured %", "Food Desert Score",
        "Housing Cost\nBurdened %", "No Vehicle %", "< HS Education %",
    ]

    sub = df[sdoh_factors + health_outcomes].corr(method="pearson")
    corr = sub.loc[sdoh_factors, health_outcomes].round(3)

    print("\n  Pearson r — SDOH Factors vs Health Outcomes:")
    print(corr.to_string())

    corr.to_csv(os.path.join(OUTPUT_DIR, "sdoh_correlation_matrix.csv"))

    # Heatmap
    fig, ax = plt.subplots(figsize=(13, 7))
    sns.heatmap(
        corr, annot=True, fmt=".2f", cmap="RdYlGn_r",
        linewidths=0.5, vmin=-1, vmax=1, annot_kws={"size": 11}, ax=ax,
    )
    ax.set_title(
        "SDOH Factors vs County Health Outcomes\nPearson Correlation (2022–2024 Data)",
        fontsize=14, fontweight="bold", pad=15,
    )
    ax.set_xticklabels(outcome_labels, fontsize=10, rotation=0)
    ax.set_yticklabels(factor_labels,  fontsize=10, rotation=0)
    plt.tight_layout()
    hpath = os.path.join(OUTPUT_DIR, "sdoh_correlation_heatmap.png")
    plt.savefig(hpath, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"\n  ✓ Heatmap → {hpath}")

    # Top 5
    flat = (
        corr.stack().reset_index()
        .rename(columns={"level_0": "SDOH Factor", "level_1": "Outcome", 0: "r"})
    )
    flat["abs_r"] = flat["r"].abs()
    print("\n  Top 5 strongest correlations:")
    print(flat.nlargest(5, "abs_r")[["SDOH Factor", "Outcome", "r"]].to_string(index=False))

    return corr


# ─────────────────────────────────────────────────────────────────────────────
# 8. STATE SUMMARY
# ─────────────────────────────────────────────────────────────────────────────
def state_summary(df):
    section("TOP 10 MOST VULNERABLE STATES")

    state_avg = (
        df.groupby("stateabbr")["sdoh_vulnerability_index"]
        .mean().round(2).sort_values(ascending=False)
        .reset_index()
        .rename(columns={"stateabbr": "State",
                         "sdoh_vulnerability_index": "Avg Vulnerability Index"})
    )
    print(state_avg.head(10).to_string(index=False))
    state_avg.to_csv(os.path.join(OUTPUT_DIR, "sdoh_state_summary.csv"), index=False)

    top10 = state_avg.head(10)
    fig, ax = plt.subplots(figsize=(12, 6))
    colors = plt.cm.Reds(np.linspace(0.4, 0.9, len(top10))[::-1])
    bars = ax.bar(top10["State"], top10["Avg Vulnerability Index"], color=colors)
    ax.set_xlabel("State", fontsize=12)
    ax.set_ylabel("Avg SDOH Vulnerability Index", fontsize=12)
    ax.set_title(
        "Top 10 Most Vulnerable States by SDOH Index\n(Higher = Greater Social Vulnerability)",
        fontsize=13, fontweight="bold",
    )
    ax.set_ylim(0, 100)
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=9)
    plt.tight_layout()
    cpath = os.path.join(OUTPUT_DIR, "sdoh_top10_states.png")
    plt.savefig(cpath, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  ✓ Chart → {cpath}")


# ─────────────────────────────────────────────────────────────────────────────
# 9. TABLEAU EXPORT
# ─────────────────────────────────────────────────────────────────────────────
def export_tableau(df):
    section("EXPORTING TABLEAU-READY DATASET")

    col_map = {
        "countyfips":              "County FIPS",
        "countyname":              "County Name",
        "stateabbr":               "State Abbr",
        "statedesc":               "State Name",
        "pct_poverty":             "Poverty Rate (%)",
        "pct_uninsured":           "Uninsured Rate (%)",
        "food_desert_score":       "Food Desert Score",
        "pct_housing_cost_burdened":"Housing Cost Burdened (%)",
        "pct_no_vehicle":          "No Vehicle (%)",
        "pct_less_than_hs":        "Less Than HS Education (%)",
        "sdoh_vulnerability_index":"SDOH Vulnerability Index",
        "vulnerability_tier":      "Vulnerability Tier",
        "diabetes_crudeprev":      "Diabetes Prevalence (%)",
        "obesity_crudeprev":       "Obesity Prevalence (%)",
        "mhlth_crudeprev":         "Poor Mental Health (%)",
        "chd_crudeprev":           "Heart Disease (%)",
        "casthma_crudeprev":       "Asthma (%)",
    }

    export = df[[c for c in col_map if c in df.columns]].rename(columns=col_map)
    out    = os.path.join(OUTPUT_DIR, "sdoh_export_tableau.csv")
    export.to_csv(out, index=False)
    print(f"  ✓ {len(export):,} rows | saved → {out}")
    print("\n  Columns:")
    for col in export.columns:
        print(f"    • {col}")
    return export


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    print("\n" + "="*62)
    print("  NATIONAL SDOH INDEX & HEALTH OUTCOMES PIPELINE")
    print("  Author: Quinton Banks | github.com/QBanks002")
    print("="*62)

    # Cache check — skip re-downloading if raw CSVs already exist from a prior run
    places_cache = os.path.join(OUTPUT_DIR, "sdoh_places_raw.csv")
    food_cache   = os.path.join(OUTPUT_DIR, "sdoh_food_access_raw.csv")

    if os.path.exists(places_cache):
        print(f"  ↩ Loading cached PLACES data from {places_cache}")
        places = pd.read_csv(places_cache, dtype={"countyfips": str})
    else:
        places = fetch_places()

    if os.path.exists(food_cache):
        print(f"  ↩ Loading cached FARA data from {food_cache}")
        food = pd.read_csv(food_cache, dtype={"countyfips": str})
    else:
        food = fetch_food_access()

    acs       = fetch_acs()
    insurance = fetch_insurance()

    master = merge_datasets(places, food, acs, insurance)
    master = build_vulnerability_index(master)
    master.to_csv(os.path.join(OUTPUT_DIR, "sdoh_master.csv"), index=False)
    print(f"\n  ✓ Master dataset → {OUTPUT_DIR}/sdoh_master.csv")

    run_correlation_analysis(master)
    state_summary(master)
    export_tableau(master)

    print("\n" + "="*62)
    print("  PIPELINE COMPLETE")
    print("  All outputs in ./data/")
    print("  Next: Load sdoh_export_tableau.csv into Tableau")
    print("="*62 + "\n")


if __name__ == "__main__":
    main()
