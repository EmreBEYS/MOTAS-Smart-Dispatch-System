# 🚌 MOTAŞ Smart Dispatch System

A modern public transportation management system developed for **Malatya Metropolitan Municipality Transportation Services (MOTAŞ)**.

This project was developed to digitalize urban transportation management by providing passenger services, route management, stop management, AI-assisted route planning, and an administrative control panel.

> ⚠️ This project is an academic/personal portfolio project and is **not an official MOTAŞ application**.

---

# 🚀 Features

## Passenger Side

- 🏠 Modern responsive homepage
- 🤖 AI-assisted route recommendation
- 🚌 Bus route information
- 🚏 Bus stop information
- 🔍 Search system
- 🗺️ Stop map, route maps and nearby stops (Leaflet + OpenStreetMap)
- 📢 Announcement system
- 🔑 User registration & login
- 📱 Mobile-friendly interface

---

## Administration Panel

- Dashboard
- Route Management
- Stop Management
- Bus Management
- Driver Management
- Trip Scheduling
- Announcement Management
- User Management
- Complaint and lost-item management
- Roles and audit log

---

# 🛠 Technologies

- Python
- Flask
- HTML5
- CSS3
- JavaScript
- PostgreSQL
- SQLAlchemy, Flask-Migrate
- Docker
- Leaflet + OpenStreetMap
- OpenAI API

---

# ⚙️ Installation

## Local

```bash
git clone https://github.com/EmreBEYS/MOTAS-Smart-Dispatch-System.git
cd MOTAS-Smart-Dispatch-System
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

createdb motas
cp .env.example ai.env               # then edit SECRET_KEY and DATABASE_URL
python -c "import secrets; print(secrets.token_hex(32))"   # value for SECRET_KEY

flask --app app db upgrade           # creates or upgrades the schema
flask --app app ornek-veri           # optional: small sample data set
python app.py                        # http://127.0.0.1:5001
```

- For local `http`, keep `SESSION_COOKIE_SECURE=false` in `ai.env`. In production leave it out;
  the app then refuses to start with the sample `SECRET_KEY`.
- First administrator: sign up at `/register`, then `flask --app app rol-ver you@example.com admin`.
  Other roles can be changed from the admin panel.
- `OPENAI_API_KEY` is optional; it only adds transfer suggestions when no direct route exists.

## Docker

Create a `.env` file next to `docker-compose.yml` with `SECRET_KEY` and `POSTGRES_PASSWORD`, then:

```bash
docker compose up --build            # http://localhost:8000
```

Migrations run on start. Uploaded files and the database are kept in named volumes.

## Upgrading an older database

Take a backup first (`pg_dump`). If passwords were stored as plain text, run
`python database/migrate_password_hash.py`. Then `flask --app app db upgrade`; existing tables and rows are kept.

## Stop coordinates and route shapes

`python database/motas_verisi_indir.py`, then `python database/konum_ice_aktar.py` (dry run) and again with
`--uygula` to save. A CSV/XLSX with `durak_kodu, latitude, longitude` also works, from the command line or
Admin → Konum raporu.

## Tests

```bash
pip install -r requirements-dev.txt
pytest                                                          # in-memory SQLite
TEST_DATABASE_URL=postgresql://localhost/motas_test pytest      # same tests on PostgreSQL
```

---

# 📁 Project Structure

```
app.py                  entry point (python app.py, flask, gunicorn app:app)
config.py               settings from environment variables
motas_app/
  __init__.py           create_app() application factory
  models.py             SQLAlchemy models
  forms.py              WTForms validation
  yetki.py              session and role checks
  hatalar.py            central error pages
  blueprints/           public, auth, api, admin/
  services/             route_planner, ai_assistant, export, ulasim, konum, dosya, denetim
migrations/             Flask-Migrate (Alembic) versions
database/               data import and one-off maintenance scripts
templates/  static/     user interface
tests/
Dockerfile  docker-compose.yml
```

## Roles

| Role | Access |
|---|---|
| Kullanıcı (user) | Public site |
| Operatör (operator) | Lines, stops, trips, vehicles, drivers, announcements, requests |
| Yönetici (admin) | Everything above, plus user roles and the audit log |

---

# 📸 Screenshots

## Homepage

![Homepage](docs/screenshots/home.PNG)

---

## Homepage Services

![Services](docs/screenshots/home2.JPG)

---

## Login Page

![Login](docs/screenshots/login.JPG)

---

## Register Page

![Register](docs/screenshots/register.JPG)

---

## Bus Routes

![Routes](docs/screenshots/station.JPG)

---

## Bus Stop Details

![Bus Stop](docs/screenshots/stationdetails.JPG)

---

## Admin Dashboard

![Admin](docs/screenshots/admin.JPG)

---

## Footer

![Footer](docs/screenshots/footee.PNG)

---

# 📌 Future Improvements

- Live vehicle tracking
- Passenger density prediction
- Traffic analysis
- Real-time notifications
- Mobile application
- GIS integration
- AI-supported dispatch optimization

---

# 👨‍💻 Developer

**Yunus Emre KUL**

Computer Engineering Student

GitHub

https://github.com/EmreBEYS

---

# 📄 License

This repository is published for educational and portfolio purposes.
