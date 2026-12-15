# BusTripAlert Stage 3 and Stage 4 Data

This directory contains source-file inputs for geography and route master data.

The JSON files are intentionally empty because BusTripAlert does not include authoritative real-world data. Do not replace these files with fabricated coordinates or routes.

## Geography

Use `backend/data/geography/*.json` with genuine sourced records. Validate and import with:

```powershell
python manage.py validate_geography_data
python manage.py import_geography_data
```

Every record requires a source URL, source name, and verification notes. Records with coordinates also require named GPS source evidence.

## Routes

Use `backend/data/routes/routes.json` and `route_stops.json` with genuine operator or agency evidence. Validate and import with:

```powershell
python manage.py validate_route_data
python manage.py import_route_data
```

Imports create draft records only. Administrators must verify and approve routes through the existing Django and React workflows.

Repeat imports are safe and do not overwrite verified records.

## Demo geography hierarchy

For a clearly marked local UI demonstration, seed:

```powershell
python manage.py seed_geography_demo
```

This creates 15 synthetic states, districts, cities, localities, and bus stops, plus the Andhra Pradesh / Vijayawada example. It does not create GPS coordinates or verified/approved records. The demo UI reads the records from `/api/v1/geography/demo/`; verified public geography endpoints remain separate.

## Importing the Telangana and Andhra Pradesh demo CSV

The bundled [geography_telangan_andhra_pradesh.csv](geography/geography_telangan_andhra_pradesh.csv) can be imported with:

```powershell
python manage.py import_geography_csv_demo
```

The importer creates countries, states, districts, cities, localities, and bus stops from the CSV. Rows remain unverified, no pickup is approved, and no GPS coordinates are fabricated.

The geography UI exposes those imported bus stops only in its clearly labeled CSV candidate selector. An authenticated passenger can save a pair of stop IDs as a `JourneyRequest` through `/api/v1/bookings/journey-requests/`; the record belongs to that user and is not a booking. The public verified geography and pickup endpoints continue to exclude these CSV candidates.
