"""Lakeflow pipeline: the idp_network_planning dataset of the network-planning contract, with the contract's rules.

Integrated Data Product: Network Planning. Reads the landed source systems in <catalog>.dp_sources
and the upstream products asset by full name, so Unity Catalog lineage links the
products. The column names must match the contract, or publish fails on schema drift. The rules are
not written here: the deploy copies the merged contract and contract_expectations.py next to this
file, and `rules.apply` turns the contract's row-level rules into expectations.
"""
from pyspark import pipelines as dp

from contract_expectations import ContractExpectations

rules = ContractExpectations.from_file(spark.conf.get("contract_path"))  # noqa: F821 (pipeline global)
CATALOG = spark.conf.get("catalog")  # noqa: F821
SOURCE = spark.conf.get("source_schema")  # noqa: F821


@dp.materialized_view(name="idp_network_planning", comment="Network Planning (Integrated Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("idp_network_planning")
def idp_network_planning():
    return spark.sql(f"""
        WITH traffic AS (
          SELECT corridor_id, CAST(avg(aadt) AS INT) AS aadt, CAST(round(avg(heavy_vehicle_pct), 1) AS DOUBLE) AS heavy_vehicle_pct
          FROM {SOURCE}.traffic_counts WHERE count_month >= DATE'2025-11-01' GROUP BY 1
        ), assets AS (
          SELECT corridor_id, CAST(round(avg(condition_score), 1) AS DOUBLE) AS avg_condition,
                 sum(CASE WHEN condition_band = 'Poor' THEN 1 ELSE 0 END) AS poor_condition_assets
          FROM {CATALOG}.asset.fdp_asset GROUP BY 1
        ), invest AS (
          SELECT corridor_id, sum(planned_spend_nzd) AS planned_spend, max(corridor_manager_name) AS corridor_manager_name
          FROM {SOURCE}.investment_programme GROUP BY 1
        )
        SELECT r.corridor_id, r.corridor_name, r.road_id, r.region_code, CAST(r.length_km AS DECIMAL(4,1)) AS length_km,
               t.aadt, t.heavy_vehicle_pct, a.avg_condition, a.poor_condition_assets,
               CAST(coalesce(i.planned_spend, 0) AS DECIMAL(16, 2)) AS planned_spend,
               i.corridor_manager_name AS submitter_name,
               lower(concat(replace(i.corridor_manager_name, ' ', '.'), '@nzta.govt.nz')) AS contact_email
        FROM {SOURCE}.ref_corridors r
        LEFT JOIN traffic t USING (corridor_id)
        LEFT JOIN assets a USING (corridor_id)
        LEFT JOIN invest i USING (corridor_id)""")
