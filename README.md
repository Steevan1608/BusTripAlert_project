# BusTripAlert

**Smart Bus Boarding Alert System**

BusTripAlert is a Django and SQLite web platform for passengers, bus operators, and platform administrators. The implementation includes authentication, role-based dashboards, shared geography, and route-master workflows.

**Current implementation:** Geography and route-management workflows are implemented. No authoritative real-world geography dataset is included or imported; geography records in the local SQLite database remain candidates unless they have complete administrator verification evidence.

---

## Features Implemented

### Authentication

- Email and password login
- Public passenger registration
- Secure logout
- Forgot-password and reset-password flow
- Change-password flow
- Remember-me session control
- Login brute-force protection
- Django password hashing and validation
- CSRF and secure cookie protection
- Inactive-account login restriction

### Role-Based Access

The project has four implemented roles:

| Role | Access |
|---|---|
| **Passenger** | Passenger dashboard, profile, and password management |
| **Operator** | Operator dashboard, profile, and password management |
| **Admin** | Admin dashboard, user management, operator management, account creation, and Django Admin |
| **Demo** | Protected internal demo login and demo status workspace |

Public registration always creates a passenger account. Operator and admin accounts must be created through authorized administrative workflows.

### Dashboards

- Separate passenger, operator, and admin dashboards
- Responsive Bootstrap 5 sidebar layout
- Role information and account status
- Admin statistics for total users, passengers, operators, and active accounts
- Recent-user and role-based account views

### Administrator Tools

- Search users by name or email
- Filter users by role and account status
- Create passenger, operator, or admin accounts
- Activate or deactivate accounts
- Protect the current admin account from self-deactivation
- Access Django's built-in administration interface

### REST API

The project includes Django REST Framework endpoints for:

- Passenger registration
- Session login and logout
- Profile retrieval and update
- Password change
- Admin-only user directory retrieval
- Geography search, location lists, and approved pickup points
- Route search, details, ordered stops, maps, eligibility, verification, and approval

The versioned API is mounted under `/api/v1/`. Existing unversioned API routes remain available for compatibility.

### Geography and Route Master (Stages 3–4)

- State, district, city/town/village, locality/area/colony, and bus-stop models with parent validation and duplicate protection.
- Admin geography CRUD and explicit verification with named source URLs, verification notes, and verifier identity; coordinate-bearing records require separate named GPS provenance.
- Public geography APIs expose active, administrator-verified records only.
- `import_geography` imports sourced CSV candidates idempotently; it never marks records verified or pickup-approved. An administrator must review and verify each hierarchy level before public use.
- No real-world verified geography dataset is supplied. Do not treat example, test, or route-candidate names as verified service locations.
- Route candidates, ordered route stops, named verification/GPS evidence, eligibility checks, and admin approval.
- Journey-eligible routes require at least 15 distinct verified ordered stops, at least 13 intermediates, matching endpoints, and GPS provenance for every supplied coordinate.
- Route map previews use verified route geometry or stop coordinates; the frontend does not invent coordinates.
- Legacy auto-approved seed routes were demoted because their route evidence and GPS provenance were not verifiable.
- `seed_route_candidates` creates 30 draft AP-to-Hyderabad candidates without stops, coordinates, or approvals. These candidates do **not** satisfy the required 30 genuinely verified routes until authoritative data is entered and reviewed.

#### Seeding local development/demo data

For SQLite-only local development and API testing, run:

```powershell
python manage.py seed_demo_data
```

The command is idempotent and creates a separate, deterministically named dataset: 2 demo states, 14 districts, 16 cities, 15 Hyderabad localities, 30 bus stops, 30 draft routes, and 450 ordered route-stop relationships. Every generated record is marked `DEMO_TEST_DATA`, `UNVERIFIED`, and `NOT APPROVED`; generated GPS values are synthetic development coordinates, not verified real-world data. Demo bus stops are not approved pickup points, and route geometry is left empty.

Public geography and route APIs intentionally do not publish these unverified records. Admin-only route views can inspect the seeded routes and their stop order, while eligibility and approval continue to fail until actual authoritative evidence is reviewed through the existing workflows. This dataset is for testing only and does not complete Stage 3 verification or Stage 4 route approval.

#### Importing the bundled GTFS-style CSV data

The repository includes a synthetic GTFS-style bus dataset at `backend/data/sample_gtfs/`. Import it idempotently with:

```powershell
Set-Location backend
python manage.py migrate
python manage.py import_gtfs_demo
```

The command imports agencies as demo operator profiles, routes, stops, trips, trip schedules, and cancellation/delay/detour alerts. All geography and route records remain `GTFS_DEMO_DATA`, unverified, and draft/pending. The sample has only three stops per route, so it does not satisfy the project's 15-distinct-stop route eligibility rule.

#### Importing geography source data

Use the existing SQLite database and the geography models. Prepare a UTF-8 CSV with exactly these columns:

```text
record_type,state_name,state_code,district_name,city_name,city_kind,locality_name,locality_kind,stop_name,stop_code,latitude,longitude,is_pickup,provenance,provenance_name,verification_notes,gps_provenance,gps_source_name,verification_status
```

Each row describes one entity. Use `record_type` values `state`, `district`, `city`, `locality`, or `stop`. Include the ancestor fields for the row: state rows require `state_name` and `state_code`; district rows also require `district_name`; city rows require `city_name` and `city_kind`; locality rows require both city fields plus `locality_name` and `locality_kind`; stop rows require the city fields and `stop_name` (locality fields are optional). Allowed city kinds are `CITY`, `TOWN`, and `VILLAGE`; locality kinds are `LOCALITY`, `AREA`, `COLONY`, and `NEIGHBORHOOD`.

`latitude` and `longitude` apply to the entity in that row and must be supplied together. If coordinates are supplied, include `gps_provenance` as an HTTP(S) source URL and `gps_source_name`. Every row also requires `provenance` (HTTP(S) source URL), `provenance_name`, `verification_notes`, and `verification_status=UNVERIFIED`. For stop rows, `stop_code` is optional and `is_pickup` accepts `true` or `false`. Leave inapplicable columns empty. Use real source evidence; do not copy test URLs or invent coordinates.

Import with:

```powershell
python manage.py import_geography path\to\authoritative-source.csv
```

Rows can be in any order; imports are transactionally validated and parents are resolved by their actual names, codes, kinds, and relationships. Re-running the same file is safe. Unverified records may be updated from the source file; verified records are preserved and conflicting identity data aborts the import. The importer accepts only `UNVERIFIED` status, never sets `is_verified` or `is_approved_pickup`, and requires administrators to verify state → district → city → locality → stop through the existing admin workflow.

### Authentication Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/accounts/register/` | Public passenger registration |
| `POST /api/v1/accounts/register/operator/` | Public operator registration (pending approval) |
| `POST /api/v1/accounts/login/` | Session login and JWT issuance |
| `POST /api/v1/accounts/token/` | JWT issuance |
| `POST /api/v1/accounts/token/refresh/` | JWT refresh with rotation |
| `POST /api/v1/accounts/logout/` | Logout and refresh-token blacklist |
| `GET /api/v1/accounts/profile/` | Authenticated profile |
| `PATCH /api/v1/accounts/profile/update/` | Profile update |
| `POST /api/v1/accounts/change-password/` | Password change |
| `POST /api/v1/demo/login/` | Protected internal demo login |

Additional operator profile and approval endpoints are mounted under `/api/v1/operators/`.

### Future Module Boundaries

The repository contains separate Django application boundaries for:

- Passengers
- Bookings
- Live tracking
- Notifications
- Payments
- Support
- Admin panel
- Demo

Booking, live vehicle tracking, payment, notification, and support behavior is not yet implemented. GPS provenance and verified route-point mapping are implemented; live vehicle tracking is not.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python, Django |
| REST API | Django REST Framework |
| Database | SQLite |
| Frontend | React, Vite, Axios, React Router |
| Icons | Bootstrap Icons |
| Authentication | Django sessions and custom email user model |
| Configuration | Python DotEnv |
| Cache | Django LocMemCache |
| Testing | Django TestCase |

---

## Project Structure

```text
BusTripAlert/
|-- backend/                Django REST API and server-rendered pages
|   |-- config/             Django project configuration
|   |-- apps/
|   |   |-- accounts/       Authentication, roles, dashboards, and APIs
|   |   |-- passengers/     Future passenger features
|   |   |-- operators/      Operator profiles and approval
|   |   |-- buses/          Fleet management
|   |   |-- geography/      Shared locations, bus stops, and verification APIs
|   |   |-- routes/         Route master, ordered stops, and schedules
|   |   |-- bookings/       Future bookings and QR tickets
|   |   |-- tracking/       Future live GPS tracking
|   |   |-- notifications/  Future alerts
|   |   |-- payments/       Future payment processing
|   |   |-- support/        Future support system
|   |   |-- admin_panel/    Future platform tools
|   |   `-- demo/           Demonstration module
|   |-- templates/          Shared and role-based HTML templates
|   |-- static/             CSS and JavaScript
|   |-- media/              Uploaded media files
|   |-- manage.py           Django command-line application
|   |-- requirements.txt    Python dependencies
|   `-- .env                Private backend environment configuration
`-- frontend/               React and Vite client application
```

---

## Database

The application uses SQLite and the custom Django user model `apps.accounts.models.User`.

The custom user table is `accounts_user`. Stage 3–4 also uses geography tables for states, districts, cities, localities, and bus stops, plus route, route-stop, and trip-schedule tables. Verification records include the administrator, time, source provenance, and (where supplied) GPS provenance.

The user table stores:

- Name
- Email
- Phone number
- Role
- Password hash
- Active status
- Staff status
- Superuser status
- Date joined
- Last login

The SQLite database is stored at `backend/db.sqlite3`. Database credentials are not required.

---

## Security

- Unique, normalized email addresses
- PBKDF2 password hashing through Django
- Django password validation
- Email-based authentication
- Server-side role checks
- DRF permission classes
- Login attempt limits
- CSRF protection
- HTTP-only session cookies
- SameSite cookie policy
- Secure production cookies
- HTTPS redirect in production
- Public registration privilege-escalation prevention
- Profile fields restricted to name and phone number

---

## Quick Start

### 1. Create a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -r backend\requirements.txt
```

### 3. Configure environment

Copy `backend\.env.example` to `backend\.env`, then set the security values:

```text
SECRET_KEY=replace-with-a-strong-secret-key
DEBUG=True
```

### 4. Run migrations

```powershell
cd backend
python manage.py makemigrations
python manage.py migrate
```

### 5. Create an administrator

```powershell
python manage.py createsuperuser
```

### 6. Start the server

```powershell
python manage.py runserver
```

Open:
```text
http://127.0.0.1:8000/
```

### 7. Start the frontend

In a separate terminal:

```powershell
cd frontend
npm install
npm run dev
```

---

## Main URLs

| URL | Description |
|---|---|
| `/` | Login or role-dashboard redirect |
| `/accounts/register/` | Passenger registration |
| `/accounts/login/` | Login |
| `/accounts/profile/` | User profile |
| `/accounts/change-password/` | Password change |
| `/accounts/forgot-password/` | Password reset request |
| `/dashboard/passenger/` | Passenger dashboard |
| `/dashboard/operator/` | Operator dashboard |
| `/dashboard/admin/` | Admin dashboard |
| `/dashboard/admin/users/` | User management |
| `/dashboard/admin/operators/` | Operator directory |
| `/dashboard/admin/users/create/` | Create user or operator accounts |
| `/geography` | Shared database-backed location search and map preview |
| `/routes` | Route search, ordered stops, eligibility, and route maps |
| `/admin/geography` | Admin geography CRUD and evidence verification |
| `/admin/` | Django administration |
| `/api/v1/health/` | Versioned backend health and SQLite connectivity check |
| `/api/v1/accounts/` | Versioned accounts REST API |
| `/api/v1/operators/` | Versioned operator profile and approval REST API |
| `/api/v1/geography/` | Shared geography, location search, and approved pickup APIs |
| `/api/v1/routes/` | Route master, search, stop, map, eligibility, and approval APIs |
| `/api/v1/demo/` | Protected internal demo REST API |

---

## Running Tests

Run Django system checks:

```powershell
python manage.py check
```

Run application tests:

```powershell
python manage.py test apps.accounts apps.buses apps.demo apps.geography apps.operators apps.routes -v 1
```

Build the frontend:

```powershell
cd ..\frontend
npm run build
```

Create or refresh unverified AP-to-Hyderabad route candidates (safe to rerun):

```powershell
cd ..\backend
python manage.py seed_route_candidates
```

