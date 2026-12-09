"""Lakeflow pipeline: the eup_daily_network_ops dataset of the daily-network-ops contract, with the contract's rules.

End User Data Product: Daily Network Operations view. Reads the landed source systems in <catalog>.dp_sources
and the upstream products road-safety-performance by full name, so Unity Catalog lineage links the
products. The column names must match the contract, or publish fails on schema drift. The rules are
not written here: the deploy copies the merged contract and contract_expectations.py next to this
file, and `rules.apply` turns the contract's row-level rules into expectations.
"""
from pyspark import pipelines as dp

from contract_expectations import ContractExpectations

rules = ContractExpectations.from_file(spark.conf.get("contract_path"))  # noqa: F821 (pipeline global)
CATALOG = spark.conf.get("catalog")  # noqa: F821
SOURCE = spark.conf.get("source_schema")  # noqa: F821


@dp.materialized_view(name="eup_daily_network_ops", comment="Daily Network Operations view (End User Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("eup_daily_network_ops")
def eup_daily_network_ops():
    return spark.sql(f"""
        WITH risk AS (
          SELECT corridor_id, max_by(risk_band, period_month) AS corridor_risk_band
          FROM {CATALOG}.road_safety_performance.idp_road_safety_performance GROUP BY 1
        )
        SELECT e.event_id, e.event_type, e.corridor_id, r.corridor_name, r.road_id, r.region_code, e.started_at,
               timestampadd(MINUTE, e.duration_min, e.started_at) AS cleared_at,
               CASE WHEN timestampadd(MINUTE, e.duration_min, e.started_at) > TIMESTAMP'2026-11-12 02:00:00'
                    THEN 'Active' ELSE 'Cleared' END AS event_status,
               e.lanes_affected, CAST(e.travel_time_delta_min AS DOUBLE) AS travel_time_delta_min, k.corridor_risk_band
        FROM {SOURCE}.live_network_events e
        JOIN {SOURCE}.ref_corridors r USING (corridor_id)
        LEFT JOIN risk k USING (corridor_id)""")
