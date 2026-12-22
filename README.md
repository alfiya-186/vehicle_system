# Vehicle Inventory & Booking REST API

A Django REST Framework backend for managing a vehicle fleet and handling customer bookings with date validation, overlap protection, automatic pricing, and atomic availability updates.

## Tech Stack

- **Python** 3.12+ (tested locally on 3.14.3)
- **Django** 5.2 LTS
- **Django REST Framework** 3.18
- **django-filter** 26.2
- **SQLite** for local development, **PostgreSQL** (`psycopg` + `dj-database-url`) for deployment
- **python-dotenv** for environment variable configuration
- **Gunicorn** and **WhiteNoise** for production serving on Render

## Project Structure

```text
vehicle_system/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── vehicle_system/
│   ├── settings.py      # Env-driven config, SQLite/PostgreSQL switch, DRF & WhiteNoise
│   ├── urls.py          # Mounts /admin/ and /api/
│   ├── wsgi.py
│   └── asgi.py
└── inventory/
    ├── admin.py         # Django Admin configuration for Vehicle and Booking
    ├── filters.py       # django-filter FilterSet (brand, fuel_type, is_available)
    ├── models.py        # Vehicle and Booking models, phone validator, DB constraint
    ├── serializers.py   # Input validation, overlap checks, atomic booking creation
    ├── tests.py         # Automated API and model tests
    ├── urls.py          # DRF DefaultRouter for vehicles and bookings
    └── views.py         # VehicleViewSet and BookingViewSet
```

## Local Setup & Installation

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd vehicle_system
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Generate a strong `SECRET_KEY` and paste it into `.env`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Keep `DEBUG=True` and leave `DATABASE_URL=` empty to use local SQLite (`db.sqlite3`).

### 5. Run migrations

```bash
python manage.py migrate
```

*(Optional)* Create a superuser to inspect records in Django Admin (`/admin/`):

```bash
python manage.py createsuperuser
```

### 6. Start the development server

```bash
python manage.py runserver
```

- API root (DRF Browsable API): `http://127.0.0.1:8000/api/`
- Django Admin: `http://127.0.0.1:8000/admin/`

## API Endpoints

### Vehicles

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/vehicles/` | List all vehicles (supports filtering) |
| `POST` | `/api/vehicles/` | Add a new vehicle |
| `GET` | `/api/vehicles/<id>/` | Retrieve a vehicle's details |
| `PUT` | `/api/vehicles/<id>/` | Update a vehicle |
| `PATCH` | `/api/vehicles/<id>/` | Partially update a vehicle |
| `DELETE` | `/api/vehicles/<id>/` | Delete a vehicle |

#### Filtering Vehicles

Query parameters powered by `django-filter`:

- `?brand=Toyota` (case-insensitive exact match)
- `?fuel_type=Electric` (`Petrol`, `Diesel`, `Electric`, or `Hybrid`)
- `?is_available=true` (`true` or `false`)

Filters can be combined, for example: `/api/vehicles/?brand=Toyota&is_available=true`.

### Bookings

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/bookings/` | List all bookings |
| `POST` | `/api/bookings/` | Create a new booking |
| `GET` | `/api/bookings/<id>/` | Retrieve booking details |

Update (`PUT`/`PATCH`) and delete (`DELETE`) are intentionally disabled on `/api/bookings/<id>/` and return `405 Method Not Allowed`.

## Example Requests & Responses

### Create a Vehicle (`POST /api/vehicles/`)

**Request:**
```json
{
  "name": "Camry",
  "brand": "Toyota",
  "year": 2024,
  "price_per_day": "60.00",
  "fuel_type": "Hybrid",
  "is_available": true
}
```

**Response (`201 Created`):**
```json
{
  "id": 1,
  "name": "Camry",
  "brand": "Toyota",
  "year": 2024,
  "price_per_day": "60.00",
  "fuel_type": "Hybrid",
  "is_available": true
}
```

### Create a Booking (`POST /api/bookings/`)

**Request:**
```json
{
  "vehicle": 1,
  "customer_name": "Aarav Sharma",
  "customer_phone": "9876543210",
  "start_date": "2026-12-25",
  "end_date": "2026-12-28"
}
```

**Response (`201 Created`):**
```json
{
  "id": 1,
  "vehicle": 1,
  "vehicle_name": "Camry",
  "customer_name": "Aarav Sharma",
  "customer_phone": "9876543210",
  "start_date": "2026-12-25",
  "end_date": "2026-12-28",
  "total_amount": "180.00"
}
```

## Booking Rules & Availability Behavior

1. **Text & phone validation:**
   - Vehicle `name`, `brand`, and booking `customer_name` must be non-blank and contain letters only (no numbers; spaces and `. & ' -` are allowed).
   - `customer_phone` must contain exactly 10 ASCII digits (`0–9`).
2. **Date validation:**
   - `start_date` cannot be in the past.
   - `end_date` must be strictly after `start_date`. This is enforced in both serializer validation and a database `CheckConstraint` (`booking_end_date_after_start_date`).
3. **Automatic pricing:** `total_amount = (end_date - start_date).days * vehicle.price_per_day`. It is marked `editable=False` on the model and read-only on the serializer, so client-submitted values are ignored and cannot manipulate the price. The stored total is a snapshot of the price at booking time and does not change if `price_per_day` is edited later.
4. **Relationship between `is_available` and overlapping booking dates:**
   - As required by the assignment, creating a booking immediately sets `vehicle.is_available = False`.
   - Before saving a booking, the API checks **both** date overlaps and `is_available`:
     - **Overlap check runs first**, treating each booking as a half-open interval `[start_date, end_date)` (`existing.start_date < new_end_date` and `existing.end_date > new_start_date`). This matches the day-count pricing formula, so back-to-back handoffs (e.g., Dec 25–28 followed by Dec 28–30) do not conflict if the vehicle is marked available again.
     - **Availability check runs second:** if there is no date overlap but `is_available` is `False`, the booking is rejected with `"This vehicle is currently unavailable for booking."`
   - Because overlap validation runs independently of the boolean flag, manually setting `is_available = True` (via `PUT /api/vehicles/<id>/` or Django Admin) still cannot cause double-booked dates.
5. **Transactions & concurrency:** Booking creation runs inside `transaction.atomic()` with `Vehicle.objects.select_for_update()`. On PostgreSQL, this locks the vehicle row until the transaction commits, preventing race conditions between concurrent booking requests. On SQLite, `select_for_update()` is a no-op while `transaction.atomic()` still guarantees that creating the booking and updating `is_available` succeed or roll back together.

## Running Tests

Run the automated test suite:

```bash
python manage.py test -v 2
```

Tests cover:
- Vehicle creation, listing, retrieval, updating, and deletion
- Vehicle validation (blank/numeric-only name or brand, missing or invalid year, non-numeric or negative price, invalid fuel type)
- Filtering by `brand` (case-insensitive), `fuel_type`, and `is_available`
- Successful booking and automatic `total_amount` calculation
- Protection against client-supplied `total_amount`
- Invalid customer names (blank, digits-only, alphanumeric) and invalid phone numbers (short, long, non-digit)
- Past `start_date`, `end_date < start_date`, and `end_date == start_date`
- Overlapping booking rejection (exact match, start overlap, end overlap, contained range)
- Back-to-back non-overlapping booking when available
- Rejecting bookings on unavailable vehicles
- Automatic `vehicle.is_available = False` update after booking
- `405 Method Not Allowed` for booking `PUT`/`DELETE`
- Database `CheckConstraint` and historical `total_amount` snapshot behavior

## How to Test APIs Manually (Postman or DRF Browsable API)

1. Start the server with `python manage.py runserver`.
2. **Vehicles:**
   - `POST /api/vehicles/` to create 2–3 vehicles (e.g. a Toyota Hybrid, a Tesla Electric, and a Ford Diesel).
   - `GET /api/vehicles/` to verify the list.
   - `GET /api/vehicles/?brand=Toyota`, `?fuel_type=Electric`, and `?is_available=true` to test filtering.
   - `PUT /api/vehicles/<id>/` to update price or availability.
3. **Bookings & Validations:**
   - `POST /api/bookings/` with valid future dates and a 10-digit phone number (try including `"total_amount": "1.00"` to verify the server ignores it and computes the true amount).
   - `GET /api/vehicles/<id>/` to confirm `is_available` changed to `false`.
   - `POST /api/bookings/` with the same vehicle and overlapping dates to confirm `400 Bad Request`.
   - `POST /api/bookings/` with a 9-digit phone number, past `start_date`, or `end_date <= start_date` to confirm clear validation errors.
   - `GET /api/bookings/` and `GET /api/bookings/<id>/` to inspect stored bookings.
4. **Cleanup:** `DELETE /api/vehicles/<id>/` on a test vehicle to confirm `204 No Content`.

## PostgreSQL Configuration & Deployment on Render

This project switches to PostgreSQL automatically when the `DATABASE_URL` environment variable is set.

### Render Setup

1. Create a **PostgreSQL** database on Render and copy its **Internal Database URL**.
2. Create a **Web Service** connected to your GitHub repository with:
   - **Runtime:** Python
   - **Build Command:**
     ```bash
     pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
     ```
   - **Start Command:**
     ```bash
     gunicorn vehicle_system.wsgi:application
     ```
3. Add the following environment variables in Render:
   - `SECRET_KEY` — a strong random value (do not reuse local keys)
   - `DEBUG` — `False`
   - `DATABASE_URL` — your Render PostgreSQL Internal Database URL
   - `ALLOWED_HOSTS` — your Render service domain (note: `RENDER_EXTERNAL_HOSTNAME` is also added automatically)
   - `TIME_ZONE` — optional (defaults to `UTC`)

When `DEBUG=False`, Django refuses to start if `SECRET_KEY` is missing, and WhiteNoise serves static assets for the DRF Browsable API and Django Admin.

## Demo & Live Links

- **Live API URL:** https://vehicle-system-api-dmjp.onrender.com/
- **Screen Recording (2–5 min):** https://drive.google.com/file/d/1H16mCILxwCHon7b_gMZjN0znga1fe8Rz/view?usp=drive_link
