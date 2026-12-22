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
- Complaint Management

---

# 🛠 Technologies

- Python
- Flask
- HTML5
- CSS3
- JavaScript
- PostgreSQL
- SQLAlchemy
- Bootstrap
- OpenAI API

---

# ⚙️ Installation

```bash
# 1) Clone and create a virtual environment
git clone https://github.com/EmreBEYS/MOTAS-Smart-Dispatch-System.git
cd MOTAS-Smart-Dispatch-System
python -m venv venv
venv\Scripts\activate          # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt

# 2) Create the database and schema (PostgreSQL)
createdb motas
psql -d motas -f database/schema.sql

# 3) Configure environment variables
cp .env.example ai.env          # then edit ai.env (SECRET_KEY, DATABASE_URL, OPENAI_API_KEY)
python -c "import secrets; print(secrets.token_hex(32))"   # use as SECRET_KEY

# 4) Run
python app.py                   # http://127.0.0.1:5001
```

- `SECRET_KEY` is **required**; the app refuses to start without it.
- For local `http` development set `SESSION_COOKIE_SECURE=false` in `ai.env`.
- To create an admin: register via `/register`, then run  
  `UPDATE users SET role_id = 1 WHERE email = 'you@example.com';`
- Upgrading an older database with plain-text passwords:  
  `python database/migrate_password_hash.py` (then re-run with `--drop-plain`).
- Upgrading an older database for maps (Phase 3): `psql -d motas -f database/migrate_faz3.sql`
- Import stop coordinates and route shapes:  
  `python database/motas_verisi_indir.py`, then `python database/konum_ice_aktar.py` (dry run) and again with `--uygula` to save.  
  A CSV/XLSX with `durak_kodu, latitude, longitude` also works, from the command line or Admin → Konum Raporu.
- Tests: `pip install -r requirements-dev.txt && pytest`

---

# 📁 Project Structure

```
BusWebSite/
│
├── database/
├── docs/
│   └── screenshots/
├── exports/
├── static/
├── templates/
├── app.py
├── config.py
├── requirements.txt
└── README.md
```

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

# ⚙️ Installation

Clone the repository

```bash
git clone git@github.com:EmreBEYS/MOTAS-Smart-Dispatch-System.git
```

Install dependencies

```bash
pip install -r requirements.txt
```

Create an environment file

```
ai.env
```

Example

```env
SECRET_KEY=your_secret_key

DATABASE_URL=postgresql://username:password@localhost:5432/busweb

OPENAI_API_KEY=your_openai_api_key
```

Run

```bash
python app.py
```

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
