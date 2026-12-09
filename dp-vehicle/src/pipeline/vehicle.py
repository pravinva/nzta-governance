"""Lakeflow pipeline: the fdp_vehicle dataset of the vehicle contract, with the contract's rules.

Foundational Data Product: Vehicle. Reads the landed source systems in <catalog>.dp_sources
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


@dp.materialized_view(name="fdp_vehicle", comment="Vehicle (Foundational Data Product)",
                      table_properties=rules.table_properties())
@rules.apply("fdp_vehicle")
def fdp_vehicle():
    return spark.sql(f"""
        SELECT concat('VEH-', substr(sha2(v.vin, 256), 1, 12)) AS vehicle_id,
               sha2(v.plate, 256) AS plate_hash, v.vehicle_class, c.class_description, c.class_group,
               v.make, v.model, v.year_of_manufacture, v.fuel_type, v.registration_status, v.region_code,
               v.first_registered_date
        FROM {SOURCE}.motor_vehicle_register v
        JOIN {SOURCE}.ref_vehicle_class c ON c.vehicle_class = v.vehicle_class""")
