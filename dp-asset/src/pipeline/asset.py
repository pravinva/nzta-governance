"""Lakeflow pipeline: the fdp_asset dataset of the asset contract, with the contract's rules.

Foundational Data Product: Asset. Reads the landed source systems in <catalog>.dp_sources
by full name, so Unity Catalog lineage links the
products. The column names must match the contract, or publish fails on schema drift. The rules are
not written here: the deploy copies the merged contract and contract_expectations.py next to this
file, and `rules.apply` turns the contract's row-level rules into expectations.
"""
from pyspark import pipelines as dp

from contract_expectations import ContractExpectations

rules = ContractExpectations.from_file(spark.conf.get("contract_path"))  # noqa: F821 (pipeline global)
CATALOG = spark.conf.get("catalog")  # noqa: F821
SOURCE = spark.conf.get("source_schema")  # noqa: F821


@dp.materialized_view(name="fdp_asset", comment="Asset (Foundational Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("fdp_asset")
def fdp_asset():
    return spark.sql(f"""
        SELECT a.asset_id, a.asset_type, a.corridor_id, a.road_id, a.rp_km, a.latitude, a.longitude,
               a.condition_score,
               CASE WHEN a.condition_score >= 80 THEN 'Excellent' WHEN a.condition_score >= 60 THEN 'Good'
                    WHEN a.condition_score >= 40 THEN 'Fair' ELSE 'Poor' END AS condition_band,
               a.install_year, a.last_inspected_date, a.region_code
        FROM {SOURCE}.asset_management_system a""")
