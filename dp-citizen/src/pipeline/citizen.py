"""Lakeflow pipeline: the fdp_citizen dataset of the citizen contract, with the contract's rules.

Foundational Data Product: Citizen. Reads the landed source systems in <catalog>.dp_sources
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


@dp.materialized_view(name="fdp_citizen", comment="Citizen (Foundational Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("fdp_citizen")
def fdp_citizen():
    return spark.sql(f"""
        SELECT concat('PER-', substr(sha2(d.licence_number, 256), 1, 12)) AS person_id, d.licence_number,
               year(d.date_of_birth) AS birth_year, d.licence_class, d.licence_stage, d.licence_status,
               d.region_code, r.region_name, d.research_consent
        FROM {SOURCE}.driver_licence_register d
        LEFT JOIN {SOURCE}.ref_regions r ON r.region_code = d.region_code""")
