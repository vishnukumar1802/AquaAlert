# AquaAlert – Community-Based Disease Monitoring and Alert System

AquaAlert helps a district health department find possible water-borne disease outbreaks (diarrhoea,
cholera, typhoid, jaundice) in villages **within a day of the first reports**, and points health officers
to the drinking-water source most likely behind them.

Village health workers report cases **by voice in English, Tamil or Tanglish**. The system checks each report,
looks for unusual increases and for clusters around one tank, borewell or hand pump, and raises an alert
with an AI-written summary. The health officer approves it, a water tester records a lab test checked
against **IS 10500:2012**, and an English and Tamil advisory goes back to the village.

> **Important:** AquaAlert does not diagnose disease or prove that water is contaminated. It shows a
> *possible association* that officials must investigate and confirm with a lab test.
> The villages (Thondamuthur block, Coimbatore district, Tamil Nadu) are real; all patients, cases and
> test results are **simulated** and marked as sample data in the app.

College major project · Python + Django · 100% free tools · works offline with a local AI model.

📘 **Full step-by-step guide:** [docs/GUIDE.md](docs/GUIDE.md) – installation, running, using every role,
voice input, AI setup, commands, tests and troubleshooting.

---

## Quick start (3 steps)

You need **Python 3.10+** (3.12 or newer recommended) and **Chrome or Edge**.

```bash
git clone https://github.com/vishnukumar1802/AquaAlert.git
cd AquaAlert
python install.py      # one-time setup: venv, packages, .env, database, demo data
python run.py          # starts the server and opens http://127.0.0.1:8000
```

On Windows you can also double-click **`install.bat`** once and then **`run.bat`**.
On macOS/Linux use `python3` instead of `python`.

Log in with any demo account – the password for all of them is **`demo1234`**:

| Username | Role |
|---|---|
| `admin` | Admin – villages, users, demo tools, activity log |
| `worker1` | Health Worker – Madampatti (`worker2` Thondamuthur, `worker3` Alandurai) |
| `officer1` | Health Officer (Block Medical Officer) |
| `tester1` | Water Testing Officer |

---

## Features

| Module | What it does |
|---|---|
| Login and roles | One login page, 4 roles, each with its own dashboard and menu |
| Villages and water sources | Tanks, borewells, hand pumps and open wells with ID, households served and GPS position |
| **Voice case reporting** | Speak in English, Tamil or Tanglish; AI fills age, gender, symptoms, onset date and water sources |
| Automatic verification | Clean reports are verified at once; duplicates and odd entries go to the officer's review queue |
| **Outbreak detection** | Fixed threshold, z-score against past weeks, water-source share, attack rate, severity, no duplicate alerts |
| Alerts with AI summary | Plain-language summary and recommended steps; officer approves or dismisses |
| Investigation tracking | Tester auto-assigned; Pending → Started → Sample collected → Result received → Action completed |
| Water quality testing | pH, turbidity, TDS, chlorine, nitrate, coliform, E. coli checked against IS 10500 |
| Bilingual advisory | AI drafts the advisory in English and Tamil; shown to the village after officer approval |
| Dashboards | Stat cards, weekly trend chart, cases per source, risk table, Leaflet map |
| Audit log | Every action by people and by the system is recorded |

## Tech stack

| Part | Tool |
|---|---|
| Backend | Python, Django, SQLite |
| Frontend | Django templates, Bootstrap 5, Bootstrap Icons, Chart.js, Leaflet + OpenStreetMap |
| Voice to text | Browser Web Speech API (`en-IN`, `ta-IN`) in Chrome / Edge |
| AI (optional) | **Ollama** with `llama3.2:3b` (offline) or **Google Gemini** free tier |
| Fallback | Built-in Tamil/Tanglish/English rules – every feature works with no AI installed |

## Common commands

Run these inside the project folder with the virtual environment active
(`.\venv\Scripts\Activate.ps1` on Windows, `source venv/bin/activate` on macOS/Linux).

| Command | What it does |
|---|---|
| `python run.py` | Start AquaAlert and open the browser (`python run.py 8080` for another port) |
| `python manage.py test` | Run the 23 automated tests |
| `python manage.py seed_demo --reset` | Delete everything and load fresh demo data |
| `python manage.py seed_demo --reset --with-outbreak` | Fresh demo data plus the Madampatti outbreak |
| `python manage.py check_alerts` | Run outbreak detection for every village |
| `python manage.py createsuperuser` | Create your own admin account |

## Project structure

```
AquaAlert/
├── install.py, run.py           one-time setup and start (any operating system)
├── install.bat, run.bat         double-click versions for Windows
├── manage.py, requirements.txt, .env.example
├── aquaalert/                   Django settings and URLs
├── accounts/                    roles (Profile), login redirect, role_required decorator
├── surveillance/
│   ├── models.py                Village, WaterSource, Symptom, CaseReport, Alert, Investigation, WaterTest, ActivityLog
│   ├── engine.py                outbreak detection + automatic report checks
│   ├── ai.py                    Ollama / Gemini calls, Tamil/Tanglish rule-based fallback
│   ├── water_standards.py       IS 10500:2012 checks
│   ├── demo.py                  simulated demo data (Thondamuthur block)
│   ├── views.py, forms.py, urls.py
│   ├── management/commands/     seed_demo, check_alerts
│   └── tests/                   automated tests
├── templates/                   HTML pages
├── static/css/                  "Aqua clean" theme
└── docs/GUIDE.md                full installation and user guide
```

## License and use

Built as a college major project for learning and demonstration. Not a certified medical or
public-health system. Change all demo passwords and set `DEBUG=False` before any real use.
