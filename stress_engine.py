"""
Sovereign Debt Stress Engine
==============================
Composite stress score (0–100) across five analytical dimensions.

Theoretical framework:
  - Reinhart & Rogoff (2010): "Growth in a Time of Debt" — debt overhang thresholds
  - Kaminsky & Reinhart (1999): "The Twin Crises" — early warning indicators
  - IMF Debt Sustainability Analysis (DSA) framework — benchmark thresholds by country type
  - Catão & Milesi-Ferretti (2014): external imbalance indicators

Five dimensions:
  1. Fiscal Sustainability   (25% weight) — debt levels, fiscal balance, interest burden
  2. External Vulnerability  (25% weight) — current account, reserves, external debt
  3. Growth Trajectory       (20% weight) — GDP growth, per capita income, unemployment
  4. Monetary Stability      (15% weight) — inflation, credit growth
  5. Debt Sustainability     (15% weight) — debt service, debt composition risk
"""

import structlog
from typing import Optional
import numpy as np

log = structlog.get_logger()

# ── IMF DSA threshold sets by country income group ────────────────────────
# Source: IMF Debt Sustainability Framework for Market Access Countries (MAC DSA)
# and Low-Income Country DSA (LIC DSA)

DSA_THRESHOLDS = {
    "high_income": {
        "debt_gdp_warn": 60.0,   "debt_gdp_stress": 90.0,
        "fiscal_warn":   -3.0,   "fiscal_stress":   -7.0,
        "reserves_warn":  3.0,   "reserves_stress":  1.5,
        "ca_warn":       -4.0,   "ca_stress":        -8.0,
        "inflation_warn": 5.0,   "inflation_stress": 10.0,
        "ext_debt_warn": 60.0,   "ext_debt_stress":  90.0,
    },
    "upper_middle_income": {
        "debt_gdp_warn": 55.0,   "debt_gdp_stress": 75.0,
        "fiscal_warn":   -3.5,   "fiscal_stress":   -6.0,
        "reserves_warn":  3.5,   "reserves_stress":  2.0,
        "ca_warn":       -5.0,   "ca_stress":       -9.0,
        "inflation_warn": 7.0,   "inflation_stress": 15.0,
        "ext_debt_warn": 55.0,   "ext_debt_stress":  80.0,
    },
    "lower_middle_income": {
        "debt_gdp_warn": 45.0,   "debt_gdp_stress": 65.0,
        "fiscal_warn":   -4.0,   "fiscal_stress":   -7.0,
        "reserves_warn":  4.0,   "reserves_stress":  2.5,
        "ca_warn":       -6.0,   "ca_stress":       -10.0,
        "inflation_warn": 9.0,   "inflation_stress": 20.0,
        "ext_debt_warn": 50.0,   "ext_debt_stress":  75.0,
    },
    "low_income": {
        "debt_gdp_warn": 35.0,   "debt_gdp_stress": 55.0,
        "fiscal_warn":   -4.5,   "fiscal_stress":   -8.0,
        "reserves_warn":  4.5,   "reserves_stress":  3.0,
        "ca_warn":       -7.0,   "ca_stress":       -12.0,
        "inflation_warn": 12.0,  "inflation_stress": 25.0,
        "ext_debt_warn": 40.0,   "ext_debt_stress":  65.0,
    },
}

DEFAULT_THRESHOLDS = DSA_THRESHOLDS["upper_middle_income"]

DIMENSION_WEIGHTS = {
    "fiscal":   0.25,
    "external": 0.25,
    "growth":   0.20,
    "monetary": 0.15,
    "debt":     0.15,
}


def _get_thresholds(income_group: Optional[str]) -> dict:
    return DSA_THRESHOLDS.get(income_group or "", DEFAULT_THRESHOLDS)


def _score_value(
    value:        float,
    warn_thresh:  float,
    stress_thresh:float,
    higher_is_bad: bool = True,
) -> float:
    """
    Returns 0–100 score. Higher = more stress.
    Linearly interpolates between thresholds, caps at extremes.
    """
    if higher_is_bad:
        if value <= warn_thresh:     return 0.0
        if value >= stress_thresh:   return 100.0
        span = stress_thresh - warn_thresh
        return 100.0 * (value - warn_thresh) / span
    else:
        # Lower is bad (e.g. reserves, GDP growth)
        if value >= warn_thresh:     return 0.0
        if value <= stress_thresh:   return 100.0
        span = warn_thresh - stress_thresh
        return 100.0 * (warn_thresh - value) / span


def compute_fiscal_score(
    indicators:   dict,
    income_group: Optional[str],
    has_imf_prog: bool = False,
    has_restructured: bool = False,
) -> tuple[float, list[dict]]:
    """
    Fiscal sustainability dimension.
    Inputs: debt_gdp_pct, fiscal_balance_gdp, interest_revenue_pct
    """
    t       = _get_thresholds(income_group)
    signals = []
    scores  = []

    # 1. Debt / GDP (Reinhart-Rogoff: 90% threshold for advanced; lower for EM)
    debt = indicators.get("debt_gdp_pct") or indicators.get("imf_debt_gdp")
    if debt is not None:
        s = _score_value(debt, t["debt_gdp_warn"], t["debt_gdp_stress"])
        scores.append(s * 0.50)  # Heaviest weight within fiscal
        if s > 50:
            signals.append({
                "code": "HIGH_DEBT_GDP",
                "label": "Elevated government debt-to-GDP",
                "value": debt, "threshold": t["debt_gdp_warn"],
                "severity": "high" if s > 70 else "medium",
            })

    # 2. Fiscal balance (cyclically adjusted is better but not always available)
    fb = indicators.get("fiscal_balance_gdp") or indicators.get("imf_fiscal_balance_gdp")
    if fb is not None:
        s = _score_value(fb, t["fiscal_warn"], t["fiscal_stress"], higher_is_bad=False)
        scores.append(s * 0.30)
        if s > 50:
            signals.append({
                "code": "FISCAL_DEFICIT",
                "label": "Large fiscal deficit",
                "value": fb, "threshold": t["fiscal_warn"],
                "severity": "high" if s > 70 else "medium",
            })

    # 3. Interest / revenue (debt affordability — Reinhart-Rogoff's preferred metric)
    ir = indicators.get("interest_revenue_pct")
    if ir is not None:
        s = _score_value(ir, 15.0, 35.0)
        scores.append(s * 0.20)
        if s > 60:
            signals.append({
                "code": "HIGH_INTEREST_BURDEN",
                "label": "High interest-to-revenue ratio",
                "value": ir, "threshold": 15.0,
                "severity": "high" if s > 75 else "medium",
            })

    # IMF programme in place = stress uplift (country is in distress)
    base_score = float(np.mean(scores)) if scores else 0.0
    if has_imf_prog:
        base_score = min(100.0, base_score + 15.0)
    if has_restructured:
        base_score = min(100.0, base_score + 10.0)

    return round(base_score, 1), signals


def compute_external_score(
    indicators:   dict,
    income_group: Optional[str],
) -> tuple[float, list[dict]]:
    """
    External vulnerability dimension.
    Kaminsky-Reinhart (1999) early warning indicators.
    """
    t       = _get_thresholds(income_group)
    signals = []
    scores  = []

    # 1. Reserves (months of imports) — KEY Kaminsky-Reinhart signal
    res = indicators.get("reserves_months") or indicators.get("imf_reserves_months")
    if res is not None:
        s = _score_value(res, t["reserves_warn"], t["reserves_stress"], higher_is_bad=False)
        scores.append(s * 0.35)
        if s > 50:
            signals.append({
                "code": "LOW_RESERVES",
                "label": "Reserve coverage below IMF adequacy threshold",
                "value": res, "threshold": t["reserves_warn"],
                "severity": "high" if s > 75 else "medium",
            })

    # 2. Current account balance
    ca = indicators.get("current_account_gdp") or indicators.get("imf_current_account")
    if ca is not None:
        s = _score_value(ca, t["ca_warn"], t["ca_stress"], higher_is_bad=False)
        scores.append(s * 0.30)
        if s > 50:
            signals.append({
                "code": "CURRENT_ACCOUNT_DEFICIT",
                "label": "Persistent current account deficit",
                "value": ca, "threshold": t["ca_warn"],
                "severity": "high" if s > 70 else "medium",
            })

    # 3. External debt / GDP
    ext_d = indicators.get("external_debt_gdp") or indicators.get("imf_external_debt_gdp")
    if ext_d is not None:
        s = _score_value(ext_d, t["ext_debt_warn"], t["ext_debt_stress"])
        scores.append(s * 0.20)
        if s > 50:
            signals.append({
                "code": "HIGH_EXTERNAL_DEBT",
                "label": "Elevated external debt burden",
                "value": ext_d, "threshold": t["ext_debt_warn"],
                "severity": "high" if s > 70 else "medium",
            })

    # 4. Debt service / exports
    ds = indicators.get("debt_service_exports")
    if ds is not None:
        s = _score_value(ds, 15.0, 30.0)
        scores.append(s * 0.15)

    return round(float(np.mean(scores)) if scores else 0.0, 1), signals


def compute_growth_score(
    indicators:   dict,
    income_group: Optional[str],
) -> tuple[float, list[dict]]:
    """Growth trajectory dimension."""
    signals = []
    scores  = []

    # 1. Real GDP growth
    g = indicators.get("gdp_growth") or indicators.get("imf_gdp_growth")
    if g is not None:
        # Threshold varies by income level
        warn  = 1.5 if income_group in ("low_income","lower_middle_income") else 0.5
        s     = _score_value(g, warn, -3.0, higher_is_bad=False)
        scores.append(s * 0.50)
        if s > 50:
            signals.append({
                "code": "LOW_GROWTH",
                "label": "Weak GDP growth",
                "value": g, "threshold": warn,
                "severity": "high" if s > 75 else "medium",
            })

    # 2. Unemployment
    u = indicators.get("unemployment_rate") or indicators.get("imf_unemployment")
    if u is not None:
        s = _score_value(u, 8.0, 20.0)
        scores.append(s * 0.30)
        if s > 60:
            signals.append({
                "code": "HIGH_UNEMPLOYMENT",
                "label": "Elevated unemployment rate",
                "value": u, "threshold": 8.0,
                "severity": "medium",
            })

    # 3. GDP per capita (absolute level — lower income = higher base vulnerability)
    pc = indicators.get("gdp_per_capita_usd") or indicators.get("imf_gdp_usd_bn")
    if pc is not None and pc < 5000:
        s  = max(0, min(100, (5000 - pc) / 50))
        scores.append(s * 0.20)

    return round(float(np.mean(scores)) if scores else 0.0, 1), signals


def compute_monetary_score(
    indicators:   dict,
    income_group: Optional[str],
) -> tuple[float, list[dict]]:
    """Monetary stability dimension."""
    t       = _get_thresholds(income_group)
    signals = []
    scores  = []

    # 1. Inflation (CPI)
    inf = indicators.get("inflation_cpi") or indicators.get("imf_inflation")
    if inf is not None:
        s = _score_value(inf, t["inflation_warn"], t["inflation_stress"])
        scores.append(s * 0.55)
        if s > 50:
            signals.append({
                "code": "HIGH_INFLATION",
                "label": "Above-target inflation",
                "value": inf, "threshold": t["inflation_warn"],
                "severity": "high" if s > 75 else "medium",
            })

    # 2. Domestic credit / GDP (credit boom signal — Kaminsky-Reinhart)
    cr = indicators.get("domestic_credit_gdp")
    if cr is not None:
        # Rapid expansion above 90% signals financial instability
        s = _score_value(cr, 90.0, 150.0)
        scores.append(s * 0.25)

    # 3. Broad money growth
    bmg = indicators.get("broad_money_growth")
    if bmg is not None:
        s = _score_value(bmg, 15.0, 40.0)
        scores.append(s * 0.20)

    return round(float(np.mean(scores)) if scores else 0.0, 1), signals


def compute_composite_score(
    indicators:   dict,
    income_group: Optional[str],
    has_imf_programme: bool = False,
    has_restructured: bool = False,
    paris_club_debtor: bool = False,
) -> dict:
    """
    Compute all five dimension scores and the weighted composite.
    Returns full scoring breakdown for storage and display.
    """
    fiscal_score,   fiscal_signals   = compute_fiscal_score(
        indicators, income_group, has_imf_programme, has_restructured
    )
    external_score, external_signals = compute_external_score(indicators, income_group)
    growth_score,   growth_signals   = compute_growth_score(indicators, income_group)
    monetary_score, monetary_signals = compute_monetary_score(indicators, income_group)

    # Debt sustainability — composite of fiscal + external debt signals
    debt_signals = []
    d_scores     = []
    if indicators.get("debt_gdp_pct") and indicators.get("interest_revenue_pct"):
        # Reinhart-Rogoff: interest/revenue > 25% + debt/GDP > threshold = high distress
        if (indicators["debt_gdp_pct"] > 70 and indicators["interest_revenue_pct"] > 20):
            d_scores.append(75.0)
            debt_signals.append({
                "code": "DEBT_AFFORDABILITY_STRESS",
                "label": "Debt affordability deteriorating (Reinhart-Rogoff signal)",
                "severity": "high",
            })
        else:
            d_scores.append(min(fiscal_score, external_score))
    if paris_club_debtor:
        d_scores.append(60.0)
        debt_signals.append({
            "code": "PARIS_CLUB_HISTORY",
            "label": "Paris Club debt treatment history",
            "severity": "medium",
        })
    debt_score = round(float(np.mean(d_scores)) if d_scores else (fiscal_score + external_score) / 2, 1)

    w = DIMENSION_WEIGHTS
    composite = round(
        fiscal_score   * w["fiscal"]   +
        external_score * w["external"] +
        growth_score   * w["growth"]   +
        monetary_score * w["monetary"] +
        debt_score     * w["debt"],
        1
    )
    composite = min(100.0, max(0.0, composite))

    all_signals = fiscal_signals + external_signals + growth_signals + monetary_signals + debt_signals

    return {
        "composite_stress_score": composite,
        "fiscal_score":           fiscal_score,
        "external_score":         external_score,
        "growth_score":           growth_score,
        "monetary_score":         monetary_score,
        "debt_score":             debt_score,
        "stress_tier":            _classify_tier(composite),
        "signals":                all_signals,
    }


def _classify_tier(score: float) -> str:
    if score >= 75: return "critical"
    if score >= 55: return "stressed"
    if score >= 38: return "elevated"
    if score >= 20: return "watch"
    return "stable"


def detect_early_warnings(
    indicators_current: dict,
    indicators_prior:   dict,
    income_group:       Optional[str],
) -> list[dict]:
    """
    Kaminsky-Reinhart (1999) signal approach:
    Compare current values to prior year — rapid deterioration triggers early warnings.
    """
    warnings = []
    t        = _get_thresholds(income_group)

    checks = [
        # (indicator, current_bad_direction, threshold, pct_change_warn, label, code)
        ("reserves_months",    False, t["reserves_warn"],  -15, "Reserve drawdown accelerating", "RESERVE_DRAWDOWN"),
        ("debt_gdp_pct",       True,  t["debt_gdp_warn"],  +10, "Debt ratio rising rapidly",     "DEBT_SURGE"),
        ("inflation_cpi",      True,  t["inflation_warn"], +50, "Inflation accelerating",        "INFLATION_SURGE"),
        ("current_account_gdp",False, t["ca_warn"],        -2,  "Current account deteriorating", "CA_DETERIORATION"),
        ("gdp_growth",         False, 0.0,                 -3,  "Growth shock detected",         "GROWTH_SHOCK"),
    ]

    for code_name, higher_bad, threshold, change_pct, label, signal_code in checks:
        cur  = indicators_current.get(code_name)
        prev = indicators_prior.get(code_name)
        if cur is None:
            continue
        # Already breached threshold
        if higher_bad and cur >= threshold:
            warnings.append({
                "signal_type":   signal_code,
                "signal_label":  label,
                "description":   f"Current value {cur:.1f} exceeds warning threshold {threshold:.1f}",
                "severity":      "high" if cur >= threshold * 1.3 else "medium",
                "indicator_code":code_name,
                "current_value": cur,
                "threshold_value": threshold,
                "direction":     "above",
            })
        elif not higher_bad and cur <= threshold:
            warnings.append({
                "signal_type":   signal_code,
                "signal_label":  label,
                "description":   f"Current value {cur:.1f} below warning threshold {threshold:.1f}",
                "severity":      "high" if cur <= threshold * 0.7 else "medium",
                "indicator_code":code_name,
                "current_value": cur,
                "threshold_value": threshold,
                "direction":     "below",
            })
        # Rapid change from prior year
        elif prev is not None and prev != 0:
            pct_change = (cur - prev) / abs(prev) * 100
            if higher_bad and pct_change >= change_pct:
                warnings.append({
                    "signal_type":   signal_code + "_TREND",
                    "signal_label":  label + " (trend)",
                    "description":   f"Changed {pct_change:.1f}% year-on-year",
                    "severity":      "medium",
                    "indicator_code":code_name,
                    "current_value": cur,
                    "threshold_value": threshold,
                    "direction":     "trend",
                })
            elif not higher_bad and pct_change <= change_pct:
                warnings.append({
                    "signal_type":   signal_code + "_TREND",
                    "signal_label":  label + " (trend)",
                    "description":   f"Changed {pct_change:.1f}% year-on-year",
                    "severity":      "medium",
                    "indicator_code":code_name,
                    "current_value": cur,
                    "threshold_value": threshold,
                    "direction":     "trend",
                })

    return warnings
