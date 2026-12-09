"""Land NZTA source systems and build the seven data products in a catalog.

Uses the Shared Endpoint warehouse on the nzta-governance profile. Safe to re-run.
Schemas match the ODCS servers (product module names), not the original dp_* layout.

  python setup/nzta/land_data.py --catalog __DATA_CATALOG_DEV__ --profile __DATABRICKS_PROFILE__
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_SQL = ROOT / "setup" / "nzta" / "sources.sql"
WH_DEFAULT = "__WAREHOUSE_ID__"

SCHEMAS = [
    ("dp_sources", "Landed source-system extracts used to build NZTA Data Products (synthetic)"),
    ("vehicle", "Vehicles domain: Foundational Data Product"),
    ("citizen", "Licensing domain: Foundational Data Product"),
    ("asset", "Network assets: Foundational Data Product"),
    ("road_safety_performance", "Safety domain: Integrated Data Product"),
    ("network_planning", "Planning domain: Integrated Data Product"),
    ("asset_maintenance", "Network assets: End User Data Product"),
    ("daily_network_ops", "Operations domain: End User Data Product"),
]

# Product build SQL: same logic as nzta-dataproducts/setup/sql/02_products.sql, schema names
# match the governance-as-code contracts (no geometry column: contracts omit it).
PRODUCT_SQL = r"""
CREATE OR REPLACE TABLE {c}.vehicle.fdp_vehicle AS
SELECT concat('VEH-', substr(sha2(v.vin, 256), 1, 12)) AS vehicle_id,
       sha2(v.plate, 256) AS plate_hash, v.vehicle_class, c.class_description, c.class_group,
       v.make, v.model, v.year_of_manufacture, v.fuel_type, v.registration_status, v.region_code,
       v.first_registered_date
FROM {c}.dp_sources.motor_vehicle_register v
JOIN {c}.dp_sources.ref_vehicle_class c ON c.vehicle_class = v.vehicle_class;

CREATE OR REPLACE TABLE {c}.citizen.fdp_citizen AS
SELECT concat('PER-', substr(sha2(d.licence_number, 256), 1, 12)) AS person_id, d.licence_number,
       year(d.date_of_birth) AS birth_year, d.licence_class, d.licence_stage, d.licence_status,
       d.region_code, r.region_name, d.research_consent
FROM {c}.dp_sources.driver_licence_register d
LEFT JOIN {c}.dp_sources.ref_regions r ON r.region_code = d.region_code;

CREATE OR REPLACE TABLE {c}.asset.fdp_asset AS
SELECT a.asset_id, a.asset_type, a.corridor_id, a.road_id, a.rp_km, a.latitude, a.longitude,
       a.condition_score,
       CASE WHEN a.condition_score >= 80 THEN 'Excellent' WHEN a.condition_score >= 60 THEN 'Good'
            WHEN a.condition_score >= 40 THEN 'Fair' ELSE 'Poor' END AS condition_band,
       a.install_year, a.last_inspected_date, a.region_code
FROM {c}.dp_sources.asset_management_system a;

CREATE OR REPLACE TABLE {c}.road_safety_performance.idp_road_safety_performance AS
WITH crash AS (
  SELECT c.*, v.class_group, p.birth_year
  FROM {c}.dp_sources.crash_analysis_system c
  LEFT JOIN {c}.vehicle.fdp_vehicle v ON v.plate_hash = sha2(c.vehicle_plate, 256)
  LEFT JOIN {c}.citizen.fdp_citizen p ON p.licence_number = c.driver_licence_number
), monthly AS (
  SELECT corridor_id, CAST(date_trunc('MONTH', crash_date) AS DATE) AS period_month,
         count(*) AS crash_count,
         sum(CASE WHEN crash_severity <> 'Non-injury' THEN 1 ELSE 0 END) AS injury_crash_count,
         sum(deaths + serious_injuries) AS dsi_count, sum(deaths) AS fatalities,
         sum(CASE WHEN class_group = 'Heavy' THEN 1 ELSE 0 END) AS heavy_vehicle_crashes,
         sum(CASE WHEN year(crash_date) - birth_year < 25 THEN 1 ELSE 0 END) AS young_driver_crashes
  FROM crash GROUP BY 1, 2
), vkt AS (
  SELECT t.corridor_id, t.count_month, t.aadt * r.length_km * day(last_day(t.count_month)) AS vkt
  FROM {c}.dp_sources.traffic_counts t JOIN {c}.dp_sources.ref_corridors r USING (corridor_id)
), cond AS (
  SELECT corridor_id, avg(condition_score) AS avg_asset_condition FROM {c}.asset.fdp_asset GROUP BY 1
)
SELECT m.corridor_id, r.corridor_name, r.road_id, r.region_code, m.period_month,
       m.crash_count, m.injury_crash_count, m.dsi_count, m.fatalities, m.heavy_vehicle_crashes,
       m.young_driver_crashes,
       CAST(round(v.vkt / 1e8, 5) AS DOUBLE) AS vkt_100m,
       CAST(round(m.injury_crash_count / (v.vkt / 1e8), 2) AS DOUBLE) AS crash_rate_per_100m_vkt,
       CAST(round(m.dsi_count / (v.vkt / 1e8), 2) AS DOUBLE) AS dsi_rate_per_100m_vkt,
       CASE WHEN m.dsi_count / (v.vkt / 1e8) >= 40 THEN 'High'
            WHEN m.dsi_count / (v.vkt / 1e8) >= 20 THEN 'Medium-high'
            WHEN m.dsi_count / (v.vkt / 1e8) >= 10 THEN 'Medium'
            WHEN m.dsi_count / (v.vkt / 1e8) >= 4 THEN 'Low-medium' ELSE 'Low' END AS risk_band,
       CAST(round(c.avg_asset_condition, 1) AS DOUBLE) AS avg_asset_condition
FROM monthly m
JOIN {c}.dp_sources.ref_corridors r ON r.corridor_id = m.corridor_id
JOIN vkt v ON v.corridor_id = m.corridor_id AND v.count_month = m.period_month
LEFT JOIN cond c ON c.corridor_id = m.corridor_id;

CREATE OR REPLACE TABLE {c}.network_planning.idp_network_planning AS
WITH traffic AS (
  SELECT corridor_id, CAST(avg(aadt) AS INT) AS aadt,
         CAST(round(avg(heavy_vehicle_pct), 1) AS DOUBLE) AS heavy_vehicle_pct
  FROM {c}.dp_sources.traffic_counts WHERE count_month >= DATE'2025-11-01' GROUP BY 1
), assets AS (
  SELECT corridor_id, CAST(round(avg(condition_score), 1) AS DOUBLE) AS avg_condition,
         sum(CASE WHEN condition_band = 'Poor' THEN 1 ELSE 0 END) AS poor_condition_assets
  FROM {c}.asset.fdp_asset GROUP BY 1
), invest AS (
  SELECT corridor_id, sum(planned_spend_nzd) AS planned_spend, max(corridor_manager_name) AS corridor_manager_name
  FROM {c}.dp_sources.investment_programme GROUP BY 1
)
SELECT r.corridor_id, r.corridor_name, r.road_id, r.region_code, CAST(r.length_km AS DECIMAL(4,1)) AS length_km,
       t.aadt, t.heavy_vehicle_pct, a.avg_condition, a.poor_condition_assets,
       CAST(coalesce(i.planned_spend, 0) AS DECIMAL(16, 2)) AS planned_spend,
       i.corridor_manager_name AS submitter_name,
       lower(concat(replace(i.corridor_manager_name, ' ', '.'), '@nzta.govt.nz')) AS contact_email
FROM {c}.dp_sources.ref_corridors r
LEFT JOIN traffic t USING (corridor_id)
LEFT JOIN assets a USING (corridor_id)
LEFT JOIN invest i USING (corridor_id);

CREATE OR REPLACE TABLE {c}.asset_maintenance.eup_asset_maintenance AS
WITH wo AS (
  SELECT w.*, a.region_code, a.corridor_id, a.asset_type
  FROM {c}.dp_sources.maintenance_work_orders w
  JOIN {c}.asset.fdp_asset a USING (asset_id)
)
SELECT r.region_name AS region, wo.contractor,
       count_if(status IN ('Open', 'Overdue')) AS backlog_items,
       count_if(status = 'Overdue') AS overdue_items,
       count_if(status = 'Closed' AND raised_date >= DATE'2026-07-01') AS completed_ytd,
       CAST(sum(CASE WHEN raised_date >= DATE'2026-07-01' THEN cost_nzd ELSE 0 END) AS DECIMAL(16, 2)) AS spend_ytd,
       CAST(round(avg(CASE WHEN status = 'Closed' THEN days_open END), 1) AS DOUBLE) AS avg_days_to_close,
       CAST(round(avg(np.avg_condition), 1) AS DOUBLE) AS avg_corridor_condition
FROM wo
JOIN {c}.dp_sources.ref_regions r ON r.region_code = wo.region_code
LEFT JOIN {c}.network_planning.idp_network_planning np ON np.corridor_id = wo.corridor_id
GROUP BY 1, 2;

CREATE OR REPLACE TABLE {c}.daily_network_ops.eup_daily_network_ops AS
WITH risk AS (
  SELECT corridor_id, max_by(risk_band, period_month) AS corridor_risk_band
  FROM {c}.road_safety_performance.idp_road_safety_performance GROUP BY 1
)
SELECT e.event_id, e.event_type, e.corridor_id, r.corridor_name, r.road_id, r.region_code, e.started_at,
       timestampadd(MINUTE, e.duration_min, e.started_at) AS cleared_at,
       CASE WHEN timestampadd(MINUTE, e.duration_min, e.started_at) > TIMESTAMP'2026-11-12 02:00:00'
            THEN 'Active' ELSE 'Cleared' END AS event_status,
       e.lanes_affected, CAST(e.travel_time_delta_min AS DOUBLE) AS travel_time_delta_min, k.corridor_risk_band
FROM {c}.dp_sources.live_network_events e
JOIN {c}.dp_sources.ref_corridors r USING (corridor_id)
LEFT JOIN risk k USING (corridor_id);
"""


def run_sql(statement: str, warehouse: str, profile: str) -> None:
    body = json.dumps({
        "warehouse_id": warehouse, "statement": statement, "wait_timeout": "50s",
        "format": "JSON_ARRAY", "disposition": "INLINE",
    })
    for attempt in range(8):
        r = subprocess.run(
            ["databricks", "api", "post", "/api/2.0/sql/statements", "--profile", profile, "--json", body],
            capture_output=True, text=True)
        d = json.loads(r.stdout or "{}")
        state = (d.get("status") or {}).get("state")
        if state == "SUCCEEDED":
            return
        if state in ("PENDING", "RUNNING") or "WAREHOUSE" in str(d):
            time.sleep(5 + attempt * 2)
            continue
        err = (d.get("status") or {}).get("error") or d or r.stderr
        raise RuntimeError(f"SQL failed: {err}\n---\n{statement[:200]}")


def statements(sql: str) -> list[str]:
    body = "\n".join(l for l in sql.splitlines() if not l.lstrip().startswith("--"))
    return [s.strip() for s in re.split(r";\s*\n", body) if s.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", default="__DATA_CATALOG_DEV__")
    ap.add_argument("--profile", default="__DATABRICKS_PROFILE__")
    ap.add_argument("--warehouse", default=WH_DEFAULT)
    a = ap.parse_args()
    c = a.catalog

    print("== schemas")
    for name, comment in SCHEMAS:
        run_sql(f"CREATE SCHEMA IF NOT EXISTS {c}.{name} COMMENT '{comment}'", a.warehouse, a.profile)
        print(f"  {c}.{name}")

    print("== sources")
    raw = SRC_SQL.read_text().replace("${catalog}", c)
    # Keep only dp_sources schema + tables from the source file.
    for stmt in statements(raw):
        head = stmt.splitlines()[0].upper()
        if head.startswith("CREATE SCHEMA") and ".DP_SOURCES" not in head:
            continue
        print(f"  {stmt.splitlines()[0][:90]}")
        run_sql(stmt, a.warehouse, a.profile)

    print("== products")
    for stmt in statements(PRODUCT_SQL.format(c=c)):
        print(f"  {stmt.splitlines()[0][:90]}")
        run_sql(stmt, a.warehouse, a.profile)

    print("== counts")
    q = f"""SELECT 'vehicle' t, count(*) n FROM {c}.vehicle.fdp_vehicle
            UNION ALL SELECT 'citizen', count(*) FROM {c}.citizen.fdp_citizen
            UNION ALL SELECT 'asset', count(*) FROM {c}.asset.fdp_asset
            UNION ALL SELECT 'safety', count(*) FROM {c}.road_safety_performance.idp_road_safety_performance
            UNION ALL SELECT 'planning', count(*) FROM {c}.network_planning.idp_network_planning
            UNION ALL SELECT 'maintenance', count(*) FROM {c}.asset_maintenance.eup_asset_maintenance
            UNION ALL SELECT 'ops', count(*) FROM {c}.daily_network_ops.eup_daily_network_ops"""
    body = json.dumps({"warehouse_id": a.warehouse, "statement": q, "wait_timeout": "50s",
                       "format": "JSON_ARRAY", "disposition": "INLINE"})
    r = subprocess.run(["databricks", "api", "post", "/api/2.0/sql/statements", "--profile", a.profile, "--json", body],
                       capture_output=True, text=True)
    d = json.loads(r.stdout)
    for row in d.get("result", {}).get("data_array", []):
        print(f"  {row[0]}: {row[1]}")


if __name__ == "__main__":
    main()
