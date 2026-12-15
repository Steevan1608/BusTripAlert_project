# Stage 3 - Geography Master

Stage 3 maintains the verified geography hierarchy:

`Country -> State -> District -> City/Town/Village -> Locality -> Bus Stop`

## Data rules

- No real-world coordinates or locations are created unless an authoritative source supplies them.
- Source URLs must use HTTP or HTTPS.
- Coordinate-bearing records require separate GPS provenance and source names.
- Public APIs expose only active, administrator-verified records with verified parents.
- Admin edits reset verification decisions and require re-verification.
- Rejected records are inactive and excluded from public APIs.

## Local data

Place sourced JSON in `backend/data/geography/`:

- `countries.json`
- `states.json`
- `districts.json`
- `cities.json`
- `towns.json`
- `villages.json`
- `localities.json`
- `bus_stops.json`

The bundled files are empty lists; no fictional geography is imported.

## Commands

```powershell
Set-Location backend
python manage.py validate_geography_data
python manage.py import_geography_data
```

Imports are repeat-safe and do not overwrite administrator verification decisions.

## APIs

- `GET /api/v1/geography/countries/`
- `GET /api/v1/geography/states/`
- `GET /api/v1/geography/districts/`
- `GET /api/v1/geography/cities/`
- `GET /api/v1/geography/towns/`
- `GET /api/v1/geography/villages/`
- `GET /api/v1/geography/locations/`
- `GET /api/v1/geography/stops/`
- `GET /api/v1/geography/pickup-points/`
- `GET /api/v1/geography/search/?q=<query>`

Public lists support `search`, parent IDs, `kind`, `page`, and `page_size` where applicable.

Only authenticated administrators may create, update, verify, or reject records through `/api/v1/geography/admin/`.

For UI demonstration only, `python manage.py seed_geography_demo` creates 15 visibly synthetic records in each geography category. The isolated `GET /api/v1/geography/demo/` endpoint returns these unverified records and does not change verified public lists or booking choices.

The bundled `backend/data/geography/geography_telangan_andhra_pradesh.csv` is also explicitly demo-only data. Import it with `python manage.py import_geography_csv_demo`. Its `source_type` is retained on every geography model, and its bus stops are available as unverified candidates in the `csv_stops` collection returned by the demo endpoint. They are excluded from public verified geography and approved pickup APIs; their blank coordinates remain blank.

Authenticated users may save a selection of two such CSV candidates with:

```text
GET  /api/v1/bookings/journey-requests/
POST /api/v1/bookings/journey-requests/
```

The POST body contains `pickup_stop` and `destination_stop` database IDs. Requests are stored per user in SQLite and listed only to their owner. A CSV candidate selection is explicitly marked as a demo journey request, not a booking. Verified journey selections require both stops to be administrator-verified and approved pickups.
