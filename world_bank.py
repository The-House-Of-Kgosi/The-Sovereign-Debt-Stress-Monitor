"""
World Bank Open Data API ingestion.
No API key required. Rate limit: ~100 req/min.
Docs: https://datahelpdesk.worldbank.org/knowledgebase/articles/898581
"""
import httpx
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential
from typing import Optional
from app.core.config import settings

log = structlog.get_logger()

# ── Indicator catalogue ────────────────────────────────────────────────────
# Maps our internal code → World Bank series code

WB_INDICATORS = {
    # Fiscal
    "debt_gdp_pct":         "GC.DOD.TOTL.GD.ZS",   # Central govt debt % GDP
    "fiscal_balance_gdp":   "GC.BAL.CASH.GD.ZS",   # Cash surplus/deficit % GDP
    "tax_revenue_gdp":      "GC.TAX.TOTL.GD.ZS",   # Tax revenue % GDP
    "govt_expenditure_gdp": "GC.XPN.TOTL.GD.ZS",   # Govt expenditure % GDP
    "interest_revenue_pct": "GC.XPN.INTP.RV.ZS",   # Interest payments % revenue

    # External
    "current_account_gdp":  "BN.CAB.XOKA.GD.ZS",   # Current account % GDP
    "reserves_months":      "FI.RES.TOTL.MO",        # Total reserves (months of imports)
    "external_debt_gdp":    "DT.DOD.DECT.GD.ZS",    # External debt % GNI
    "debt_service_exports": "DT.TDS.DECT.EX.ZS",    # Debt service % exports
    "fdi_inflows_gdp":      "BX.KLT.DINV.WD.GD.ZS", # FDI inflows % GDP

    # Growth
    "gdp_growth":           "NY.GDP.MKTP.KD.ZG",    # GDP growth (annual %)
    "gdp_per_capita_usd":   "NY.GDP.PCAP.CD",        # GDP per capita current USD
    "gni_per_capita":       "NY.GNP.PCAP.CD",        # GNI per capita current USD
    "unemployment_rate":    "SL.UEM.TOTL.ZS",        # Unemployment % total labour force
    "poverty_headcount":    "SI.POV.DDAY",            # Poverty headcount at $2.15/day

    # Monetary & prices
    "inflation_cpi":        "FP.CPI.TOTL.ZG",        # Inflation CPI annual %
    "broad_money_growth":   "FM.LBL.BMNY.ZG",        # Broad money growth
    "domestic_credit_gdp":  "FS.AST.DOMS.GD.ZS",    # Domestic credit % GDP

    # Demographics / structural
    "population":           "SP.POP.TOTL",            # Total population
    "population_growth":    "SP.POP.GROW",            # Population growth %
}

BASE   = settings.WORLD_BANK_API
PER_PG = 100   # Max records per page


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def fetch_indicator(
    client: httpx.AsyncClient,
    iso2: str,
    indicator_code: str,
    wb_code: str,
    start_year: int = 2000,
    end_year:   int = 2024,
) -> list[dict]:
    """
    Fetch one indicator for one country across a date range.
    Returns list of {year, value, is_forecast} dicts.
    """
    url = (
        f"{BASE}/country/{iso2}/indicator/{wb_code}"
        f"?format=json&per_page={PER_PG}"
        f"&mrv={(end_year - start_year + 1)}&date={start_year}:{end_year}"
    )
    log.debug("wb_fetch", country=iso2, indicator=indicator_code)
    resp = await client.get(url, timeout=30.0)
    resp.raise_for_status()

    data = resp.json()
    if not data or len(data) < 2 or not data[1]:
        return []

    results = []
    for entry in data[1]:
        if entry.get("value") is None:
            continue
        results.append({
            "year":        int(entry["date"]),
            "value":       float(entry["value"]),
            "is_forecast": False,
        })
    return results


async def fetch_country_metadata(client: httpx.AsyncClient) -> list[dict]:
    """
    Fetch World Bank country classifications — income group, lending category, region.
    Primary source for country metadata (not Wikipedia).
    """
    url = f"{BASE}/country?format=json&per_page=300"
    log.info("wb_fetch_country_metadata")
    resp = await client.get(url, timeout=30.0)
    resp.raise_for_status()

    data = resp.json()
    if not data or len(data) < 2:
        return []

    countries = []
    for c in data[1]:
        if not c.get("iso2Code") or c["iso2Code"] == "":
            continue
        # Skip aggregates (World Bank includes regional aggregates)
        if c.get("region", {}).get("id", "") == "NA":
            continue

        countries.append({
            "iso2":          c["iso2Code"].upper(),
            "iso3":          c["id"].upper(),
            "name":          c["name"],
            "income_group":  _map_income(c.get("incomeLevel", {}).get("id", "")),
            "wb_lending_cat":c.get("lendingType", {}).get("value", ""),
            "region":        c.get("region", {}).get("value", ""),
            "latitude":      float(c["latitude"])  if c.get("latitude")  else None,
            "longitude":     float(c["longitude"]) if c.get("longitude") else None,
        })
    log.info("wb_country_metadata_fetched", count=len(countries))
    return countries


async def fetch_all_indicators_for_country(
    client: httpx.AsyncClient,
    iso2:   str,
    start_year: int = 2010,
    end_year:   int = 2024,
) -> dict:
    """
    Fetch all tracked indicators for a single country.
    Returns {indicator_code: [{year, value, is_forecast}]}
    """
    result = {}
    for code, wb_code in WB_INDICATORS.items():
        try:
            rows = await fetch_indicator(client, iso2, code, wb_code, start_year, end_year)
            if rows:
                result[code] = rows
        except Exception as e:
            log.warning("wb_indicator_failed", country=iso2, indicator=code, error=str(e))
    return result


# ── Income group mapping ───────────────────────────────────────────────────

def _map_income(wb_id: str) -> Optional[str]:
    MAP = {
        "LIC":  "low_income",
        "LMC":  "lower_middle_income",
        "UMC":  "upper_middle_income",
        "HIC":  "high_income",
        "INX":  None,  # Not classified
    }
    return MAP.get(wb_id)
