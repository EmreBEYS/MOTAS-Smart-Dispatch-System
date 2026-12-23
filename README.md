# 🚌 MOTAŞ Smart Dispatch System

A public transport web app for Malatya, Türkiye: route search, stop maps and departure times for passengers, and a
management panel for the people who keep that data up to date.

> ⚠️ This is a student/portfolio project. It is **not an official MOTAŞ application** and is not affiliated with
> MOTAŞ or Malatya Metropolitan Municipality. Check times on [motas.com.tr](https://motas.com.tr) before you travel.

![Home page](docs/screenshots/home.jpg)

**Türkçe özet:** Malatya için hat, durak, sefer saati ve yol tarifi sunan bir öğrenci projesi. 98 hat, 3.900'den fazla
durak ve 6.400'den fazla sefer saatiyle çalışır; operatör ve yönetici rolleri olan bir yönetim paneli içerir.
Kurulum için aşağıdaki "Installation" bölümündeki komutları sırayla çalıştırın. Yol haritası: [ROADMAP.md](ROADMAP.md)

---

# 🚀 Features

## For passengers

- **Route planner:** direct and transfer trips (up to two changes) with walking distances, departure times and a map; sort by
  arrival, number of changes or walking. Plan for now or for a later time, starting from a stop or your location
- **Line pages:** timetable by day type with the next trip highlighted, stops in order, and the route on a map
- **Stop map and nearby stops:** Leaflet + OpenStreetMap; the visitor's location is sent in the request body, never in a URL
- **Turkish-aware search:** `inonu` finds `İNÖNÜ`, with suggestions while typing
- **Requests:** complaints, suggestions and lost items, each with a reference number
- Announcements, current weather, and a layout that works on phones

| Route finder | Line details |
|---|---|
| ![Route finder](docs/screenshots/route-planner.jpg) | ![Line details](docs/screenshots/line-detail.jpg) |
| **Lines** | **Nearby stops** |
| ![Lines](docs/screenshots/lines.jpg) | ![Nearby stops](docs/screenshots/map.jpg) |

<p>
  <img src="docs/screenshots/mobile-home.jpg" width="240" alt="Home page on a phone">
  <img src="docs/screenshots/mobile-line.jpg" width="240" alt="Line details on a phone">
</p>

## For staff

- Dashboard with live counts and the longest-waiting requests
- Lines, trips, stops, vehicles, drivers, announcements, requests and lost items
- Picking a stop's position on the map, bulk coordinate upload (CSV/XLSX), Excel export
- A report of stops without coordinates and lines with missing data
- **Audit log:** who changed what and when; personal data is not written to it

| Dashboard | Audit log |
|---|---|
| ![Dashboard](docs/screenshots/admin-dashboard.jpg) | ![Audit log](docs/screenshots/audit-log.jpg) |

### Roles

| Role | Access |
|---|---|
| Kullanıcı (user) | Public site |
| Operatör (operator) | Lines, stops, trips, vehicles, drivers, announcements, requests |
| Yönetici (admin) | Everything above, plus user roles and the audit log |

---

# 🛠 Technologies

| Area | Used |
|---|---|
| Backend | Python, Flask, SQLAlchemy, Flask-Migrate, WTForms |
| Database | PostgreSQL |
| Frontend | Jinja templates, plain CSS and JavaScript, Leaflet |
| Optional | OpenAI API (explains a planned trip in plain language), Open-Meteo (weather) |
| Running | Gunicorn, Docker Compose |
| Tests | pytest on SQLite and PostgreSQL |

## How the route planner works

`rota_agi.py` loads directions, stop sequences, timetables and walking links into memory. `route_planner.py` runs
RAPTOR (Delling, Pajor and Werneck) on it: each round allows one more vehicle, so the earliest arrival is known for every number of changes. A change needs a four-minute margin and must save
at least eight minutes to be suggested. The tests compare its results with a separate Dijkstra implementation.

Security: hashed passwords, CSRF protection on every form, rate limits, validated uploads, and roles read from the
database on each request.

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
- `OPENAI_API_KEY` is optional. The model only explains a trip that the planner has already found; it never sees what the
  visitor typed, and an answer that mentions a line or time outside the plan is discarded.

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

```mermaid
flowchart LR
    V[Visitor] --> P[public]
    V --> A[auth]
    V --> I[api]
    S[Staff] --> D[admin]
    P --> H[services]
    I --> H
    D --> H
    A --> M[models]
    H --> M
    D --> L[audit log]
    M --> DB[(PostgreSQL)]
    L --> DB
```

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
  services/             route_planner, rota_agi, ai_assistant, export, ulasim, konum, hava, dosya, denetim
migrations/             Flask-Migrate (Alembic) versions
database/               data import and one-off maintenance scripts
templates/  static/     user interface
tests/
Dockerfile  docker-compose.yml
```

---

# 📌 Status

Known limits:

- Departure times come from the timetable at a line's first stop. Times at later stops are estimated from distance, because
  the source data has no arrival times. There is no live vehicle tracking.
- The planner allows at most two changes and 400 m between stops, so some remote villages have no result.
- Public holidays are not detected automatically.
- The Docker setup has not been tested yet.

Next steps, including live tracking and occupancy prediction, are in [ROADMAP.md](ROADMAP.md) (Turkish).

---

# 📚 Data and credits

- Line, stop and timetable data: public pages of [motas.com.tr](https://motas.com.tr). The MOTAŞ name, logo and video belong to their owners.
- Maps: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, drawn with [Leaflet](https://leafletjs.com)
- Weather: [Open-Meteo](https://open-meteo.com)

---

# 👨‍💻 Developer

**Yunus Emre KUL**, Computer Engineering Student · [github.com/EmreBEYS](https://github.com/EmreBEYS)

# 📄 License

The source code is released under the [MIT License](LICENSE). It does not cover the MOTAŞ data and brand material listed above.
