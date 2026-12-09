"""Generate the NZTA data products on the governance-as-code scaffold.

Writes, from the definitions below:
  data-contracts/domains/domains.yaml
  data-contracts/contracts/<domain>/<contract>.odcs.yaml and .access.yaml
  data-contracts/products/<domain>/<product>.odps.yaml
  dp-<product>/  (the Lakeflow bundle, rendered from dpi's product template, then given the
                  product's real pipeline code)

Each domain has its own Unity Catalog catalogs (<catalog>_dev and <catalog>_prod, see DOMAIN_CATALOG).
Products read upstream products and landed sources by full name across those catalogs.

Re-run after changing a definition:
  python scripts/nzta/build_products.py --host adb-xxx.azuredatabricks.net --ado-project __ADO_PROJECT__
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dp-integration" / "src"))
from dp_integration.new_product import NewProduct  # noqa: E402

PUBLISHER_GROUP = "dp-publishers"

# The proposed NZTA taxonomy. Every business domain sits under the core root domain.
CORE = ("core", "NZ Transport Agency Waka Kotahi enterprise data. The root of the domain hierarchy; each business domain sits under it.")
DOMAINS = {
    "cas": ("Crash Analysis (CAS)", "Crash outcomes and road safety risk on the state highway network (Crash Analysis System)."),
    "cvsp": ("Compliance, Vehicle and Standards (CVSP)", "Registered vehicles, driver licensing and vehicle standards (Motor Vehicle Register, Driver Licence Register)."),
    "onf": ("One Network Framework (ONF)", "State highway network: assets, their condition, maintenance and live network events."),
    "common": ("Common", "Shared reference data: geography, road-controlling authorities, dates and organisation."),
    "aam": ("Analytics and Advanced Modelling (AAM)", "Corridor planning and investment models built on the network data."),
}

# Unity Catalog catalog that holds each domain's objects. Each has a _dev and a _prod catalog.
DOMAIN_CATALOG = {"cas": "transport", "cvsp": "regulatory", "onf": "transport", "common": "common", "aam": "analytics"}
# Bundle variable (per catalog) for reading a catalog other than the product's own.
CATALOG_VAR = {"regulatory": "reg", "transport": "tr", "analytics": "an", "common": "common"}
# Which catalog holds each landed source table (setup/nzta/land_domains.py).
SOURCE_CATALOG = {
    "ref_regions": "transport", "ref_corridors": "transport", "ref_vehicle_class": "regulatory",
    "motor_vehicle_register": "regulatory", "driver_licence_register": "regulatory",
    "asset_management_system": "transport", "traffic_counts": "transport", "crash_analysis_system": "transport",
    "investment_programme": "transport", "maintenance_work_orders": "transport", "live_network_events": "transport",
}

# column: (name, logicalType, physicalType, description, extra)
STR, INT, BIG, DBL, DATE, TS, BOOL = "STRING", "INT", "BIGINT", "DOUBLE", "DATE", "TIMESTAMP", "BOOLEAN"
LOGICAL = {STR: "string", INT: "integer", BIG: "integer", DBL: "number", DATE: "date", TS: "timestamp",
           BOOL: "boolean"}


def col(name, ptype, desc, **extra):
    return {"name": name, "ptype": ptype, "desc": desc, **extra}


def nonnull(severity="error", dimension="completeness"):
    return {"type": "library", "metric": "nullValues", "mustBe": 0, "dimension": dimension, "severity": severity}


def valid(values, severity="warning"):
    return {"type": "library", "metric": "invalidValues", "arguments": {"validValues": values}, "mustBe": 0,
            "dimension": "conformity", "severity": severity}


def table_rule(name, desc, bad_where, expectation, dimension="accuracy"):
    return {"type": "sql", "name": name, "description": desc,
            "query": f"SELECT count(*) FROM ${{object}} WHERE {bad_where}", "mustBe": 0,
            "dimension": dimension, "severity": "warning",
            "customProperties": [{"property": "expectation", "value": expectation}]}


PRODUCTS = [
    dict(
        product="vehicle", domain="cvsp", dataset="fdp_vehicle", status="active", certification="Gold",
        layer="Foundational", sensitivity="internal", pii=False, freshness=24,
        name="Vehicle", business="Registered vehicle",
        purpose="One row per vehicle on the Motor Vehicle Register, with its class, make, model and registration status.",
        usage="Join to Road Safety Performance on plate_hash. The plate itself is never exposed.",
        limitations="Synthetic demo data shaped like the Motor Vehicle Register.",
        owner="vehicles.owner@nzta.govt.nz", steward="vehicles.steward@nzta.govt.nz",
        columns=[
            col("vehicle_id", STR, "Surrogate key for a registered vehicle, stable across re-registration", pk=True),
            col("plate_hash", STR, "SHA-256 hash of the registration plate. Join key to CAS without exposing plates",
                required=True),
            col("vehicle_class", STR, "NZTA vehicle class code (MA, MB, NC and so on)", required=True),
            col("class_description", STR, "Description of the NZTA vehicle class"),
            col("class_group", STR, "Light, Heavy, Motorcycle or Trailer grouping of the vehicle class",
                quality=[valid(["Light", "Heavy", "Motorcycle", "Trailer"])]),
            col("make", STR, "Standardised manufacturer name"),
            col("model", STR, "Standardised model name"),
            col("year_of_manufacture", INT, "Year the vehicle was manufactured"),
            col("fuel_type", STR, "Primary fuel or energy source"),
            col("registration_status", STR, "Current registration status: Licensed, Unlicensed or Cancelled",
                required=True, quality=[valid(["Licensed", "Unlicensed", "Cancelled"])]),
            col("region_code", STR, "NZTA region code of the registered address"),
            col("first_registered_date", DATE, "Date the vehicle was first registered in New Zealand"),
        ],
        table_quality=[table_rule("manufacture_year_plausible", "Vehicles are built between 1900 and next year.",
                                  "year_of_manufacture < 1900 OR year_of_manufacture > year(current_date()) + 1",
                                  "year_of_manufacture BETWEEN 1900 AND year(current_date()) + 1")],
        sql="""
        SELECT concat('VEH-', substr(sha2(v.vin, 256), 1, 12)) AS vehicle_id,
               sha2(v.plate, 256) AS plate_hash, v.vehicle_class, c.class_description, c.class_group,
               v.make, v.model, v.year_of_manufacture, v.fuel_type, v.registration_status, v.region_code,
               v.first_registered_date
        FROM {src}.motor_vehicle_register v
        JOIN {src}.ref_vehicle_class c ON c.vehicle_class = v.vehicle_class""",
    ),
    dict(
        product="citizen", domain="cvsp", dataset="fdp_citizen", status="under_review",
        layer="Foundational", sensitivity="restricted", pii=True, freshness=24,
        name="Citizen", business="Licence holder",
        purpose="One row per driver licence holder, with licence class, stage and status, for licensing and safety analysis.",
        usage="Restricted: licensing stewards only until the Privacy Impact Assessment is signed off.",
        limitations="Synthetic demo data shaped like the Driver Licence Register. Year of birth only, never full date.",
        owner="licensing.owner@nzta.govt.nz", steward="licensing.steward@nzta.govt.nz",
        columns=[
            col("person_id", STR, "Surrogate key for a licence holder", pk=True),
            col("licence_number", STR, "Driver licence number. Masked for roles without clearance", required=True),
            col("birth_year", INT, "Year of birth of the licence holder"),
            col("licence_class", STR, "Licence class (1 to 6)"),
            col("licence_stage", STR, "Graduated licence stage: Learner, Restricted or Full",
                quality=[valid(["Learner", "Restricted", "Full"])]),
            col("licence_status", STR, "Current licence status", required=True),
            col("region_code", STR, "NZTA region code of the residential address"),
            col("region_name", STR, "Region name"),
            col("research_consent", BOOL, "True where the holder consented to use of their data for research"),
        ],
        sql="""
        SELECT concat('PER-', substr(sha2(d.licence_number, 256), 1, 12)) AS person_id, d.licence_number,
               year(d.date_of_birth) AS birth_year, d.licence_class, d.licence_stage, d.licence_status,
               d.region_code, r.region_name, d.research_consent
        FROM {src}.driver_licence_register d
        LEFT JOIN {src}.ref_regions r ON r.region_code = d.region_code""",
    ),
    dict(
        product="asset", domain="onf", dataset="fdp_asset", status="active", certification="Silver",
        layer="Foundational", sensitivity="internal", pii=False, freshness=168,
        name="Asset", business="Network asset",
        purpose="One row per state highway asset (pavement, bridge, culvert, wall, barrier, sign) with its latest condition.",
        usage="Join to maintenance work orders on asset_id, or aggregate by corridor_id.",
        limitations="Synthetic demo data shaped like RAMM. Point locations only, in WGS84.",
        owner="network.owner@nzta.govt.nz", steward="network.steward@nzta.govt.nz",
        columns=[
            col("asset_id", STR, "Asset identifier from the asset management system", pk=True),
            col("asset_type", STR, "Pavement, bridge, culvert, retaining wall, safety barrier or signage",
                quality=[nonnull()]),
            col("corridor_id", STR, "State highway corridor identifier, aligned to the NZTA corridor reference list",
                required=True),
            col("road_id", STR, "State highway reference, for example SH1"),
            col("rp_km", DBL, "Route position in kilometres along the corridor"),
            col("latitude", DBL, "Latitude in WGS84"),
            col("longitude", DBL, "Longitude in WGS84"),
            col("condition_score", DBL, "Latest condition rating from 0 (failed) to 100 (as new)", required=True),
            col("condition_band", STR, "Condition band derived from condition_score",
                quality=[valid(["Excellent", "Good", "Fair", "Poor"])]),
            col("install_year", INT, "Year the asset was installed or constructed"),
            col("last_inspected_date", DATE, "Date of the latest condition inspection"),
            col("region_code", STR, "NZTA region code"),
        ],
        table_quality=[table_rule("condition_in_range", "Condition scores are between 0 and 100.",
                                  "condition_score < 0 OR condition_score > 100",
                                  "condition_score BETWEEN 0 AND 100")],
        sql="""
        SELECT a.asset_id, a.asset_type, a.corridor_id, a.road_id, a.rp_km, a.latitude, a.longitude,
               a.condition_score,
               CASE WHEN a.condition_score >= 80 THEN 'Excellent' WHEN a.condition_score >= 60 THEN 'Good'
                    WHEN a.condition_score >= 40 THEN 'Fair' ELSE 'Poor' END AS condition_band,
               a.install_year, a.last_inspected_date, a.region_code
        FROM {src}.asset_management_system a""",
    ),
    dict(
        product="road-safety-performance", domain="cas", dataset="idp_road_safety_performance", status="under_review",
        layer="Integrated", sensitivity="internal", pii=False, freshness=744,
        name="Road Safety Performance", business="Corridor month",
        purpose="Monthly crash outcomes and DSI rates per 100 million VKT for each state highway corridor.",
        usage="Trend dsi_rate_per_100m_vkt by corridor; risk_band follows the NZTA safety risk banding.",
        limitations="Synthetic demo data. VKT is estimated from AADT and corridor length.",
        owner="safety.owner@nzta.govt.nz", steward="safety.steward@nzta.govt.nz",
        upstream=["vehicle", "citizen", "asset"],
        columns=[
            col("corridor_id", STR, "State highway corridor identifier", required=True),
            col("corridor_name", STR, "Corridor name"),
            col("road_id", STR, "State highway reference"),
            col("region_code", STR, "NZTA region code"),
            col("period_month", DATE, "Reporting month (first day of month)", required=True),
            col("crash_count", BIG, "All reported crashes on the corridor in the month"),
            col("injury_crash_count", BIG, "Crashes with at least one injury"),
            col("dsi_count", BIG, "Deaths and serious injuries"),
            col("fatalities", BIG, "Deaths"),
            col("heavy_vehicle_crashes", BIG, "Crashes involving a heavy vehicle (classes NA, NB, NC)"),
            col("young_driver_crashes", BIG, "Crashes where the driver was under 25"),
            col("vkt_100m", DBL, "Vehicle kilometres travelled, in hundreds of millions"),
            col("crash_rate_per_100m_vkt", DBL, "Injury crashes per 100 million vehicle kilometres travelled"),
            col("dsi_rate_per_100m_vkt", DBL, "Deaths and serious injuries per 100 million vehicle kilometres travelled"),
            col("risk_band", STR, "Corridor risk band (Low to High) aligned to the NZTA safety risk banding",
                quality=[valid(["Low", "Low-medium", "Medium", "Medium-high", "High"])]),
            col("avg_asset_condition", DBL, "Average condition score of assets on the corridor"),
        ],
        table_quality=[table_rule("dsi_not_above_crashes", "Fatalities never exceed deaths and serious injuries.",
                                  "fatalities > dsi_count", "fatalities <= dsi_count", "consistency")],
        sql="""
        WITH crash AS (
          SELECT c.*, v.class_group, p.birth_year
          FROM {src}.crash_analysis_system c
          LEFT JOIN {cat}.vehicle.fdp_vehicle v ON v.plate_hash = sha2(c.vehicle_plate, 256)
          LEFT JOIN {cat}.citizen.fdp_citizen p ON p.licence_number = c.driver_licence_number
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
          FROM {src}.traffic_counts t JOIN {src}.ref_corridors r USING (corridor_id)
        ), cond AS (
          SELECT corridor_id, avg(condition_score) AS avg_asset_condition FROM {cat}.asset.fdp_asset GROUP BY 1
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
        JOIN {src}.ref_corridors r ON r.corridor_id = m.corridor_id
        JOIN vkt v ON v.corridor_id = m.corridor_id AND v.count_month = m.period_month
        LEFT JOIN cond c ON c.corridor_id = m.corridor_id""",
    ),
    dict(
        product="network-planning", domain="aam", dataset="idp_network_planning", status="under_review",
        layer="Integrated", sensitivity="confidential", pii=True, freshness=744,
        name="Network Planning", business="Corridor",
        purpose="One row per corridor with demand (AADT), asset condition and planned NLTP spend, for investment planning.",
        usage="In development. contact_email is the corridor manager's work address.",
        limitations="Synthetic demo data. Planned spend is the current NLTP period only.",
        owner="planning.owner@nzta.govt.nz", steward="planning.steward@nzta.govt.nz",
        upstream=["asset"],
        columns=[
            col("corridor_id", STR, "State highway corridor identifier", pk=True),
            col("corridor_name", STR, "Corridor name"),
            col("road_id", STR, "State highway reference"),
            col("region_code", STR, "NZTA region code"),
            col("length_km", "DECIMAL(4,1)", "Corridor length in kilometres", logical="number"),
            col("aadt", INT, "Average annual daily traffic, last 12 months"),
            col("heavy_vehicle_pct", DBL, "Share of heavy vehicles in the traffic count, per cent"),
            col("avg_condition", DBL, "Average condition score of assets on the corridor"),
            col("poor_condition_assets", BIG, "Assets on the corridor in the Poor condition band"),
            col("planned_spend", "DECIMAL(16,2)", "Planned NLTP spend on the corridor, NZD", logical="number"),
            col("submitter_name", STR, "Corridor manager who submitted the plan"),
            col("contact_email", STR, "Corridor manager's work email"),
        ],
        sql="""
        WITH traffic AS (
          SELECT corridor_id, CAST(avg(aadt) AS INT) AS aadt, CAST(round(avg(heavy_vehicle_pct), 1) AS DOUBLE) AS heavy_vehicle_pct
          FROM {src}.traffic_counts WHERE count_month >= DATE'2025-11-01' GROUP BY 1
        ), assets AS (
          SELECT corridor_id, CAST(round(avg(condition_score), 1) AS DOUBLE) AS avg_condition,
                 sum(CASE WHEN condition_band = 'Poor' THEN 1 ELSE 0 END) AS poor_condition_assets
          FROM {cat}.asset.fdp_asset GROUP BY 1
        ), invest AS (
          SELECT corridor_id, sum(planned_spend_nzd) AS planned_spend, max(corridor_manager_name) AS corridor_manager_name
          FROM {src}.investment_programme GROUP BY 1
        )
        SELECT r.corridor_id, r.corridor_name, r.road_id, r.region_code, CAST(r.length_km AS DECIMAL(4,1)) AS length_km,
               t.aadt, t.heavy_vehicle_pct, a.avg_condition, a.poor_condition_assets,
               CAST(coalesce(i.planned_spend, 0) AS DECIMAL(16, 2)) AS planned_spend,
               i.corridor_manager_name AS submitter_name,
               lower(concat(replace(i.corridor_manager_name, ' ', '.'), '@nzta.govt.nz')) AS contact_email
        FROM {src}.ref_corridors r
        LEFT JOIN traffic t USING (corridor_id)
        LEFT JOIN assets a USING (corridor_id)
        LEFT JOIN invest i USING (corridor_id)""",
    ),
    dict(
        product="asset-maintenance", domain="onf", dataset="eup_asset_maintenance", status="active",
        certification="Silver", layer="End User", sensitivity="internal", pii=False, freshness=24,
        name="Asset Maintenance Reporting", business="Region and contractor",
        purpose="Maintenance backlog, overdue work and year-to-date spend by region and contractor.",
        usage="The source for the maintenance contract performance dashboard.",
        limitations="Synthetic demo data. The financial year starts on 1 July.",
        owner="network.owner@nzta.govt.nz", steward="network.steward@nzta.govt.nz",
        upstream=["asset", "network-planning"],
        columns=[
            col("region", STR, "NZTA region name", required=True),
            col("contractor", STR, "Maintenance contractor holding the work orders", required=True),
            col("backlog_items", BIG, "Open and overdue maintenance work orders"),
            col("overdue_items", BIG, "Work orders past their due date"),
            col("completed_ytd", BIG, "Work orders closed this financial year"),
            col("spend_ytd", "DECIMAL(16,2)", "Maintenance spend this financial year, in NZD", logical="number"),
            col("avg_days_to_close", DBL, "Average days from raised to closed for closed work orders"),
            col("avg_corridor_condition", DBL, "Average condition of corridors the work orders sit on"),
        ],
        table_quality=[table_rule("overdue_within_backlog", "Overdue work orders are part of the backlog.",
                                  "overdue_items > backlog_items", "overdue_items <= backlog_items", "consistency")],
        sql="""
        WITH wo AS (
          SELECT w.*, a.region_code, a.corridor_id, a.asset_type
          FROM {src}.maintenance_work_orders w
          JOIN {cat}.asset.fdp_asset a USING (asset_id)
        )
        SELECT r.region_name AS region, wo.contractor,
               count_if(status IN ('Open', 'Overdue')) AS backlog_items,
               count_if(status = 'Overdue') AS overdue_items,
               count_if(status = 'Closed' AND raised_date >= DATE'2026-07-01') AS completed_ytd,
               CAST(sum(CASE WHEN raised_date >= DATE'2026-07-01' THEN cost_nzd ELSE 0 END) AS DECIMAL(16, 2)) AS spend_ytd,
               CAST(round(avg(CASE WHEN status = 'Closed' THEN days_open END), 1) AS DOUBLE) AS avg_days_to_close,
               CAST(round(avg(np.avg_condition), 1) AS DOUBLE) AS avg_corridor_condition
        FROM wo
        JOIN {src}.ref_regions r ON r.region_code = wo.region_code
        LEFT JOIN {cat}.network_planning.idp_network_planning np ON np.corridor_id = wo.corridor_id
        GROUP BY 1, 2""",
    ),
    dict(
        product="daily-network-ops", domain="onf", dataset="eup_daily_network_ops", status="draft",
        layer="End User", sensitivity="public", pii=False, freshness=1,
        name="Daily Network Operations view", business="Network event",
        purpose="Today's state highway events (crashes, closures, roadworks, weather) with the corridor's safety risk band.",
        usage="Feeds the TOC daily operations board. Refreshed hourly.",
        limitations="Synthetic demo data shaped like TOC live events.",
        owner="operations.owner@nzta.govt.nz", steward="operations.steward@nzta.govt.nz",
        upstream=["road-safety-performance"],
        columns=[
            col("event_id", STR, "Network event identifier", pk=True),
            col("event_type", STR, "Crash, breakdown, roadworks, closure, weather or debris", required=True),
            col("corridor_id", STR, "State highway corridor identifier", required=True),
            col("corridor_name", STR, "Corridor name"),
            col("road_id", STR, "State highway reference"),
            col("region_code", STR, "NZTA region code"),
            col("started_at", TS, "When the event started (UTC)", required=True),
            col("cleared_at", TS, "When the event cleared or is expected to clear (UTC)"),
            col("event_status", STR, "Active or Cleared", quality=[valid(["Active", "Cleared"])]),
            col("lanes_affected", INT, "Number of lanes affected"),
            col("travel_time_delta_min", DBL, "Extra travel time caused by the event, minutes"),
            col("corridor_risk_band", STR, "Latest corridor risk band from Road Safety Performance"),
        ],
        table_quality=[table_rule("clears_after_start", "An event clears after it starts.",
                                  "cleared_at < started_at", "cleared_at >= started_at", "consistency")],
        sql="""
        WITH risk AS (
          SELECT corridor_id, max_by(risk_band, period_month) AS corridor_risk_band
          FROM {cat}.road_safety_performance.idp_road_safety_performance GROUP BY 1
        )
        SELECT e.event_id, e.event_type, e.corridor_id, r.corridor_name, r.road_id, r.region_code, e.started_at,
               timestampadd(MINUTE, e.duration_min, e.started_at) AS cleared_at,
               CASE WHEN timestampadd(MINUTE, e.duration_min, e.started_at) > TIMESTAMP'2026-11-12 02:00:00'
                    THEN 'Active' ELSE 'Cleared' END AS event_status,
               e.lanes_affected, CAST(e.travel_time_delta_min AS DOUBLE) AS travel_time_delta_min, k.corridor_risk_band
        FROM {src}.live_network_events e
        JOIN {src}.ref_corridors r USING (corridor_id)
        LEFT JOIN risk k USING (corridor_id)""",
    ),
]

CONTRACT_STATUS = {"draft": "draft", "proposed": "proposed", "under_review": "proposed", "approved": "approved", "active": "active"}
GATE = {"draft": "G1", "proposed": "G2", "under_review": "stewards review", "approved": "G3", "active": "G4"}


class Dumper(yaml.SafeDumper):
    pass


Dumper.add_representer(str, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))


def dump(data) -> str:
    return yaml.dump(data, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=110)


def module(p):
    return p["product"].replace("-", "_")


def catalog_of(p):
    """The domain catalog of a product (the same name in dev and prod, with _dev or _prod added)."""
    return DOMAIN_CATALOG[p["domain"]]


def route_sql(p, sql):
    """Point each reference at the catalog that holds the object: {cat} for the product's own domain
    catalog, the bundle variable for another domain's catalog, and {src} sources by their catalog."""
    own = catalog_of(p)
    mod_catalog = {module(q): catalog_of(q) for q in PRODUCTS}

    def var(cat):
        return "{cat}" if cat == own else "{" + CATALOG_VAR[cat] + "}"

    sql = re.sub(r"\{cat\}\.(\w+)\.", lambda m: f"{var(mod_catalog[m.group(1)])}.{m.group(1)}.", sql)
    sql = re.sub(r"\{src\}\.(\w+)", lambda m: f"{var(SOURCE_CATALOG[m.group(1)])}.dp_sources.{m.group(1)}", sql)
    return sql


def contract_doc(p, host, dev, prod):
    props = []
    for c in p["columns"]:
        prop = {"name": c["name"], "logicalType": c.get("logical") or LOGICAL[c["ptype"]],
                "physicalType": c["ptype"]}
        if c.get("pk"):
            prop |= {"primaryKey": True, "required": True, "unique": True}
        elif c.get("required"):
            prop["required"] = True
        prop["description"] = c["desc"]
        if c.get("quality"):
            prop["quality"] = c["quality"]
        props.append(prop)
    obj = {"name": p["dataset"], "physicalName": p["dataset"], "physicalType": "materialized_view",
           "logicalType": "object", "businessName": p["business"],
           "description": f"{p['layer']} Data Product. {p['purpose']}", "properties": props}
    if p.get("table_quality"):
        obj["quality"] = p["table_quality"]
    return {
        "apiVersion": "v3.1.0", "kind": "DataContract", "id": p["product"], "name": p["name"], "version": "1.0.0",
        "status": CONTRACT_STATUS[p["status"]], "domain": p["domain"], "dataProduct": p["product"],
        "description": {"purpose": p["purpose"], "usage": p["usage"], "limitations": p["limitations"]},
        "team": {"name": DOMAINS[p["domain"]][0], "members": [
            {"username": p["owner"], "role": "Business Data Owner"},
            {"username": p["steward"], "role": "Data Steward"}]},
        "servers": [
            {"server": "dev", "type": "databricks", "environment": "dev", "host": host, "catalog": dev,
             "schema": module(p)},
            {"server": "prod", "type": "databricks", "environment": "prod", "host": host, "catalog": prod,
             "schema": module(p)}],
        "schema": [obj],
        "slaProperties": [{"property": "freshness", "value": p["freshness"], "unit": "h",
                           "description": f"Refreshed at least every {p['freshness']} hours (advisory)."}],
        "customProperties": [
            {"property": "governanceTier", "value": 2},
            {"property": "securityClassification", "value": p["sensitivity"]},
            {"property": "containsPii", "value": p["pii"]},
            {"property": "productLayer", "value": p["layer"]}],
    }


def access_doc(p):
    d = p["domain"]
    grants = [{"principal": f"dp-{d}-stewards", "privileges": ["SELECT"], "objects": [p["dataset"]]}]
    if p["sensitivity"] != "restricted":
        grants.insert(0, {"principal": f"dp-{d}-consumers", "privileges": ["SELECT"], "objects": [p["dataset"]]})
    if p["sensitivity"] in ("public", "internal"):
        grants.append({"principal": "dp-nzta-analysts", "privileges": ["SELECT"], "objects": [p["dataset"]]})
    return {"contract": p["product"], "grants": grants}


def product_doc(p, prod):
    custom = [{"property": "governanceTier", "value": 2}, {"property": "productLayer", "value": p["layer"]}]
    if p.get("certification"):
        custom.append({"property": "certificationLevel", "value": p["certification"]})
    doc = {
        "apiVersion": "v1.0.0", "kind": "DataProduct", "id": p["product"], "name": p["name"], "version": "1.0.0",
        "status": p["status"], "domain": p["domain"],
        "description": {"purpose": p["purpose"],
                        "usage": f"Start with the {p['name']} port, {prod}.{module(p)}.{p['dataset']}.",
                        "limitations": p["limitations"]},
    }
    if p.get("upstream"):
        doc["inputPorts"] = [{"name": u, "version": "1.0.0", "contractId": u} for u in p["upstream"]]
    doc["outputPorts"] = [{"name": p["name"], "version": "1.0.0", "contractId": p["product"],
                           "description": f"One row per {p['business'].lower()}, with the contract's rules applied in the pipeline."}]
    doc["customProperties"] = custom
    return doc


def header(lines):
    return "".join(f"# {l}\n" if l else "#\n" for l in lines)


def pipeline_code(p):
    sql = route_sql(p, p["sql"].strip("\n"))
    return f'''"""Lakeflow pipeline: the {p['dataset']} dataset of the {p['product']} contract, with the contract's rules.

{p['layer']} Data Product: {p['name']}. Reads the landed source systems in <catalog>.dp_sources
{"and the upstream products " + ", ".join(p["upstream"]) + " " if p.get("upstream") else ""}by full name, so Unity Catalog lineage links the
products. The column names must match the contract, or publish fails on schema drift. The rules are
not written here: the deploy copies the merged contract and contract_expectations.py next to this
file, and `rules.apply` turns the contract's row-level rules into expectations.
"""
from pyspark import pipelines as dp

from contract_expectations import ContractExpectations

rules = ContractExpectations.from_file(spark.conf.get("contract_path"))  # noqa: F821 (pipeline global)
CATALOG = spark.conf.get("catalog")  # noqa: F821
SOURCE = spark.conf.get("source_schema")  # noqa: F821
REG = spark.conf.get("catalog_regulatory")  # noqa: F821
TR = spark.conf.get("catalog_transport")  # noqa: F821
AN = spark.conf.get("catalog_analytics")  # noqa: F821


@dp.materialized_view(name="{p['dataset']}", comment="{p['name']} ({p['layer']} Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("{p['dataset']}")
def {p['dataset']}():
    return spark.sql(f"""
{sql.format(src="{SOURCE}", cat="{CATALOG}", reg="{REG}", tr="{TR}", an="{AN}")}""")
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="adb-0000000000000000.0.azuredatabricks.net")
    ap.add_argument("--ado-project", default="<ado-project>")
    a = ap.parse_args()
    contracts = ROOT / "data-contracts"

    for sub in ("contracts", "products"):
        shutil.rmtree(contracts / sub, ignore_errors=True)
    for old in ROOT.glob("dp-*"):
        if old.name != "dp-integration":
            shutil.rmtree(old)

    domains = {"domains": [{"name": CORE[0], "description": CORE[1]}] + [{
        "name": d, "parent": CORE[0], "description": desc,
        "team": {"name": f"{d}-domain", "title": f"{title} domain team",
                 "groups": [f"dp-{d}-stewards", f"dp-{d}-producers", PUBLISHER_GROUP]}}
        for d, (title, desc) in DOMAINS.items()]}
    (contracts / "domains" / "domains.yaml").write_text(header([
        "Domain registry: the NZTA business domains. Every contract and data product names one.",
        "The publish pipeline (dpi sync-domains) creates or updates each domain in Ontos and its owner",
        "team, and adds the listed groups to the team. It only adds. A new domain also needs a value in",
        "the dp_domain tag (config/platform.yaml) and the mandatory-field schema.",
        "Changes need a platform owner's review (required reviewer on /domains)."]) + dump(domains))

    for p in PRODUCTS:
        mod, d = module(p), p["domain"]
        cat = catalog_of(p)
        np_ = NewProduct.build(domain=d, product=p["product"], dataset=p["dataset"], catalog_dev=f"{cat}_dev",
                               catalog_prod=f"{cat}_prod")
        bundle = ROOT / f"dp-{p['product']}"
        for rel, text in np_.files("bundle").items():
            path = bundle / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text.replace("<ado-project>", a.ado_project), encoding="utf-8")

        db = (bundle / "databricks.yml").read_text()
        db = db.replace("https://adb-0000000000000000.0.azuredatabricks.net", f"https://{a.host}")
        db = db.replace("""  source_table:
    description: The table the pipeline reads
    default: <catalog>.<schema>.<source table>""", """  source_schema:
    description: Schema of the landed source systems (setup/nzta/sources.sql)
    default: ${var.catalog}.dp_sources""")
        db = db.replace("  catalog:\n    description: Catalog of the contract server for this target\n",
                        "  catalog:\n    description: Catalog of the contract server for this target\n"
                        + "".join(f"  catalog_{d}:\n    description: The {d} domain catalog (upstream reads)\n"
                                  for d in ("regulatory", "transport", "analytics")), 1)
        db = re.sub(r"(\n      catalog: (\S+)[^\n]*)",
                    lambda m: m.group(1) + "".join(
                        f"\n      catalog_{d}: {d}_{m.group(2).rsplit('_', 1)[1]}"
                        for d in ("regulatory", "transport", "analytics")), db)
        (bundle / "databricks.yml").write_text(db)

        res = (bundle / "resources" / f"{p['product']}.yml").read_text()
        res = res.replace("        source_table: ${var.source_table}",
                          "        catalog: ${var.catalog}\n        source_schema: ${var.source_schema}")
        res = res.replace("        catalog: ${var.catalog}\n        source_schema: ${var.source_schema}",
                          "        catalog: ${var.catalog}\n        source_schema: ${var.source_schema}\n"
                          "        catalog_regulatory: ${var.catalog_regulatory}\n"
                          "        catalog_transport: ${var.catalog_transport}\n"
                          "        catalog_analytics: ${var.catalog_analytics}")
        res = res.replace(f"comment: {np_.values['product_name']} data product",
                          f"comment: {p['name']} ({p['layer']}) data product")
        (bundle / "resources" / f"{p['product']}.yml").write_text(res)
        (bundle / "src" / "pipeline" / f"{mod}.py").write_text(pipeline_code(p))

        readme = bundle / "README.md"
        readme.write_text(readme.read_text().replace(np_.values["product_name"], p["name"], 1))

        cdir = contracts / "contracts" / d
        cdir.mkdir(parents=True, exist_ok=True)
        gate = GATE[p["status"]]
        (cdir / f"{p['product']}.odcs.yaml").write_text(header([
            f"{p['name']}: data contract for the {p['layer']} Data Product, built by the dp-{p['product']} bundle.",
            f"Status {p['status']} ({gate}). The {d} Data Stewards approve each pull request.",
            "Generated by scripts/nzta/build_products.py; edit the definition there, or edit here and stop regenerating."])
            + dump(contract_doc(p, a.host, f"{cat}_dev", f"{cat}_prod")))
        (cdir / f"{p['product']}.access.yaml").write_text(header([
            f"Access for the {p['name']} contract. Applied by the publish pipeline after merge. This is the",
            "full list of direct grants on the contract's objects: publish revokes anything else."])
            + dump(access_doc(p)))
        pdir = contracts / "products" / d
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / f"{p['product']}.odps.yaml").write_text(header([
            f"{p['name']} data product (ODPS v1.0.0), {p['layer']} layer. Registered in Ontos by the",
            f"publish pipeline (dpi sync-products), owned by the {d} domain team. Status {p['status']} ({gate})."])
            + dump(product_doc(p, f"{cat}_prod")))
        print(f"{p['product']:26} {d:11} {p['status']:9} dp-{p['product']}/")


if __name__ == "__main__":
    main()
