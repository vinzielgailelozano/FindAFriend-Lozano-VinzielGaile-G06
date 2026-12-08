# FindAFriend — Find New Friends and Connections Around Campus

IM2 project · **LOZANO, Vinziel Gaile S.** · Section G06

FindAFriend helps students — especially irregular, transferee, shiftee and exchange students — meet classmates,
study buddies and friends with similar interests, subjects and schedules, within their own school.
- **Project Development 1:** Account Feature (registration, login/logout, role-based dashboards, profile)
- **Project Development 2:– Core Feature (Vertical Slice)** Core feature, **Friend Connections** (find students, friend requests, friends list)
- **Project Development 3:** Hardening (validation, database constraints, safe saves, custom error pages, tests)
- **Project Development 4:** Deployment on Render + Supabase, final SRS/SDD

The system is made with Django (backend + templates) and uses Supabase (PostgreSQL) as the database.

## Live Demo

**Deployment link:** https://findafriend-g06.onrender.com

**GitHub repository:** https://github.com/vinzielgailelozano/FindAFriend-Lozano-VinzielGaile-G06

> The site is on Render's free plan, so it "sleeps" after 15 minutes without visitors. The first page can take about 50 seconds to load; after that it is fast.

### Test accounts (test passwords only)

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Student | `gailelozano` | `testuser1` |
| Student (2nd account, for testing friend requests) | `venicejuarez` | `testuser2` |

There are also sample students to search for and send requests to (password `StudentDemo@2026`): `teststudent1`, `teststudent2`, `mika.demo`, `carlo.demo`, `yuki.demo`, `leah.demo`, `paolo.demo`, `nina.demo`, and an extra admin `testadmin` (password `AdminDemo@2026`). They are created by `python manage.py seed_demo`.

## Features

### Project Development 1 – Account Feature
- Register, log in and log out
- Two roles: **Admin** and **Student**
- Each role has its own dashboard, and you can't open the other role's dashboard by typing the URL
- Profile page where you can edit your name, email, contact number, course, year level, status, interests, bio and profile photo

### Project Development 2 – Core Feature: Friend Connections
This is the main feature of the app. Students can look for other students and send them friend requests.

How it works:
1. Go to **Find Friends** and search by name or interest (example: "badminton"). You can also filter by course, year level and status.
2. Open a student's page and send a friend request. You can add a short message.
3. The other student sees it in **Friend Requests** and can accept or decline it.
4. While the request is still pending, the sender can edit the message or cancel it.
5. Once accepted, both students show up in each other's **My Friends** list. Friends can see each other's email and contact number. You can also unfriend someone.
6. The admin has a **Connections** page where they can see all requests and friendships and remove spam ones.

**CRUD in this feature:**
- Create – send a friend request
- Read – search students, view a student's page, view requests and friends
- Update – accept/decline a request, edit the request message
- Delete – cancel a request, unfriend, admin removes a connection

**Rules I added:**
- You can't send a request to yourself or to an admin
- You can't send another request if one is already pending (either way) or if you're already friends
- If someone declined you, you can send again later
- Max of 20 pending requests at a time so people can't spam
- Message is optional, up to 200 characters, and links are not allowed
- Only the person who received the request can accept/decline it, and only the sender can edit/cancel it
- Contact info is only shown to friends

**Database:**
I added a `FriendRequest` model with two foreign keys to the User model (`from_user` and `to_user`), a `message`, a `status` (Pending, Accepted or Declined) and the dates. An accepted request counts as a friendship.

## Branches
- `main` – stable version
- `develop` – where features get merged first
- `feature/find-students` – the Find Friends search and student page
- `feature/friend-requests` – friend requests, friends list and the admin Connections page
- `deploy/production-settings` – production settings for Render (gunicorn, WhiteNoise, hosts, HTTPS)
- `deploy/demo-data` – demo test accounts and sample data (`seed_demo`)
- `deploy/readme-and-srs` – this README update and the final SRS/SDD

Each feature branch was merged into `develop` with a pull request, then `develop` was merged into `main`.

## How to run the project

1. Clone the repo and go inside the folder
   ```
   git clone https://github.com/vinzielgailelozano/FindAFriend-Lozano-VinzielGaile-G06.git
   cd FindAFriend-Lozano-VinzielGaile-G06
   ```
2. Make a virtual environment and install the requirements
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Make a `.env` file (copy `.env.example`) and put your own Supabase or PostgreSQL details and a secret key. The `.env` file is not uploaded to GitHub.
4. Run the migrations and make an admin account
   ```
   python manage.py migrate
   python manage.py createsuperuser
   ```
5. Run the server
   ```
   python manage.py runserver
   ```
   Then open http://127.0.0.1:8000/ (on the school lab PC I use port 8080 instead: `python manage.py runserver 8080`)

## Running the tests

The tests are in `accounts/tests.py` (account feature) and `friends/tests.py` (Friend Connections + PD3 hardening).
Make sure the virtual environment is active and your `.env` is set up, then run:

```
python manage.py test
```

Django makes a temporary test database (`test_postgres`) on the same PostgreSQL/Supabase server, runs every test, then deletes it, so your real data is not touched. All 48 tests should end with `OK`.

To run only one app's tests:
```
python manage.py test friends
python manage.py test accounts
```

If a test run was stopped halfway and Django asks to delete an old test database, type `yes`, or run `python manage.py test --noinput`.

## Project Development 3 – Hardening

No new features, only making the existing ones hard to break:
- **Custom error pages** – `404.html`, `500.html`, `403.html`, `403_csrf.html` and `400.html`. With `DEBUG=False` in `.env`, users never see a Django traceback.
- **Invalid URLs and IDs** – every view uses `get_object_or_404`, so a wrong ID shows the 404 page instead of crashing.
- **Access control in the views** – `@role_required` (built on `@login_required`) on every friends view, and records are always looked up together with the logged-in user, so changing the ID in the URL can't open someone else's request.
- **POST only for changes** – send, accept, decline, edit, cancel, unfriend and remove only change data on POST with a CSRF token. Cancel, unfriend and remove show a confirmation page first.
- **Database rules** – a student can't send a request to themself, there's one request per pair, the status must be Pending/Accepted/Declined, and messages can't contain links (checked in the form, the service and the model).
- **Safe saves** – multi-step changes run inside `transaction.atomic()` and lock the row (`select_for_update`), so double clicks or two tabs can't answer the same request twice. Pages redirect after every POST, and buttons are disabled after the first click.
- **Settings** – secrets and `DEBUG` come from `.env`, plus extra security headers.

To see the custom error pages locally, set `DEBUG=False` in `.env` and run `python manage.py runserver 8080 --insecure` (the `--insecure` flag lets Django still serve the CSS while DEBUG is off).

**Port note:** on the school lab PCs port 8000 is blocked, so use `python manage.py runserver 8080`.

## Project Development 4 – Deployment

The app is deployed on **Render** (free web service) and uses the same **Supabase PostgreSQL** database. Render deploys the `main` branch automatically every time something is merged into it.

### What I changed for production
- `requirements.txt` – added **gunicorn** (production web server) and **whitenoise** (serves the CSS when `DEBUG=False`).
- `config/settings.py`
  - `DEBUG`, `SECRET_KEY` and the database settings come from environment variables (never from the code).
  - Render's address (`RENDER_EXTERNAL_HOSTNAME`) is added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` automatically.
  - WhiteNoise middleware and compressed static files, `SECURE_PROXY_SSL_HEADER` for HTTPS behind Render's proxy, and secure cookies + HSTS when `SECURE_COOKIES=True`.
- `build.sh` – Render's build script: install packages, `collectstatic`, `migrate`, `seed_demo`.
- `.python-version` – Python 3.12.
- `/health/` – a small page that checks the database and returns `{"status": "ok"}` (for uptime checks).
- `accounts/management/commands/seed_demo.py` – creates the demo accounts and sample friend requests. It is safe to run many times.

### Deployment steps I followed
1. Made the changes above on `deploy/production-settings` and `deploy/demo-data` (both from `develop`), opened a pull request for each into `develop`, then merged `develop` into `main`.
2. Checked that the Supabase project was active (not paused) and got the **Session pooler** connection details from **Connect**.
3. Signed in to **render.com** with GitHub → **New** → **Web Service** → **Public Git Repository** → pasted this repo's URL.
4. Filled in the settings:
   - Language: **Python 3**, Branch: **main**, Region: **Singapore**, Instance type: **Free**
   - Build Command: `bash build.sh`
   - Start Command: `gunicorn config.wsgi:application`
5. Added the environment variables on Render (values are only saved on Render, not in GitHub):

   | Key | Value |
   |---|---|
   | `SECRET_KEY` | a new long random string |
   | `DEBUG` | `False` |
   | `DB_NAME` | `postgres` |
   | `DB_USER` | Supabase session pooler user |
   | `DB_PASSWORD` | Supabase database password |
   | `DB_HOST` | Supabase session pooler host |
   | `DB_PORT` | `5432` |
   | `DB_SSLMODE` | `require` |
   | `SECURE_COOKIES` | `True` |
   | `PYTHON_VERSION` | `3.12.8` |

6. Clicked **Deploy Web Service** and waited for **"Your service is live"**. The build ran `collectstatic`, applied all migrations and created the demo data.
7. Tested the live site in an Incognito window: CSS loads, log in/out with each role, the full friend request flow, the custom 404 page (`/nope/`) and `/health/`.

## Pages
- `/accounts/register/` – register
- `/accounts/login/` – log in
- `/dashboard/` – goes to your dashboard depending on your role
- `/accounts/profile/` – your profile
- `/friends/students/` – Find Friends (students only)
- `/friends/requests/` – Friend Requests (students only)
- `/friends/` – My Friends (students only)
- `/friends/connections/` – all connections (admin only)
- `/health/` – health check

## Next plans
- Messaging between friends
- Activity/study groups
- Notifications
- Blocking and reporting students

- PD3 hardening report: docs/FindAFriend-Lozano-VinzielGaile-G06-PD3.pdf
- Final SRS/SDD: docs/FindAFriend-Lozano-VinzielGaile-G06-SRS.pdf
