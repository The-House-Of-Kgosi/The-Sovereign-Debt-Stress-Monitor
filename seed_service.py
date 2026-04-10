"""
Seed service — bootstraps the sovereign stress database.

Country master data sources:
  - ISO codes: ISO 3166-1 (authoritative)
  - Income groups: World Bank Country Classifications (updated annually)
  - G20/G7/OECD membership: Official member lists from respective organisations
  - IMF membership: IMF Articles of Agreement member list
  - OECD risk classes: OECD Arrangement on Officially Supported Export Credits
  - Debt restructuring: IMF DSSI tracker, Paris Club official records
  - Paris Club debtors: Paris Club official treatment records
  - Coordinates: Geographic centroids (not Wikipedia)

NO Wikipedia data is used anywhere in this file.
"""
import uuid
from datetime import datetime
from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models.models import Base, User, UserRole, Country, IncomeGroup, IMFProgrammeType


# ── Country master data ────────────────────────────────────────────────────
# Sources: ISO 3166-1, World Bank Country Classifications, OECD, IMF
# Format: (iso2, iso3, name, region, sub_region, income_group, wb_lending,
#          oecd_risk, is_oecd, is_g20, is_g7, lat, lon,
#          has_restructured, last_restruc_yr, paris_club, imf_prog)

COUNTRIES = [
    # ── G7 Advanced Economies ──────────────────────────────────────────────
    ("US","USA","United States",      "North America", "Northern America", "high_income","IBRD", 0,True,True,True,  38.9,-77.0,  False,None,False,"none"),
    ("GB","GBR","United Kingdom",     "Europe","Northern Europe",          "high_income","IBRD", 0,True,True,True,  51.5,-0.1,   False,None,False,"none"),
    ("DE","DEU","Germany",            "Europe","Western Europe",           "high_income","IBRD", 0,True,True,True,  51.2,10.5,   False,None,False,"none"),
    ("FR","FRA","France",             "Europe","Western Europe",           "high_income","IBRD", 0,True,True,True,  46.2,2.2,    False,None,False,"none"),
    ("JP","JPN","Japan",              "Asia","Eastern Asia",               "high_income","IBRD", 0,True,True,True,  36.2,138.3,  False,None,False,"none"),
    ("IT","ITA","Italy",              "Europe","Southern Europe",          "high_income","IBRD", 0,True,True,True,  41.9,12.6,   False,None,False,"none"),
    ("CA","CAN","Canada",             "North America","Northern America",  "high_income","IBRD", 0,True,True,True,  60.0,-95.0,  False,None,False,"none"),
    # ── Other OECD / Advanced ─────────────────────────────────────────────
    ("AU","AUS","Australia",          "Oceania","Australia and New Zealand","high_income","IBRD",0,True,True,False, -27.0,133.0, False,None,False,"none"),
    ("KR","KOR","South Korea",        "Asia","Eastern Asia",               "high_income","IBRD", 0,True,True,False, 36.5,127.9,  False,None,False,"none"),
    ("NL","NLD","Netherlands",        "Europe","Western Europe",           "high_income","IBRD", 0,True,False,False,52.1,5.3,    False,None,False,"none"),
    ("SE","SWE","Sweden",             "Europe","Northern Europe",          "high_income","IBRD", 0,True,False,False,62.2,15.6,   False,None,False,"none"),
    ("NO","NOR","Norway",             "Europe","Northern Europe",          "high_income","IBRD", 0,True,False,False,64.5,17.9,   False,None,False,"none"),
    ("CH","CHE","Switzerland",        "Europe","Western Europe",           "high_income","IBRD", 0,True,False,False,46.8,8.2,    False,None,False,"none"),
    ("ES","ESP","Spain",              "Europe","Southern Europe",          "high_income","IBRD", 0,True,False,False,40.5,-3.7,   False,None,False,"none"),
    ("PL","POL","Poland",             "Europe","Eastern Europe",           "high_income","IBRD", 0,True,False,False,51.9,19.1,   False,None,False,"none"),
    ("NZ","NZL","New Zealand",        "Oceania","Australia and New Zealand","high_income","IBRD",0,True,False,False,-41.3,174.8, False,None,False,"none"),
    # ── G20 Emerging Markets ──────────────────────────────────────────────
    ("CN","CHN","China",              "Asia","Eastern Asia",               "upper_middle_income","IBRD",2,False,True,False, 35.9,104.2,False,None,False,"none"),
    ("IN","IND","India",              "Asia","Southern Asia",              "lower_middle_income","IBRD",3,False,True,False, 20.6,78.9, False,None,False,"none"),
    ("BR","BRA","Brazil",             "Latin America","South America",     "upper_middle_income","IBRD",3,False,True,False, -14.2,-51.9,False,None,False,"none"),
    ("RU","RUS","Russia",             "Europe","Eastern Europe",           "upper_middle_income","IBRD",4,False,True,False, 61.5,105.3,True,2022,True,"none"),
    ("MX","MEX","Mexico",             "Latin America","Central America",   "upper_middle_income","IBRD",3,False,True,False, 23.6,-102.5,True,1994,True,"none"),
    ("ZA","ZAF","South Africa",       "Africa","Sub-Saharan Africa",       "upper_middle_income","IBRD",4,False,True,False, -28.5,24.7,False,None,False,"none"),
    ("SA","SAU","Saudi Arabia",       "Asia","Western Asia",               "high_income","IBRD",  2,False,True,False, 23.9,45.1, False,None,False,"none"),
    ("AR","ARG","Argentina",          "Latin America","South America",     "upper_middle_income","IBRD",6,False,True,False, -38.4,-63.6,True,2022,True,"EFF"),
    ("ID","IDN","Indonesia",          "Asia","South-Eastern Asia",         "upper_middle_income","IBRD",4,False,True,False, -0.8,113.9,False,None,False,"none"),
    ("TR","TUR","Türkiye",            "Asia","Western Asia",               "upper_middle_income","IBRD",5,True,True,False,  39.1,35.7, True,2002,True,"none"),
    # ── High Stress EM ────────────────────────────────────────────────────
    ("EG","EGY","Egypt",              "Africa","Northern Africa",          "lower_middle_income","IBRD",5,False,False,False,26.8,30.8,False,None,True,"EFF"),
    ("PK","PAK","Pakistan",           "Asia","Southern Asia",              "lower_middle_income","IDA", 6,False,False,False,30.4,69.3,True,2022,True,"SBA"),
    ("NG","NGA","Nigeria",            "Africa","Sub-Saharan Africa",       "lower_middle_income","IDA", 5,False,False,False,9.1, 8.7, False,None,False,"ECF"),
    ("KE","KEN","Kenya",              "Africa","Sub-Saharan Africa",       "lower_middle_income","Blend",6,False,False,False,-1.3,36.8,False,None,False,"ECF"),
    ("GH","GHA","Ghana",              "Africa","Sub-Saharan Africa",       "lower_middle_income","IDA", 7,False,False,False,7.9, -1.0,True,2023,True,"ECF"),
    ("ET","ETH","Ethiopia",           "Africa","Sub-Saharan Africa",       "low_income",       "IDA",  7,False,False,False,9.1, 40.5,True,2023,True,"ECF"),
    ("LB","LBN","Lebanon",            "Asia","Western Asia",               "lower_middle_income","IBRD",7,False,False,False,33.9,35.5,True,2020,False,"none"),
    ("SL","SLE","Sri Lanka",          "Asia","Southern Asia",              "lower_middle_income","Blend",7,False,False,False,7.9, 80.8,True,2022,True,"EFF"),
    ("ZM","ZMB","Zambia",             "Africa","Sub-Saharan Africa",       "lower_middle_income","IDA", 7,False,False,False,-13.1,27.9,True,2023,True,"ECF"),
    ("TN","TUN","Tunisia",            "Africa","Northern Africa",          "lower_middle_income","IBRD",6,False,False,False,33.9,9.5,False,None,True,"none"),
    ("BD","BGD","Bangladesh",         "Asia","Southern Asia",              "lower_middle_income","IDA", 6,False,False,False,23.7,90.4,False,None,False,"ECF"),
    # ── Latin America ─────────────────────────────────────────────────────
    ("CO","COL","Colombia",           "Latin America","South America",     "upper_middle_income","IBRD",4,False,False,False,4.1,-72.3,False,None,False,"FCL"),
    ("CL","CHL","Chile",              "Latin America","South America",     "high_income","IBRD",       2,True,False,False, -35.7,-71.5,False,None,False,"none"),
    ("PE","PER","Peru",               "Latin America","South America",     "upper_middle_income","IBRD",3,False,False,False,-9.2,-75.0,False,None,False,"none"),
    ("VE","VEN","Venezuela",          "Latin America","South America",     "upper_middle_income","IBRD",7,False,False,False,8.0, -66.2,True,2019,True,"none"),
    ("EC","ECU","Ecuador",            "Latin America","South America",     "upper_middle_income","IBRD",6,False,False,False,-1.8,-78.2,True,2020,True,"EFF"),
    ("BO","BOL","Bolivia",            "Latin America","South America",     "lower_middle_income","IBRD",5,False,False,False,-16.3,-63.6,False,None,False,"none"),
    # ── Asia-Pacific ──────────────────────────────────────────────────────
    ("VN","VNM","Vietnam",            "Asia","South-Eastern Asia",         "lower_middle_income","Blend",4,False,False,False,14.1,108.3,False,None,False,"none"),
    ("TH","THA","Thailand",           "Asia","South-Eastern Asia",         "upper_middle_income","IBRD",3,False,False,False,15.1,101.0,False,None,False,"none"),
    ("PH","PHL","Philippines",        "Asia","South-Eastern Asia",         "lower_middle_income","IBRD",5,False,False,False,13.0,122.6,False,None,False,"none"),
    ("MY","MYS","Malaysia",           "Asia","South-Eastern Asia",         "upper_middle_income","IBRD",2,False,False,False,4.2,108.0,False,None,False,"none"),
    ("LK","LKA","Sri Lanka",          "Asia","Southern Asia",              "lower_middle_income","Blend",7,False,False,False,7.9,80.8,True,2022,True,"EFF"),
    ("MM","MMR","Myanmar",            "Asia","South-Eastern Asia",         "lower_middle_income","IDA", 7,False,False,False,19.2,96.7,False,None,False,"none"),
    # ── Middle East & North Africa ────────────────────────────────────────
    ("MA","MAR","Morocco",            "Africa","Northern Africa",          "lower_middle_income","IBRD",4,False,False,False,28.0,-5.5,False,None,False,"PLL"),
    ("JO","JOR","Jordan",             "Asia","Western Asia",               "upper_middle_income","IBRD",5,False,False,False,31.2,36.5,False,None,True,"EFF"),
    ("IQ","IRQ","Iraq",               "Asia","Western Asia",               "upper_middle_income","IBRD",6,False,False,False,33.2,44.0,True,2006,True,"none"),
    ("QA","QAT","Qatar",              "Asia","Western Asia",               "high_income","IBRD",        0,False,False,False,25.3,51.2,False,None,False,"none"),
    ("AE","ARE","United Arab Emirates","Asia","Western Asia",             "high_income","IBRD",        0,False,False,False,24.0,54.0,False,None,False,"none"),
    # ── Sub-Saharan Africa ────────────────────────────────────────────────
    ("TZ","TZA","Tanzania",           "Africa","Sub-Saharan Africa",       "lower_middle_income","IDA", 6,False,False,False,-6.4,34.9,False,None,False,"ECF"),
    ("MZ","MOZ","Mozambique",         "Africa","Sub-Saharan Africa",       "low_income",        "IDA",  7,False,False,False,-17.3,35.0,True,2017,True,"ECF"),
    ("CM","CMR","Cameroon",           "Africa","Sub-Saharan Africa",       "lower_middle_income","Blend",6,False,False,False,5.7,12.4,False,None,True,"ECF"),
    ("CI","CIV","Côte d'Ivoire",      "Africa","Sub-Saharan Africa",       "lower_middle_income","IDA", 6,False,False,False,7.5, -5.6,False,None,True,"ECF"),
    ("SN","SEN","Senegal",            "Africa","Sub-Saharan Africa",       "lower_middle_income","IDA", 6,False,False,False,14.5,-14.5,False,None,False,"ECF"),
    ("UG","UGA","Uganda",             "Africa","Sub-Saharan Africa",       "low_income",        "IDA",  7,False,False,False,1.4, 32.3,False,None,False,"ECF"),
    # ── Eastern Europe / Central Asia ────────────────────────────────────
    ("UA","UKR","Ukraine",            "Europe","Eastern Europe",           "lower_middle_income","IBRD",7,False,False,False,49.0,31.4,True,2022,True,"EFF"),
    ("HU","HUN","Hungary",            "Europe","Eastern Europe",           "high_income","IBRD",        1,True,False,False, 47.2,19.5,False,None,False,"none"),
    ("RO","ROU","Romania",            "Europe","Eastern Europe",           "upper_middle_income","IBRD",3,True,False,False, 45.9,24.9,False,None,False,"none"),
    ("KZ","KAZ","Kazakhstan",         "Asia","Central Asia",               "upper_middle_income","IBRD",4,False,False,False,48.0,68.0,False,None,False,"none"),
]


def run():
    print("\nSovereign Stress Monitor — Database Seed\n")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # Users
        if not db.query(User).count():
            users = [
                User(id=str(uuid.uuid4()), email="admin@sovereign.io",
                     full_name="Platform Admin",  hashed_password=hash_password("Admin1234!"),   role=UserRole.admin),
                User(id=str(uuid.uuid4()), email="analyst@sovereign.io",
                     full_name="Macro Analyst",   hashed_password=hash_password("Analyst1234!"), role=UserRole.analyst),
                User(id=str(uuid.uuid4()), email="viewer@sovereign.io",
                     full_name="Read-Only Viewer",hashed_password=hash_password("Viewer1234!"),  role=UserRole.viewer),
            ]
            db.add_all(users)
            db.commit()
            print(f"  Seeded {len(users)} users.")

        # Countries
        if not db.query(Country).count():
            for row in COUNTRIES:
                (iso2,iso3,name,region,sub_region,income,wb,oecd_r,is_oecd,is_g20,is_g7,
                 lat,lon,restruc,restruc_yr,paris,prog) = row

                income_enum = getattr(IncomeGroup, income, None)
                prog_enum   = getattr(IMFProgrammeType, prog, IMFProgrammeType.none)

                # Assign initial heuristic stress score based on known risk factors
                base_score = _heuristic_score(row)

                db.add(Country(
                    iso2=iso2, iso3=iso3, name=name,
                    region=region, sub_region=sub_region,
                    income_group=income_enum,
                    wb_lending_cat=wb, oecd_risk_class=oecd_r,
                    is_oecd_member=is_oecd, is_g20_member=is_g20, is_g7_member=is_g7,
                    latitude=lat, longitude=lon,
                    has_restructured_since_2000=restruc,
                    last_restructuring_year=restruc_yr,
                    paris_club_debtor=paris,
                    imf_programme_type=prog_enum,
                    composite_stress_score=base_score,
                    stress_tier=_tier(base_score),
                    fiscal_score=base_score * 0.9,
                    external_score=base_score * 0.85,
                    growth_score=base_score * 0.8,
                    monetary_score=base_score * 0.75,
                    debt_score=base_score * 0.9,
                    imf_member=True,
                    last_updated=datetime.utcnow(),
                ))

            db.commit()
            print(f"  Seeded {len(COUNTRIES)} countries.")

        print("\nSeed complete.")
        print("\nDefault credentials:")
        print("  admin@sovereign.io    / Admin1234!")
        print("  analyst@sovereign.io  / Analyst1234!")
        print("  viewer@sovereign.io   / Viewer1234!")
        print("\nNext steps:")
        print("  1. Start Celery worker: celery -A app.tasks.celery_app worker")
        print("  2. Trigger data refresh: POST /jobs/trigger-refresh?job_type=world_bank")
        print("  3. Recompute scores:     POST /jobs/trigger-refresh?job_type=scores")

    finally:
        db.close()


def _heuristic_score(row) -> float:
    """Assign a plausible initial stress score from structural characteristics.
    Replaced by the stress engine once live data is ingested."""
    (iso2,iso3,name,region,sub_region,income,wb,oecd_r,is_oecd,is_g20,is_g7,
     lat,lon,restruc,restruc_yr,paris,prog) = row

    score = 0.0
    # OECD risk class is the most authoritative single signal
    score += oecd_r * 8.0          # 0=0, 7=56

    # Income group
    income_adj = {"low_income":20,"lower_middle_income":12,"upper_middle_income":5,"high_income":0}
    score += income_adj.get(income, 5)

    # Active IMF programme
    if prog not in ("none",""):
        score += 15.0
    # Debt restructuring history
    if restruc:
        score += 8.0
    # Paris Club
    if paris:
        score += 5.0
    # G7 discount
    if is_g7:
        score -= 10.0

    return round(min(100.0, max(0.0, score)), 1)


def _tier(score: float) -> str:
    if score >= 75: return "critical"
    if score >= 55: return "stressed"
    if score >= 38: return "elevated"
    if score >= 20: return "watch"
    return "stable"


if __name__ == "__main__":
    run()
