"""Lakeflow pipeline: the eup_asset_maintenance dataset of the asset-maintenance contract, with the contract's rules.

End User Data Product: Asset Maintenance Reporting. Reads the landed source systems in <catalog>.dp_sources
and the upstream products asset, network-planning by full name, so Unity Catalog lineage links the
products. The column names must match the contract, or publish fails on schema drift. The rules are
not written here: the deploy copies the merged contract and contract_expectations.py next to this
file, and `rules.apply` turns the contract's row-level rules into expectations.
"""
from pyspark import pipelines as dp

from contract_expectations import ContractExpectations

rules = ContractExpectations.from_file(spark.conf.get("contract_path"))  # noqa: F821 (pipeline global)
CATALOG = spark.conf.get("catalog")  # noqa: F821
SOURCE = spark.conf.get("source_schema")  # noqa: F821


@dp.materialized_view(name="eup_asset_maintenance", comment="Asset Maintenance Reporting (End User Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("eup_asset_maintenance")
def eup_asset_maintenance():
    return spark.sql(f"""
        WITH wo AS (
          SELECT w.*, a.region_code, a.corridor_id, a.asset_type
          FROM {SOURCE}.maintenance_work_orders w
          JOIN {CATALOG}.asset.fdp_asset a USING (asset_id)
        )
        SELECT r.region_name AS region, wo.contractor,
               count_if(status IN ('Open', 'Overdue')) AS backlog_items,
               count_if(status = 'Overdue') AS overdue_items,
               count_if(status = 'Closed' AND raised_date >= DATE'2026-07-01') AS completed_ytd,
               CAST(sum(CASE WHEN raised_date >= DATE'2026-07-01' THEN cost_nzd ELSE 0 END) AS DECIMAL(16, 2)) AS spend_ytd,
               CAST(round(avg(CASE WHEN status = 'Closed' THEN days_open END), 1) AS DOUBLE) AS avg_days_to_close,
               CAST(round(avg(np.avg_condition), 1) AS DOUBLE) AS avg_corridor_condition
        FROM wo
        JOIN {SOURCE}.ref_regions r ON r.region_code = wo.region_code
        LEFT JOIN {CATALOG}.network_planning.idp_network_planning np ON np.corridor_id = wo.corridor_id
        GROUP BY 1, 2""")
