# Rental Property Management

A Django web app where owners list properties and approve rental requests, tenants browse and apply to rent, and an admin oversees everything. Amounts are in rupees (₹).

## Setup and run

1. Create and activate a virtual environment:
   - macOS/Linux: `python3 -m venv venv && source venv/bin/activate`
   - Windows: `python -m venv venv` then `venv\Scripts\activate`
2. Install requirements: `pip install -r requirements.txt`
3. Start the server: `python manage.py runserver`
4. Open http://127.0.0.1:8000/

`db.sqlite3` is included, already migrated and seeded.

## Demo accounts (from `python manage.py seed_data`)

| Role   | Username | Password     |
|--------|----------|--------------|
| Admin  | admin    | admin12345   |
| Owner  | owner1   | owner12345   |
| Owner  | owner2   | owner12345   |
| Tenant | tenant1  | tenant12345  |
| Tenant | tenant2  | tenant12345  |

`seed_data` is safe to re-run. It creates 7 properties (3 for owner1, 4 for owner2), one approved lease expiring in about 15 days (shows the alert banner) and one pending request. Change the passwords before real use.

## Roles

- **Admin**: `is_staff`. Can do everything.
- **Owner**: member of the `Owner` group (created by a migration). Manages only their own properties and the requests for them.
- **Tenant**: everyone else. Signups are always tenants. To make someone an owner, add them to the `Owner` group in `/admin/`.

## Key features

- Login, logout (POST) and signup; custom 403 page; Bootstrap 5 via CDN plus `static/css/style.css`
- Dashboard with total, available and rented counts
- Property search (`?q=` on title or city) with type and status filters
- Owners and admin create, edit and delete properties; delete is confirmed by POST
- An owner cannot delete a property with an active approved lease; admin can
- Tenants send requests (start date, tenure in months) for Available properties only; edit or delete while Pending
- Owners approve or reject requests for their own properties; approving sets `end_date` (start date plus tenure) and marks the property Rented
- `refresh_leases()` marks finished leases Expired and frees the property; it runs on page views
- "Lease expiring soon" banner (leases ending within 30 days) for the tenant, the property owner and admin
- Cost per request: total outgoing = rent × tenure + deposit; net after refund = total outgoing − deposit (rent 1000, 6 months, deposit 2000 gives 8000 and 6000)

## Tests

`python manage.py test`

## Deployment note

`STATIC_ROOT` is set in `settings.py`. When deploying, run `python manage.py collectstatic` and set `SECRET_KEY` and `DEBUG` environment variables.
