"""Land NZTA sources and build the seven data products in the domain catalogs.

The proposed NZTA taxonomy puts each product in its domain's catalog:
  regulatory_<env>  vehicle, citizen (and the register sources they read)
  transport_<env>   asset, asset_maintenance, road_safety_performance, daily_network_ops
  analytics_<env>   network_planning

Reuses the SQL from land_data.py and only changes which catalog each object lands in.
Safe to re-run (CREATE OR REPLACE). Synthetic data only.

  python setup/nzta/land_domains.py --env dev --profile __DATABRICKS_PROFILE__
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from land_data import PRODUCT_SQL, SRC_SQL, WH_DEFAULT, run_sql, statements  # noqa: E402

# Which domain catalog each product schema lives in.
PRODUCT_HOME = {
    "vehicle": "regulatory",
    "citizen": "regulatory",
    "asset": "transport",
    "asset_maintenance": "transport",
    "road_safety_performance": "transport",
    "daily_network_ops": "transport",
    "network_planning": "analytics",
}

# Which domain catalog each source table lands in (the catalog of its main reader).
SOURCE_HOME = {
    "ref_regions": "transport",
    "ref_corridors": "transport",
    "ref_vehicle_class": "regulatory",
    "motor_vehicle_register": "regulatory",
    "driver_licence_register": "regulatory",
    "asset_management_system": "transport",
    "traffic_counts": "transport",
    "crash_analysis_system": "transport",
    "investment_programme": "transport",
    "maintenance_work_orders": "transport",
    "live_network_events": "transport",
}

SCHEMA_COMMENT = {
    "vehicle": "Vehicles domain: Foundational Data Product",
    "citizen": "Licensing domain: Foundational Data Product",
    "asset": "Network assets: Foundational Data Product",
    "road_safety_performance": "Safety domain: Integrated Data Product",
    "network_planning": "Planning domain: Integrated Data Product",
    "asset_maintenance": "Network assets: End User Data Product",
    "daily_network_ops": "Operations domain: End User Data Product",
}


def domain_catalog(domain: str, env: str) -> str:
    return f"{domain}_{env}"


def route_sql(sql: str, env: str) -> str:
    """Rewrite {c}.schema.table and ${catalog}.schema.table to the domain catalog for each object."""
    def repl(m: re.Match) -> str:
        schema, table = m.group(2), m.group(3)
        home = SOURCE_HOME[table] if schema == "dp_sources" else PRODUCT_HOME[schema]
        return f"{domain_catalog(home, env)}.{schema}.{table}"
    return re.sub(r"(\{c\}|\$\{catalog\})\.(\w+)\.(\w+)", repl, sql)


def counts_sql(env: str) -> str:
    c = lambda d: domain_catalog(d, env)  # noqa: E731
    return f"""SELECT 'vehicle' t, count(*) n FROM {c('regulatory')}.vehicle.fdp_vehicle
UNION ALL SELECT 'citizen', count(*) FROM {c('regulatory')}.citizen.fdp_citizen
UNION ALL SELECT 'asset', count(*) FROM {c('transport')}.asset.fdp_asset
UNION ALL SELECT 'safety', count(*) FROM {c('transport')}.road_safety_performance.idp_road_safety_performance
UNION ALL SELECT 'planning', count(*) FROM {c('analytics')}.network_planning.idp_network_planning
UNION ALL SELECT 'maintenance', count(*) FROM {c('transport')}.asset_maintenance.eup_asset_maintenance
UNION ALL SELECT 'ops', count(*) FROM {c('transport')}.daily_network_ops.eup_daily_network_ops"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", required=True, choices=("dev", "prod"))
    ap.add_argument("--profile", default="__DATABRICKS_PROFILE__")
    ap.add_argument("--warehouse", default=WH_DEFAULT)
    a = ap.parse_args()

    print("== schemas")
    for schema, comment in SCHEMA_COMMENT.items():
        cat = domain_catalog(PRODUCT_HOME[schema], a.env)
        run_sql(f"CREATE SCHEMA IF NOT EXISTS {cat}.{schema} COMMENT '{comment}'", a.warehouse, a.profile)
        print(f"  {cat}.{schema}")
    for home in ("regulatory", "transport"):
        cat = domain_catalog(home, a.env)
        run_sql(f"CREATE SCHEMA IF NOT EXISTS {cat}.dp_sources COMMENT 'Landed source-system extracts (synthetic)'",
                a.warehouse, a.profile)
        print(f"  {cat}.dp_sources")

    print("== sources")
    raw = SRC_SQL.read_text().replace("${catalog}", "{c}")
    for stmt in statements(raw):
        head = stmt.splitlines()[0].upper()
        if head.startswith("CREATE SCHEMA"):
            continue
        routed = route_sql(stmt, a.env)
        print(f"  {routed.splitlines()[0][:100]}")
        run_sql(routed, a.warehouse, a.profile)

    print("== products")
    for stmt in statements(route_sql(PRODUCT_SQL, a.env)):
        print(f"  {stmt.splitlines()[0][:100]}")
        run_sql(stmt, a.warehouse, a.profile)

    print("== counts")
    body = json.dumps({"warehouse_id": a.warehouse, "statement": counts_sql(a.env), "wait_timeout": "50s",
                       "format": "JSON_ARRAY", "disposition": "INLINE"})
    r = subprocess.run(["databricks", "api", "post", "/api/2.0/sql/statements", "--profile", a.profile,
                        "--json", body], capture_output=True, text=True)
    for row in (json.loads(r.stdout).get("result") or {}).get("data_array", []):
        print(f"  {row[0]}: {row[1]}")


if __name__ == "__main__":
    main()
