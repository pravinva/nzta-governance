"""Lakeflow pipeline: the idp_road_safety_performance dataset of the road-safety-performance contract, with the contract's rules.

Integrated Data Product: Road Safety Performance. Reads the landed source systems in <catalog>.dp_sources
and the upstream products vehicle, citizen, asset by full name, so Unity Catalog lineage links the
products. The column names must match the contract, or publish fails on schema drift. The rules are
not written here: the deploy copies the merged contract and contract_expectations.py next to this
file, and `rules.apply` turns the contract's row-level rules into expectations.
"""
from pyspark import pipelines as dp

from contract_expectations import ContractExpectations

rules = ContractExpectations.from_file(spark.conf.get("contract_path"))  # noqa: F821 (pipeline global)
CATALOG = spark.conf.get("catalog")  # noqa: F821
SOURCE = spark.conf.get("source_schema")  # noqa: F821


@dp.materialized_view(name="idp_road_safety_performance", comment="Road Safety Performance (Integrated Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("idp_road_safety_performance")
def idp_road_safety_performance():
    return spark.sql(f"""
        WITH crash AS (
          SELECT c.*, v.class_group, p.birth_year
          FROM {SOURCE}.crash_analysis_system c
          LEFT JOIN {CATALOG}.vehicle.fdp_vehicle v ON v.plate_hash = sha2(c.vehicle_plate, 256)
          LEFT JOIN {CATALOG}.citizen.fdp_citizen p ON p.licence_number = c.driver_licence_number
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
          FROM {SOURCE}.traffic_counts t JOIN {SOURCE}.ref_corridors r USING (corridor_id)
        ), cond AS (
          SELECT corridor_id, avg(condition_score) AS avg_asset_condition FROM {CATALOG}.asset.fdp_asset GROUP BY 1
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
        JOIN {SOURCE}.ref_corridors r ON r.corridor_id = m.corridor_id
        JOIN vkt v ON v.corridor_id = m.corridor_id AND v.count_month = m.period_month
        LEFT JOIN cond c ON c.corridor_id = m.corridor_id""")
