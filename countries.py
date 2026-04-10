from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc, func
from typing import Optional, List
from datetime import datetime

from app.core.database import get_db
from app.core.redis_client import cache_get, cache_set
from app.models.models import Country, IndicatorSnapshot, EarlyWarning, WatchlistItem
from app.schemas.schemas import (
    CountrySummary, CountryDetail, CountryIndicators,
    IndicatorSeries, IndicatorPoint, DSAResult, DSAThreshold,
    WatchlistAdd, WatchlistItem as WatchlistItemSchema,
)
from app.api.deps import get_current_user
from app.models.models import User
from app.services.stress_engine import DSA_THRESHOLDS, _get_thresholds, _classify_tier

router = APIRouter(prefix="/countries", tags=["countries"])

INDICATOR_META = {
    "debt_gdp_pct":          ("Government Debt / GDP",         "% of GDP",    "World Bank"),
    "fiscal_balance_gdp":    ("Fiscal Balance / GDP",          "% of GDP",    "World Bank"),
    "current_account_gdp":   ("Current Account Balance / GDP", "% of GDP",    "World Bank"),
    "reserves_months":       ("Reserve Coverage",              "months",      "World Bank"),
    "external_debt_gdp":     ("External Debt / GDP",           "% of GDP",    "World Bank"),
    "gdp_growth":            ("Real GDP Growth",               "% annual",    "World Bank"),
    "gdp_per_capita_usd":    ("GDP per Capita",                "USD",         "World Bank"),
    "inflation_cpi":         ("CPI Inflation",                 "% annual",    "World Bank"),
    "unemployment_rate":     ("Unemployment Rate",             "% labour force","World Bank"),
    "debt_service_exports":  ("Debt Service / Exports",        "% exports",   "World Bank"),
    "imf_debt_gdp":          ("IMF: Gross Govt Debt / GDP",    "% GDP",       "IMF WEO"),
    "imf_fiscal_balance_gdp":("IMF: Fiscal Balance / GDP",     "% GDP",       "IMF WEO"),
    "imf_gdp_growth":        ("IMF: Real GDP Growth",          "% annual",    "IMF WEO"),
    "imf_inflation":         ("IMF: CPI Inflation",            "% annual",    "IMF WEO"),
    "imf_current_account":   ("IMF: Current Account / GDP",   "% GDP",       "IMF WEO"),
}


@router.get("", response_model=List[CountrySummary])
def list_countries(
    region:       Optional[str]   = Query(None),
    income_group: Optional[str]   = Query(None),
    stress_tier:  Optional[str]   = Query(None),
    imf_programme:Optional[bool]  = Query(None),
    min_score:    Optional[float] = Query(None),
    search:       Optional[str]   = Query(None),
    sort_by:      str             = Query("composite_stress_score"),
    sort_dir:     str             = Query("desc"),
    g20_only:     Optional[bool]  = Query(None),
    limit:        int             = Query(200, le=300),
    current_user: User            = Depends(get_current_user),
    db:           Session         = Depends(get_db),
):
    cache_key = f"countries:list:{region}:{income_group}:{stress_tier}:{sort_by}:{sort_dir}"
    cached    = cache_get(cache_key)
    if cached:
        return cached

    q = db.query(Country)
    if region:        q = q.filter(Country.region.ilike(f"%{region}%"))
    if income_group:  q = q.filter(Country.income_group == income_group)
    if stress_tier:   q = q.filter(Country.stress_tier == stress_tier)
    if g20_only:      q = q.filter(Country.is_g20_member == True)
    if min_score:     q = q.filter(Country.composite_stress_score >= min_score)
    if imf_programme: q = q.filter(Country.imf_programme_type != "none")
    if search:
        t = f"%{search}%"
        q = q.filter(Country.name.ilike(t) | Country.iso2.ilike(t) | Country.iso3.ilike(t))

    col = getattr(Country, sort_by, Country.composite_stress_score)
    q = q.order_by(desc(col) if sort_dir == "desc" else asc(col))

    countries = q.limit(limit).all()

    # Attach warning counts
    warning_counts = {
        r[0]: r[1] for r in
        db.query(EarlyWarning.country_iso2, func.count(EarlyWarning.id))
        .filter(EarlyWarning.is_active == True)
        .group_by(EarlyWarning.country_iso2)
        .all()
    }

    result = []
    for c in countries:
        summary = CountrySummary.model_validate(c)
        summary.n_active_warnings = warning_counts.get(c.iso2, 0)
        result.append(summary.model_dump())

    cache_set(cache_key, result, ttl=300)
    return result


@router.get("/{iso2}", response_model=CountryDetail)
def get_country(
    iso2:         str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db),
):
    cache_key = f"country:{iso2.upper()}"
    cached    = cache_get(cache_key)
    if cached:
        return cached

    c = db.query(Country).filter(Country.iso2 == iso2.upper()).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Country {iso2} not found")

    warnings = db.query(EarlyWarning).filter_by(country_iso2=iso2.upper(), is_active=True).all()
    detail   = CountryDetail.model_validate(c)
    detail.early_warnings = [_ew_out(w) for w in warnings]
    result   = detail.model_dump()
    cache_set(cache_key, result, ttl=600)
    return result


@router.get("/{iso2}/indicators", response_model=CountryIndicators)
def get_country_indicators(
    iso2:         str,
    start_year:   int             = Query(2010),
    end_year:     int             = Query(2024),
    current_user: User            = Depends(get_current_user),
    db:           Session         = Depends(get_db),
):
    iso2 = iso2.upper()
    c    = db.query(Country).filter_by(iso2=iso2).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Country {iso2} not found")

    cache_key = f"indicators:{iso2}:{start_year}:{end_year}"
    cached    = cache_get(cache_key)
    if cached:
        return cached

    rows = (
        db.query(IndicatorSnapshot)
        .filter(
            IndicatorSnapshot.country_iso2 == iso2,
            IndicatorSnapshot.snapshot_date >= datetime(start_year, 1, 1),
            IndicatorSnapshot.snapshot_date <= datetime(end_year, 12, 31),
        )
        .order_by(IndicatorSnapshot.indicator_code, IndicatorSnapshot.snapshot_date)
        .all()
    )

    by_code: dict = {}
    for row in rows:
        if row.value is None: continue
        if row.indicator_code not in by_code:
            by_code[row.indicator_code] = []
        by_code[row.indicator_code].append(
            IndicatorPoint(year=row.snapshot_date.year, value=row.value, is_forecast=row.is_forecast)
        )

    series = []
    for code, points in by_code.items():
        meta = INDICATOR_META.get(code, (code, "", ""))
        series.append(IndicatorSeries(
            code=code, name=meta[0], unit=meta[1], source=meta[2], data=points
        ))

    result = CountryIndicators(iso2=iso2, name=c.name, series=series).model_dump()
    cache_set(cache_key, result, ttl=1800)
    return result


@router.get("/{iso2}/dsa", response_model=DSAResult)
def get_dsa(
    iso2:         str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db),
):
    """Debt Sustainability Analysis — IMF-framework threshold assessment."""
    iso2 = iso2.upper()
    c    = db.query(Country).filter_by(iso2=iso2).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Country {iso2} not found")

    income_group = str(c.income_group) if c.income_group else "upper_middle_income"
    t            = _get_thresholds(income_group)

    # Get latest indicator values
    latest = {}
    for row in db.query(IndicatorSnapshot).filter_by(country_iso2=iso2).order_by(
        IndicatorSnapshot.indicator_code, IndicatorSnapshot.snapshot_date.desc()
    ).all():
        if row.indicator_code not in latest and row.value is not None:
            latest[row.indicator_code] = row.value

    def _threshold_item(code, label, unit, warn, stress, higher_bad=True):
        val    = latest.get(code)
        score  = 0.0
        status = "no_data"
        if val is not None:
            from app.services.stress_engine import _score_value
            score = _score_value(val, warn, stress, higher_is_bad=higher_bad)
            status = "stress" if score >= 75 else "warn" if score >= 40 else "watch" if score >= 15 else "ok"
        return DSAThreshold(
            indicator=code, label=label, unit=unit,
            current_value=val, warn_threshold=warn, stress_threshold=stress,
            score=round(score, 1), status=status,
        )

    thresholds = [
        _threshold_item("debt_gdp_pct",        "Government Debt",    "% GDP",    t["debt_gdp_warn"],   t["debt_gdp_stress"]),
        _threshold_item("fiscal_balance_gdp",  "Fiscal Balance",     "% GDP",    t["fiscal_warn"],     t["fiscal_stress"],     False),
        _threshold_item("reserves_months",     "Reserve Coverage",   "months",   t["reserves_warn"],   t["reserves_stress"],   False),
        _threshold_item("current_account_gdp", "Current Account",    "% GDP",    t["ca_warn"],         t["ca_stress"],         False),
        _threshold_item("inflation_cpi",       "CPI Inflation",      "% annual", t["inflation_warn"],  t["inflation_stress"]),
        _threshold_item("external_debt_gdp",   "External Debt",      "% GDP",    t["ext_debt_warn"],   t["ext_debt_stress"]),
        _threshold_item("interest_revenue_pct","Interest / Revenue", "%",        15.0,                 35.0),
    ]

    breached  = [th for th in thresholds if th.status in ("warn","stress")]
    narrative = _generate_dsa_narrative(c.name, thresholds, income_group, c.imf_programme_type)
    overall   = "high_risk" if any(t.status == "stress" for t in thresholds) else \
                "moderate_risk" if breached else "low_risk"

    return DSAResult(
        iso2=iso2, country_name=c.name,
        overall_assessment=overall, thresholds=thresholds, narrative=narrative,
    )


@router.get("/{iso2}/trigger-refresh")
def trigger_refresh(
    iso2:         str,
    current_user: User    = Depends(get_current_user),
):
    """Trigger on-demand score recomputation for one country."""
    from app.tasks.celery_app import recompute_single_country
    recompute_single_country.delay(iso2.upper())
    return {"message": f"Recomputation queued for {iso2.upper()}"}


@router.post("/watchlist", response_model=dict)
def add_to_watchlist(
    body:         WatchlistAdd,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db),
):
    existing = db.query(WatchlistItem).filter_by(
        user_id=current_user.id, country_iso2=body.iso2.upper()
    ).first()
    if existing:
        return {"message": "Already on watchlist"}
    db.add(WatchlistItem(user_id=current_user.id, country_iso2=body.iso2.upper(), note=body.note))
    db.commit()
    return {"message": "Added to watchlist"}


@router.get("/watchlist/me", response_model=List[WatchlistItemSchema])
def get_watchlist(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db),
):
    items = (
        db.query(WatchlistItem, Country)
        .join(Country, WatchlistItem.country_iso2 == Country.iso2)
        .filter(WatchlistItem.user_id == current_user.id)
        .all()
    )
    return [
        WatchlistItemSchema(
            iso2=w.country_iso2, country_name=c.name, note=w.note,
            added_at=w.added_at, stress_score=c.composite_stress_score,
            stress_tier=str(c.stress_tier),
        ) for w, c in items
    ]


# ── Helpers ────────────────────────────────────────────────────────────────

def _ew_out(w):
    from app.schemas.schemas import EarlyWarningOut
    return EarlyWarningOut.model_validate(w)


def _generate_dsa_narrative(name, thresholds, income_group, programme_type) -> str:
    breached = [t for t in thresholds if t.status in ("warn","stress")]
    if not breached:
        return (
            f"{name} currently shows no indicators in breach of IMF DSA warning thresholds "
            f"for {income_group.replace('_', ' ')} economies. Debt dynamics appear sustainable "
            f"under current baseline assumptions."
        )
    breach_labels = [t.label for t in breached]
    prog_note = (
        f" {name} is currently under an IMF {str(programme_type).upper()} arrangement, "
        f"which provides balance of payments support but also signals existing distress."
    ) if programme_type not in ("none", None, "") else ""

    return (
        f"{name} has {len(breached)} indicator(s) breaching IMF DSA warning thresholds: "
        f"{', '.join(breach_labels)}.{prog_note} "
        f"These signals align with the Kaminsky-Reinhart early warning framework for "
        f"potential sovereign stress. Enhanced monitoring recommended."
    )
