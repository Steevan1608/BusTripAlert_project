# Stage 4 - Routes and Approved Schedules

Stage 4 manages draft, pending, approved, and rejected routes.

## Eligibility

A route can be approved only when it has:

- A distinct origin and destination.
- At least 15 distinct route stops.
- At least 13 intermediate stops.
- Contiguous sequence numbers starting at 1.
- Verified geography master stops and parent hierarchy.
- Verification evidence and a named source for the route and each stop.
- Valid GPS provenance for every supplied coordinate.
- Administrator verification and approval.

Supplied GeoJSON geometry must be independently sourced and is never inferred from straight-line connections.

## Local data

Place sourced route JSON in `backend/data/routes/`:

- `routes.json`
- `route_stops.json`

The bundled files are empty lists; no fictional route or GPS record is imported.

## Commands

```powershell
Set-Location backend
python manage.py validate_route_data
python manage.py import_route_data
```

Imports create draft candidates and never set verification or approval. Verified database records are preserved on repeat imports.

## APIs

- `GET /api/v1/routes/`
- `GET /api/v1/routes/search/?q=<query>`
- `POST /api/v1/routes/<id>/submit/`
- `POST /api/v1/routes/<id>/approve/`
- `POST /api/v1/routes/<id>/reject/`
- `POST /api/v1/routes/<id>/verify/`
- `GET /api/v1/routes/<id>/eligibility/`
- `GET /api/v1/routes/<id>/map/`
- `GET/POST /api/v1/routes/<id>/stops/`
- `POST /api/v1/routes/<id>/stops/reorder/`
- `POST /api/v1/routes/<route_id>/stops/<stop_id>/verify/`

Public APIs expose only active, approved, eligible routes. Administrative approval and rejection require the administrator role.
