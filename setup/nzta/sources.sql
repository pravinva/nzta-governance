-- Source systems feeding the NZTA Data Products. Synthetic, deterministic, NZ-flavoured.
-- These stand in for the Motor Vehicle Register, Driver Licence Register, RAMM asset
-- management, Crash Analysis System (CAS), TMS traffic counts, the NLTP investment
-- programme, maintenance work orders and TOC live network events.

CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_sources COMMENT 'Landed source-system extracts used to build NZTA Data Products (synthetic demo data)';
CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_vehicles COMMENT 'Vehicles domain: Foundational Data Products';
CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_licensing COMMENT 'Licensing domain: Foundational Data Products';
CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_network COMMENT 'Network assets domain: Foundational and End User Data Products';
CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_safety COMMENT 'Safety domain: Integrated Data Products';
CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_planning COMMENT 'Planning domain: Integrated Data Products (development)';
CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_operations COMMENT 'Operations domain: End User Data Products';
CREATE SCHEMA IF NOT EXISTS ${catalog}.dp_marketplace COMMENT 'Data Product Marketplace registry, written by the marketplace app service principal';

CREATE OR REPLACE TABLE ${catalog}.dp_sources.ref_regions AS
SELECT * FROM VALUES
  ('NTL', 'Northland', 'Te Tai Tokerau'), ('AKL', 'Auckland', 'Tāmaki Makaurau'), ('WKO', 'Waikato', 'Waikato'),
  ('BOP', 'Bay of Plenty', 'Te Moana-a-Toi'), ('GIS', 'Gisborne', 'Te Tairāwhiti'), ('HKB', 'Hawke''s Bay', 'Te Matau-a-Māui'),
  ('TKI', 'Taranaki', 'Taranaki'), ('MWT', 'Manawatū-Whanganui', 'Manawatū-Whanganui'), ('WGN', 'Wellington', 'Te Whanganui-a-Tara'),
  ('TAS', 'Tasman', 'Te Tai-o-Aorere'), ('NSN', 'Nelson', 'Whakatū'), ('MBH', 'Marlborough', 'Te Tauihu-o-te-waka'),
  ('WTC', 'West Coast', 'Te Tai Poutini'), ('CAN', 'Canterbury', 'Waitaha'), ('OTA', 'Otago', 'Ōtākou'), ('STL', 'Southland', 'Murihiku')
AS t(region_code, region_name, region_name_mi);

CREATE OR REPLACE TABLE ${catalog}.dp_sources.ref_corridors AS
SELECT * FROM VALUES
  ('C01', 'SH1 Auckland Southern Motorway', 'SH1', 'AKL', 32.0, -36.9500, 174.8400, 128000, 100),
  ('C02', 'SH1 Auckland Northern Motorway', 'SH1', 'AKL', 28.0, -36.7600, 174.7400, 96000, 100),
  ('C03', 'SH16 North-western Motorway', 'SH16', 'AKL', 24.0, -36.8600, 174.6600, 88000, 100),
  ('C04', 'SH20 Waterview to Manukau', 'SH20', 'AKL', 26.0, -36.9400, 174.7300, 72000, 100),
  ('C05', 'SH1 Waikato Expressway', 'SH1', 'WKO', 102.0, -37.6000, 175.1500, 38000, 110),
  ('C06', 'SH29 Kaimai Range', 'SH29', 'BOP', 46.0, -37.7600, 175.9300, 14500, 100),
  ('C07', 'SH2 Tauranga Eastern Link', 'SH2', 'BOP', 23.0, -37.7300, 176.3200, 21000, 110),
  ('C08', 'SH5 Napier to Taupō', 'SH5', 'HKB', 142.0, -39.2400, 176.4000, 4200, 100),
  ('C09', 'SH1 Desert Road', 'SH1', 'MWT', 63.0, -39.2500, 175.7300, 5200, 100),
  ('C10', 'SH3 New Plymouth to Hāwera', 'SH3', 'TKI', 72.0, -39.3500, 174.1500, 9800, 100),
  ('C11', 'SH2 Wellington to Hutt Valley', 'SH2', 'WGN', 18.0, -41.1900, 174.8900, 64000, 80),
  ('C12', 'SH1 Kāpiti Expressway', 'SH1', 'WGN', 33.0, -40.9300, 175.0100, 29000, 100),
  ('C13', 'SH2 Remutaka Hill', 'SH2', 'WGN', 22.0, -41.1000, 175.2300, 6900, 80),
  ('C14', 'SH6 Nelson to Blenheim', 'SH6', 'NSN', 115.0, -41.2700, 173.5200, 7600, 100),
  ('C15', 'SH1 Kaikōura Coast', 'SH1', 'CAN', 96.0, -42.3900, 173.6800, 3800, 100),
  ('C16', 'SH73 Arthur''s Pass', 'SH73', 'CAN', 88.0, -42.9400, 171.5600, 2100, 100),
  ('C17', 'SH1 Christchurch Southern Motorway', 'SH1', 'CAN', 21.0, -43.5600, 172.5800, 47000, 100),
  ('C18', 'SH6 Haast Pass', 'SH6', 'WTC', 140.0, -44.0900, 169.3600, 950, 100),
  ('C19', 'SH8 Lindis Pass', 'SH8', 'OTA', 64.0, -44.5900, 169.6500, 2400, 100),
  ('C20', 'SH6 Queenstown to Cromwell', 'SH6', 'OTA', 58.0, -45.0000, 168.9800, 16500, 100),
  ('C21', 'SH1 Dunedin Southern Motorway', 'SH1', 'OTA', 19.0, -45.9000, 170.4600, 32000, 100),
  ('C22', 'SH1 Invercargill to Gore', 'SH1', 'STL', 66.0, -46.2700, 168.6000, 6100, 100),
  ('C23', 'SH1 Brynderwyn Hills', 'SH1', 'NTL', 24.0, -35.9800, 174.4200, 11800, 100),
  ('C24', 'SH35 East Cape', 'SH35', 'GIS', 330.0, -37.9000, 178.1000, 900, 100)
AS t(corridor_id, corridor_name, road_id, region_code, length_km, centroid_lat, centroid_lon, base_aadt, speed_limit);

CREATE OR REPLACE TABLE ${catalog}.dp_sources.ref_vehicle_class AS
SELECT * FROM VALUES
  ('MA', 'Passenger car or van', 'Light'), ('MB', 'Goods van, truck or utility up to 3.5t', 'Light'),
  ('MC', 'Passenger van, up to 9 seats', 'Light'), ('LC', 'Motorcycle', 'Motorcycle'),
  ('NA', 'Light goods vehicle 3.5t to 12t', 'Heavy'), ('NB', 'Medium goods vehicle 12t to 20t', 'Heavy'),
  ('NC', 'Heavy goods vehicle over 20t', 'Heavy'), ('TA', 'Light trailer', 'Trailer')
AS t(vehicle_class, class_description, class_group);

CREATE OR REPLACE TABLE ${catalog}.dp_sources.motor_vehicle_register AS
WITH b AS (
  SELECT id, rand(11) r1, rand(12) r2, rand(13) r3, rand(14) r4, rand(15) r5, rand(16) r6, rand(17) r7 FROM range(8000)
), c AS (
  SELECT *, CASE WHEN r2 < 0.70 THEN 'MA' WHEN r2 < 0.78 THEN 'MB' WHEN r2 < 0.81 THEN 'MC' WHEN r2 < 0.85 THEN 'LC'
                 WHEN r2 < 0.90 THEN 'NA' WHEN r2 < 0.94 THEN 'NB' WHEN r2 < 0.98 THEN 'NC' ELSE 'TA' END AS vehicle_class
  FROM b
)
SELECT
  concat(char(65 + cast(id DIV 1000 AS INT)), char(65 + cast(floor(r1 * 26) AS INT)), char(65 + cast(floor(r3 * 26) AS INT)),
         lpad(cast(id % 1000 AS STRING), 3, '0')) AS plate,
  upper(concat('7A', substr(md5(cast(id AS STRING)), 1, 15))) AS vin,
  vehicle_class,
  CASE WHEN vehicle_class IN ('NA', 'NB', 'NC') THEN element_at(array('Isuzu', 'Hino', 'Fuso', 'Scania', 'Volvo', 'Kenworth', 'DAF'), cast(floor(r4 * 7) AS INT) + 1)
       WHEN vehicle_class = 'LC' THEN element_at(array('Honda', 'Yamaha', 'Suzuki', 'Kawasaki', 'Harley-Davidson'), cast(floor(r4 * 5) AS INT) + 1)
       WHEN vehicle_class = 'TA' THEN element_at(array('Sure-Trac', 'Kiwi Trailers', 'Mill Trailers'), cast(floor(r4 * 3) AS INT) + 1)
       ELSE element_at(array('Toyota', 'Toyota', 'Mazda', 'Ford', 'Holden', 'Nissan', 'Mitsubishi', 'Hyundai', 'Kia', 'Suzuki', 'Honda', 'Tesla', 'BYD', 'Volkswagen'), cast(floor(r4 * 14) AS INT) + 1) END AS make,
  CASE WHEN vehicle_class IN ('NA', 'NB', 'NC') THEN element_at(array('FVZ', 'Ranger', 'Canter', 'R500', 'FH16', 'T659', 'XF'), cast(floor(r5 * 7) AS INT) + 1)
       WHEN vehicle_class = 'LC' THEN element_at(array('CBR500', 'MT-07', 'V-Strom', 'Z900', 'Street Glide'), cast(floor(r5 * 5) AS INT) + 1)
       WHEN vehicle_class = 'TA' THEN 'Box trailer'
       ELSE element_at(array('Corolla', 'RAV4', 'Hilux', 'CX-5', 'Ranger', 'Commodore', 'Leaf', 'Outlander', 'Tucson', 'Sportage', 'Swift', 'Civic', 'Model Y', 'Atto 3', 'Golf'), cast(floor(r5 * 15) AS INT) + 1) END AS model,
  cast(1995 + floor(pow(r6, 0.6) * 31) AS INT) AS year_of_manufacture,
  CASE WHEN vehicle_class IN ('NA', 'NB', 'NC') THEN 'Diesel' WHEN vehicle_class = 'TA' THEN 'None'
       WHEN r7 < 0.58 THEN 'Petrol' WHEN r7 < 0.78 THEN 'Diesel' WHEN r7 < 0.88 THEN 'Hybrid' WHEN r7 < 0.96 THEN 'Electric' ELSE 'Plug-in hybrid' END AS fuel_type,
  CASE WHEN r3 < 0.88 THEN 'Licensed' WHEN r3 < 0.95 THEN 'Unlicensed' ELSE 'Cancelled' END AS registration_status,
  element_at(array('AKL', 'AKL', 'AKL', 'AKL', 'AKL', 'WKO', 'WKO', 'BOP', 'BOP', 'WGN', 'WGN', 'CAN', 'CAN', 'CAN', 'OTA', 'OTA', 'NTL', 'HKB', 'TKI', 'MWT', 'MWT', 'NSN', 'TAS', 'MBH', 'WTC', 'STL', 'GIS'), cast(floor(r1 * 27) AS INT) + 1) AS region_code,
  date_add(DATE'1995-01-01', cast(floor(pow(r6, 0.6) * 11600) AS INT)) AS first_registered_date,
  concat(element_at(array('Aroha', 'Wiremu', 'Mere', 'Tama', 'Sarah', 'James', 'Priya', 'Wei', 'Emma', 'Liam', 'Hemi', 'Olivia', 'Noah', 'Ana', 'Sione', 'Grace'), cast(floor(r4 * 16) AS INT) + 1), ' ',
         element_at(array('Ngata', 'Smith', 'Williams', 'Patel', 'Chen', 'Brown', 'Tane', 'Wilson', 'Taylor', 'Singh', 'Fifita', 'Walker', 'Kim', 'Parata', 'Harris', 'Nguyen'), cast(floor(r5 * 16) AS INT) + 1)) AS registered_person_name,
  concat('owner', cast(id AS STRING), '@example.co.nz') AS registered_person_email
FROM c;

CREATE OR REPLACE TABLE ${catalog}.dp_sources.driver_licence_register AS
WITH b AS (SELECT id, rand(21) r1, rand(22) r2, rand(23) r3, rand(24) r4, rand(25) r5, rand(26) r6 FROM range(6000))
SELECT
  concat(char(65 + cast(id DIV 1000 AS INT)), char(65 + cast(floor(r1 * 26) AS INT)), lpad(cast(100000 + id * 13 % 900000 AS STRING), 6, '0')) AS licence_number,
  element_at(array('Aroha', 'Wiremu', 'Mere', 'Tama', 'Sarah', 'James', 'Priya', 'Wei', 'Emma', 'Liam', 'Hemi', 'Olivia', 'Noah', 'Ana', 'Sione', 'Grace', 'Ngaio', 'Rawiri', 'Mia', 'Jack'), cast(floor(r2 * 20) AS INT) + 1) AS first_name,
  element_at(array('Ngata', 'Smith', 'Williams', 'Patel', 'Chen', 'Brown', 'Tane', 'Wilson', 'Taylor', 'Singh', 'Fifita', 'Walker', 'Kim', 'Parata', 'Harris', 'Nguyen', 'Te Rangi', 'Jones'), cast(floor(r3 * 18) AS INT) + 1) AS last_name,
  date_add(DATE'1940-01-01', cast(floor((0.35 + 0.65 * pow(r4, 0.8)) * 25200) AS INT)) AS date_of_birth,
  CASE WHEN r5 < 0.80 THEN '1' WHEN r5 < 0.86 THEN '2' WHEN r5 < 0.89 THEN '3' WHEN r5 < 0.91 THEN '4' WHEN r5 < 0.94 THEN '5' ELSE '6' END AS licence_class,
  CASE WHEN r6 < 0.12 THEN 'Learner' WHEN r6 < 0.25 THEN 'Restricted' ELSE 'Full' END AS licence_stage,
  CASE WHEN r1 < 0.91 THEN 'Current' WHEN r1 < 0.95 THEN 'Expired' WHEN r1 < 0.98 THEN 'Suspended' ELSE 'Disqualified' END AS licence_status,
  element_at(array('AKL', 'AKL', 'AKL', 'AKL', 'AKL', 'WKO', 'WKO', 'BOP', 'BOP', 'WGN', 'WGN', 'CAN', 'CAN', 'CAN', 'OTA', 'OTA', 'NTL', 'HKB', 'TKI', 'MWT', 'MWT', 'NSN', 'TAS', 'MBH', 'WTC', 'STL', 'GIS'), cast(floor(r3 * 27) AS INT) + 1) AS region_code,
  concat('driver', cast(id AS STRING), '@example.co.nz') AS email,
  concat('021 ', lpad(cast(id * 7919 % 1000000 AS STRING), 6, '0')) AS mobile_phone,
  r2 < 0.64 AS research_consent
FROM b;

CREATE OR REPLACE TABLE ${catalog}.dp_sources.asset_management_system AS
WITH b AS (SELECT id, rand(31) r1, rand(32) r2, rand(33) r3, rand(34) r4, rand(35) r5, randn(36) z FROM range(4000))
SELECT
  concat('AST-', lpad(cast(id + 1 AS STRING), 6, '0')) AS asset_id,
  CASE WHEN r1 < 0.45 THEN 'Pavement' WHEN r1 < 0.55 THEN 'Bridge' WHEN r1 < 0.72 THEN 'Culvert' WHEN r1 < 0.80 THEN 'Retaining wall'
       WHEN r1 < 0.90 THEN 'Safety barrier' ELSE 'Signage' END AS asset_type,
  c.corridor_id, c.road_id, c.region_code,
  round(r2 * c.length_km, 2) AS rp_km,
  round(c.centroid_lat + (r3 - 0.5) * 0.25, 5) AS latitude,
  round(c.centroid_lon + (r4 - 0.5) * 0.25, 5) AS longitude,
  round(greatest(5, least(100, 68 + z * 16 - CASE WHEN c.base_aadt < 5000 THEN 8 ELSE 0 END)), 1) AS condition_score,
  cast(1955 + floor(r5 * 70) AS INT) AS install_year,
  date_add(DATE'2026-01-01', cast(floor(r2 * 300) AS INT)) AS last_inspected_date
FROM b JOIN ${catalog}.dp_sources.ref_corridors c ON c.corridor_id = concat('C', lpad(cast(id % 24 + 1 AS STRING), 2, '0'));

CREATE OR REPLACE TABLE ${catalog}.dp_sources.traffic_counts AS
WITH m AS (SELECT add_months(DATE'2024-11-01', cast(id AS INT)) AS count_month FROM range(24))
SELECT
  c.corridor_id, m.count_month,
  cast(c.base_aadt * (0.92 + 0.12 * rand(41)) * (1 + 0.06 * sin(month(m.count_month) / 12.0 * 6.283)) AS INT) AS aadt,
  round(CASE WHEN c.base_aadt < 10000 THEN 13 + 6 * rand(42) ELSE 7 + 5 * rand(42) END, 1) AS heavy_vehicle_pct,
  'TMS' AS count_source
FROM ${catalog}.dp_sources.ref_corridors c CROSS JOIN m;

CREATE OR REPLACE TABLE ${catalog}.dp_sources.crash_analysis_system AS
WITH b AS (SELECT id, rand(51) r1, rand(52) r2, rand(53) r3, rand(54) r4, rand(55) r5, rand(56) r6 FROM range(12000))
SELECT
  concat('CAS-', lpad(cast(2024000000 + id AS STRING), 10, '0')) AS crash_id,
  date_add(DATE'2024-11-01', cast(floor(r1 * 730) AS INT)) AS crash_date,
  concat('C', lpad(cast(least(24, 1 + floor(pow(r2, 1.7) * 24)) AS STRING), 2, '0')) AS corridor_id,
  CASE WHEN r3 < 0.014 THEN 'Fatal' WHEN r3 < 0.085 THEN 'Serious' WHEN r3 < 0.33 THEN 'Minor' ELSE 'Non-injury' END AS crash_severity,
  CASE WHEN r3 < 0.014 THEN 1 + cast(floor(r4 * 1.6) AS INT) ELSE 0 END AS deaths,
  CASE WHEN r3 < 0.014 THEN cast(floor(r4 * 2) AS INT) WHEN r3 < 0.085 THEN 1 + cast(floor(r4 * 1.5) AS INT) ELSE 0 END AS serious_injuries,
  CASE WHEN r3 < 0.33 THEN cast(floor(r5 * 3) AS INT) ELSE 0 END AS minor_injuries,
  element_at(array('Fine', 'Fine', 'Fine', 'Light rain', 'Heavy rain', 'Fog', 'Strong wind', 'Snow or ice'), cast(floor(r5 * 8) AS INT) + 1) AS weather,
  element_at(array('Bright sun', 'Overcast', 'Twilight', 'Dark'), cast(floor(r6 * 4) AS INT) + 1) AS light_condition,
  element_at(array('Lost control on bend', 'Rear end', 'Head-on', 'Crossing or turning', 'Pedestrian', 'Overtaking', 'Run off straight'), cast(floor(r4 * 7) AS INT) + 1) AS crash_movement,
  id % 8000 AS vehicle_row,
  id * 7 % 6000 AS licence_row
FROM b;

CREATE OR REPLACE TABLE ${catalog}.dp_sources.crash_analysis_system AS
SELECT c.crash_id, c.crash_date, c.corridor_id, c.crash_severity, c.deaths, c.serious_injuries, c.minor_injuries,
       c.weather, c.light_condition, c.crash_movement, v.plate AS vehicle_plate, d.licence_number AS driver_licence_number
FROM ${catalog}.dp_sources.crash_analysis_system c
LEFT JOIN (SELECT plate, row_number() OVER (ORDER BY plate) - 1 AS rn FROM ${catalog}.dp_sources.motor_vehicle_register) v ON v.rn = c.vehicle_row
LEFT JOIN (SELECT licence_number, row_number() OVER (ORDER BY licence_number) - 1 AS rn FROM ${catalog}.dp_sources.driver_licence_register) d ON d.rn = c.licence_row;

CREATE OR REPLACE TABLE ${catalog}.dp_sources.investment_programme AS
WITH b AS (SELECT id, rand(61) r1, rand(62) r2, rand(63) r3 FROM range(72))
SELECT
  concat('NLTP-', lpad(cast(id + 101 AS STRING), 4, '0')) AS project_id,
  c.corridor_id,
  concat(c.road_id, ' ', element_at(array('safety improvements', 'resilience works', 'pavement rehabilitation', 'intersection upgrade', 'median barrier', 'bridge strengthening', 'passing lanes', 'shared path'), cast(floor(r1 * 8) AS INT) + 1), ' (', c.corridor_name, ')') AS project_name,
  element_at(array('State highway improvements', 'State highway maintenance', 'Road to Zero safety', 'Walking and cycling', 'Resilience'), cast(floor(r2 * 5) AS INT) + 1) AS activity_class,
  '2024-27' AS nltp_period,
  cast(round((0.8 + r3 * 40) * 1000000, -3) AS DECIMAL(14, 2)) AS planned_spend_nzd,
  element_at(array('Business case', 'Pre-implementation', 'Implementation', 'Implementation', 'Complete'), cast(floor(r1 * 5) AS INT) + 1) AS phase,
  concat(element_at(array('Mere', 'James', 'Priya', 'Hemi', 'Olivia', 'Wei'), cast(floor(r2 * 6) AS INT) + 1), ' ',
         element_at(array('Parata', 'Walker', 'Singh', 'Te Rangi', 'Harris', 'Chen'), cast(floor(r3 * 6) AS INT) + 1)) AS corridor_manager_name
FROM b JOIN ${catalog}.dp_sources.ref_corridors c ON c.corridor_id = concat('C', lpad(cast(id % 24 + 1 AS STRING), 2, '0'));

CREATE OR REPLACE TABLE ${catalog}.dp_sources.maintenance_work_orders AS
WITH b AS (SELECT id, rand(71) r1, rand(72) r2, rand(73) r3, rand(74) r4 FROM range(6000))
SELECT
  concat('WO-', lpad(cast(id + 1 AS STRING), 6, '0')) AS work_order_id,
  concat('AST-', lpad(cast(cast(floor(r1 * 4000) AS INT) + 1 AS STRING), 6, '0')) AS asset_id,
  element_at(array('Fulton Hogan', 'Downer', 'HEB Construction', 'Higgins', 'Fulton Hogan', 'Downer', 'Broadspectrum', 'Waka Kotahi NOC'), cast(floor(r2 * 8) AS INT) + 1) AS contractor,
  date_add(DATE'2025-07-01', cast(floor(r3 * 495) AS INT)) AS raised_date,
  CASE WHEN r4 < 0.62 THEN 'Closed' WHEN r4 < 0.86 THEN 'Open' ELSE 'Overdue' END AS status,
  cast(round(800 + pow(r2, 3) * 120000, 2) AS DECIMAL(12, 2)) AS cost_nzd,
  cast(2 + floor(pow(r1, 2) * 90) AS INT) AS days_open
FROM b;

CREATE OR REPLACE TABLE ${catalog}.dp_sources.live_network_events AS
WITH b AS (SELECT id, rand(81) r1, rand(82) r2, rand(83) r3, rand(84) r4 FROM range(1500))
SELECT
  concat('EVT-', lpad(cast(id + 1 AS STRING), 6, '0')) AS event_id,
  element_at(array('Crash', 'Breakdown', 'Breakdown', 'Roadworks', 'Roadworks', 'Closure', 'Weather', 'Debris'), cast(floor(r1 * 8) AS INT) + 1) AS event_type,
  concat('C', lpad(cast(least(24, 1 + floor(pow(r2, 1.5) * 24)) AS STRING), 2, '0')) AS corridor_id,
  timestampadd(MINUTE, cast(floor(r3 * 20160) AS INT), TIMESTAMP'2026-10-30 00:00:00') AS started_at,
  cast(10 + floor(pow(r4, 2) * 360) AS INT) AS duration_min,
  cast(1 + floor(r4 * 2.5) AS INT) AS lanes_affected,
  round(pow(r1 * r4, 0.7) * 45, 1) AS travel_time_delta_min
FROM b;
