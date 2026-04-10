"""
Celery application + background data refresh tasks.

Workers:
  celery -A app.tasks.celery_app worker --loglevel=info

Beat scheduler (periodic refresh):
  celery -A app.tasks.celery_app beat --loglevel=info

Tasks:
  - refresh_world_bank_data    : Daily, all countries, all WB indicators
  - refresh_imf_data           : Daily, all countries, all IMF WEO indicators
  - recompute_stress_scores    : After each data refresh
  - detect_early_warnings_task : After stress score recomputation
"""
import asyncio
import httpx
import structlog
from celery import Celery
from celery.schedules import crontab
from datetime import datetime

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging

configure_logging()
log = structlog.get_logger()

celery_app = Celery(
    "sovereign_stress",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)

# ── Periodic schedule ──────────────────────────────────────────────────────
celery_app.conf.beat_schedule = {
    "refresh-world-bank-daily": {
        "task":     "app.tasks.celery_app.refresh_world_bank_data",
        "schedule": crontab(hour=2, minute=0),   # 02:00 UTC daily
    },
    "refresh-imf-daily": {
        "task":     "app.tasks.celery_app.refresh_imf_data",
        "schedule": crontab(hour=3, minute=0),   # 03:00 UTC daily
    },
    "recompute-scores-daily": {
        "task":     "app.tasks.celery_app.recompute_all_stress_scores",
        "schedule": crontab(hour=4, minute=0),   # 04:00 UTC daily
    },
}


# ── Tasks ──────────────────────────────────────────────────────────────────

@celery_app.task(bind=True, name="app.tasks.celery_app.refresh_world_bank_data",
                 max_retries=3, default_retry_delay=300)
def refresh_world_bank_data(self):
    """Pull latest World Bank indicators for all tracked countries."""
    from app.models.models import Country, IndicatorSnapshot, DataRefreshJob
    from app.services.world_bank import fetch_all_indicators_for_country, WB_INDICATORS

    db  = SessionLocal()
    job = DataRefreshJob(job_type="world_bank", status="running", started_at=datetime.utcnow())
    db.add(job); db.commit()

    try:
        countries    = db.query(Country).filter(Country.imf_member == True).all()
        updated      = 0
        written      = 0

        async def _run():
            nonlocal updated, written
            async with httpx.AsyncClient() as client:
                for country in countries:
                    try:
                        indicators = await fetch_all_indicators_for_country(
                            client, country.iso2
                        )
                        _write_indicators(db, country.iso2, indicators, "WB")
                        written  += sum(len(v) for v in indicators.values())
                        updated  += 1
                        if updated % 20 == 0:
                            log.info("wb_refresh_progress", done=updated, total=len(countries))
                    except Exception as e:
                        log.warning("wb_country_failed", country=country.iso2, error=str(e))

        asyncio.run(_run())

        job.status            = "done"
        job.countries_updated = updated
        job.indicators_written= written
        job.completed_at      = datetime.utcnow()
        db.commit()
        log.info("wb_refresh_complete", countries=updated, indicators=written)

    except Exception as exc:
        job.status        = "failed"
        job.error_message = str(exc)
        job.completed_at  = datetime.utcnow()
        db.commit()
        raise self.retry(exc=exc)
    finally:
        db.close()


@celery_app.task(bind=True, name="app.tasks.celery_app.refresh_imf_data",
                 max_retries=3, default_retry_delay=300)
def refresh_imf_data(self):
    """Pull IMF WEO indicators for all tracked countries."""
    from app.models.models import Country, DataRefreshJob
    from app.services.imf_api import fetch_all_imf_indicators, fetch_imf_programmes

    db  = SessionLocal()
    job = DataRefreshJob(job_type="imf", status="running", started_at=datetime.utcnow())
    db.add(job); db.commit()

    try:
        countries = db.query(Country).all()
        iso3_list = [c.iso3 for c in countries if c.iso3]
        iso3_to_iso2 = {c.iso3: c.iso2 for c in countries if c.iso3}

        async def _run():
            async with httpx.AsyncClient() as client:
                # Indicators
                result = await fetch_all_imf_indicators(client, iso3_list)
                written = 0
                for code, country_data in result.items():
                    for iso3, rows in country_data.items():
                        iso2 = iso3_to_iso2.get(iso3)
                        if not iso2: continue
                        _write_indicators(db, iso2, {code: rows}, "IMF")
                        written += len(rows)

                # Programmes
                progs = await fetch_imf_programmes(client)
                for prog in progs:
                    iso2 = iso3_to_iso2.get(prog["iso3"])
                    if not iso2: continue
                    c = db.query(Country).filter_by(iso2=iso2).first()
                    if c:
                        c.imf_programme_type = prog["programme_type"][:10]
                db.commit()
                return written

        written = asyncio.run(_run())
        job.status             = "done"
        job.countries_updated  = len(iso3_list)
        job.indicators_written = written
        job.completed_at       = datetime.utcnow()
        db.commit()
        log.info("imf_refresh_complete", written=written)

    except Exception as exc:
        job.status        = "failed"
        job.error_message = str(exc)
        job.completed_at  = datetime.utcnow()
        db.commit()
        raise self.retry(exc=exc)
    finally:
        db.close()


@celery_app.task(name="app.tasks.celery_app.recompute_all_stress_scores")
def recompute_all_stress_scores():
    """
    Recompute composite stress scores for all countries using latest indicators.
    Runs after data refresh jobs complete.
    """
    from app.models.models import Country, IndicatorSnapshot, EarlyWarning
    from app.services.stress_engine import compute_composite_score, detect_early_warnings
    from sqlalchemy import func
    from datetime import date

    db = SessionLocal()
    try:
        countries = db.query(Country).all()
        log.info("score_recompute_start", count=len(countries))
        updated = 0

        for country in countries:
            try:
                # Get latest value per indicator
                latest_indicators = _get_latest_indicators(db, country.iso2)
                prior_indicators  = _get_prior_indicators(db, country.iso2, years_back=1)

                if not latest_indicators:
                    continue

                result = compute_composite_score(
                    indicators=latest_indicators,
                    income_group=str(country.income_group) if country.income_group else None,
                    has_imf_programme=country.imf_programme_type not in ("none", None, ""),
                    has_restructured=country.has_restructured_since_2000,
                    paris_club_debtor=country.paris_club_debtor,
                )

                country.composite_stress_score = result["composite_stress_score"]
                country.fiscal_score           = result["fiscal_score"]
                country.external_score         = result["external_score"]
                country.growth_score           = result["growth_score"]
                country.monetary_score         = result["monetary_score"]
                country.debt_score             = result["debt_score"]
                country.stress_tier            = result["stress_tier"]
                country.last_updated           = datetime.utcnow()

                # Early warnings
                db.query(EarlyWarning).filter_by(country_iso2=country.iso2, is_active=True).update({"is_active": False})
                warnings = detect_early_warnings(latest_indicators, prior_indicators,
                                                  str(country.income_group) if country.income_group else None)
                for w in warnings:
                    db.add(EarlyWarning(country_iso2=country.iso2, **w))

                updated += 1
            except Exception as e:
                log.warning("score_compute_failed", country=country.iso2, error=str(e))

        db.commit()
        log.info("score_recompute_done", updated=updated)
        return updated
    finally:
        db.close()


@celery_app.task(name="app.tasks.celery_app.recompute_single_country")
def recompute_single_country(iso2: str):
    """Recompute stress score for a single country — triggered on demand."""
    from app.models.models import Country, EarlyWarning
    from app.services.stress_engine import compute_composite_score, detect_early_warnings

    db = SessionLocal()
    try:
        country = db.query(Country).filter_by(iso2=iso2).first()
        if not country: return

        latest = _get_latest_indicators(db, iso2)
        prior  = _get_prior_indicators(db, iso2, years_back=1)
        if not latest: return

        result = compute_composite_score(
            indicators=latest,
            income_group=str(country.income_group) if country.income_group else None,
            has_imf_programme=country.imf_programme_type not in ("none", None, ""),
            has_restructured=country.has_restructured_since_2000,
            paris_club_debtor=country.paris_club_debtor,
        )
        country.composite_stress_score = result["composite_stress_score"]
        country.stress_tier            = result["stress_tier"]
        country.last_updated           = datetime.utcnow()
        db.commit()
        log.info("single_country_recomputed", iso2=iso2, score=result["composite_stress_score"])
    finally:
        db.close()


# ── Helpers ────────────────────────────────────────────────────────────────

def _write_indicators(db, iso2: str, indicators: dict, source: str):
    """Upsert indicator snapshots."""
    from app.models.models import IndicatorSnapshot
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    for code, rows in indicators.items():
        for row in rows:
            snap_date = datetime(row["year"], 1, 1)
            existing  = db.query(IndicatorSnapshot).filter_by(
                country_iso2=iso2, indicator_code=code, snapshot_date=snap_date
            ).first()
            if existing:
                existing.value       = row["value"]
                existing.is_forecast = row.get("is_forecast", False)
            else:
                db.add(IndicatorSnapshot(
                    country_iso2=iso2,
                    indicator_code=code,
                    snapshot_date=snap_date,
                    value=row["value"],
                    source=source,
                    is_forecast=row.get("is_forecast", False),
                ))
    db.commit()


def _get_latest_indicators(db, iso2: str) -> dict:
    """Get the most recent value per indicator for a country."""
    from app.models.models import IndicatorSnapshot
    from sqlalchemy import func

    rows = (
        db.query(
            IndicatorSnapshot.indicator_code,
            IndicatorSnapshot.value,
        )
        .filter(
            IndicatorSnapshot.country_iso2 == iso2,
            IndicatorSnapshot.value != None,
        )
        .order_by(IndicatorSnapshot.indicator_code, IndicatorSnapshot.snapshot_date.desc())
        .all()
    )
    seen = {}
    for code, value in rows:
        if code not in seen:
            seen[code] = value
    return seen


def _get_prior_indicators(db, iso2: str, years_back: int = 1) -> dict:
    """Get indicator values N years before the latest."""
    from app.models.models import IndicatorSnapshot

    target_year = datetime.utcnow().year - years_back
    rows = (
        db.query(IndicatorSnapshot.indicator_code, IndicatorSnapshot.value)
        .filter(
            IndicatorSnapshot.country_iso2 == iso2,
            IndicatorSnapshot.snapshot_date == datetime(target_year, 1, 1),
        )
        .all()
    )
    return {code: value for code, value in rows if value is not None}
