# AquaAlert – Installation and User Guide

This guide takes you from an empty computer to a full AquaAlert demo. Follow the parts in order the
first time; after that you only need [Part 3 – Running AquaAlert](#part-3--running-aquaalert).

**Contents**

1. [What you need](#part-1--what-you-need)
2. [Installing AquaAlert](#part-2--installing-aquaalert)
3. [Running AquaAlert](#part-3--running-aquaalert)
4. [Logging in](#part-4--logging-in)
5. [Using AquaAlert, role by role](#part-5--using-aquaalert-role-by-role)
6. [Voice reporting in English, Tamil and Tanglish](#part-6--voice-reporting-in-english-tamil-and-tanglish)
7. [Turning on the AI model (optional)](#part-7--turning-on-the-ai-model-optional)
8. [Full demo script (about 7 minutes)](#part-8--full-demo-script-about-7-minutes)
9. [All commands](#part-9--all-commands)
10. [Settings (.env)](#part-10--settings-env)
11. [Running the tests](#part-11--running-the-tests)
12. [Troubleshooting](#part-12--troubleshooting)

---

## Part 1 – What you need

| Item | Why | Where to get it |
|---|---|---|
| **Python 3.10 or newer** (3.12+ recommended) | Runs the application | https://www.python.org/downloads/ |
| **Google Chrome or Microsoft Edge** | Voice input works only in these browsers | Already installed on most computers |
| **Internet in the browser** | Bootstrap, charts and the map load from the internet | – |
| **Git** (optional) | To clone the project; you can also download a ZIP | https://git-scm.com/downloads |
| **Ollama** (optional) | Free offline AI model; 8 GB RAM recommended | https://ollama.com |

### Installing Python on Windows

1. Download the latest Python installer from python.org.
2. On the first screen, **tick "Add python.exe to PATH"**, then click *Install Now*.
3. Open a new PowerShell window and check:

   ```powershell
   python --version
   ```

   You should see `Python 3.x.x`. If Windows opens the Microsoft Store instead, use `py --version`
   and write `py` wherever this guide says `python`.

### macOS / Linux

Python 3 is usually installed. Check with `python3 --version`, and write `python3` wherever this guide
says `python`. On Ubuntu you may also need `sudo apt install python3-venv`.

---

## Part 2 – Installing AquaAlert

### Step 1 – Get the project

**Option A – with Git:**

```bash
git clone https://github.com/vishnukumar1802/AquaAlert.git
cd AquaAlert
```

**Option B – without Git:** on the GitHub page click **Code → Download ZIP**, extract it, and open a
terminal in the extracted `AquaAlert` folder. (On Windows: open the folder in File Explorer, click the
address bar, type `powershell` and press Enter.)

### Step 2 – Run the installer (once)

```bash
python install.py
```

Or on Windows, double-click **`install.bat`**.

The installer does five things and prints each one:

| Step | What happens |
|---|---|
| 1/5 | Creates a virtual environment in the `venv` folder |
| 2/5 | Installs Django, python-dotenv and requests |
| 3/5 | Creates your `.env` settings file with a new random secret key |
| 4/5 | Creates the SQLite database (`db.sqlite3`) |
| 5/5 | Loads the demo villages, water sources, users and 8 weeks of normal case history |

When you see **"Setup complete"**, installation is done. Running it again is safe: it keeps your `.env`
and existing data.

### Manual installation (if you prefer to type each step)

| # | Windows (PowerShell) | macOS / Linux | What it does |
|---|---|---|---|
| 1 | `python -m venv venv` | `python3 -m venv venv` | Create the virtual environment |
| 2 | `.\venv\Scripts\Activate.ps1` | `source venv/bin/activate` | Activate it (your prompt shows `(venv)`) |
| 3 | `pip install -r requirements.txt` | same | Install packages |
| 4 | `copy .env.example .env` | `cp .env.example .env` | Create the settings file, then put a long random value in `DJANGO_SECRET_KEY` |
| 5 | `python manage.py migrate` | same | Create the database |
| 6 | `python manage.py seed_demo` | same | Load demo data |

If PowerShell refuses step 2 with "running scripts is disabled", run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

---

## Part 3 – Running AquaAlert

```bash
python run.py
```

Or on Windows, double-click **`run.bat`**.

The browser opens **http://127.0.0.1:8000** after a couple of seconds. Keep the terminal window open while
you use the app; **press Ctrl+C in it to stop** the server.

| Need | Command |
|---|---|
| Use another port (8000 is busy) | `python run.py 8080` |
| Start it the Django way (venv active) | `python manage.py runserver` |

---

## Part 4 – Logging in

The password for every demo account is **`demo1234`**. Each role lands on its own dashboard.

| Username | Name in the app | Role | Lands on |
|---|---|---|---|
| `admin` | District Admin (Coimbatore) | Admin | Admin panel |
| `worker1` | Kavitha | Health Worker – **Madampatti** | Worker dashboard |
| `worker2` | Selvi | Health Worker – Thondamuthur | Worker dashboard |
| `worker3` | Ramesh | Health Worker – Alandurai | Worker dashboard |
| `officer1` | Dr. Arun | Health Officer (Block Medical Officer) | Officer dashboard |
| `tester1` | Priya | Water Testing Officer | Tester dashboard |

To switch user, click **Log out** at the top right and log in again. Two roles in two browsers (for example
Chrome and Edge, or a normal and a private window) is handy during a demo.

### Demo villages and water sources

All in Thondamuthur block, Coimbatore district, Tamil Nadu:

| Village | Source code | Source | Households |
|---|---|---|---|
| Madampatti | MDP-W01 | Panchayat Overhead Tank (OHT) | 180 |
| Madampatti | MDP-W02 | Government School Borewell | 120 |
| Madampatti | MDP-W03 | Vinayagar Kovil Street Hand Pump | 60 |
| Thondamuthur | TDM-W01 | Siruvani Drinking Water Supply | 300 |
| Thondamuthur | TDM-W02 | Bus Stand Borewell | 150 |
| Alandurai | ALD-W01 | Noyyal Riverside Open Well | 90 |
| Alandurai | ALD-W02 | Mariamman Kovil Hand Pump | 70 |

---

## Part 5 – Using AquaAlert, role by role

### 5.1 Health Worker (`worker1`)

The health worker reports cases for **their own village only**.

**Report a case**

1. Click **New case** in the sidebar.
2. Choose the speech language: **English** if you mostly speak English, **Tamil** if you mostly speak Tamil
   (Tanglish works with either – see Part 6).
3. Press the **mic** button, allow microphone access the first time, and describe the case.
4. Press **Fill form**. The fields the AI filled are highlighted, and a badge shows whether the
   *AI model* or the *built-in rules* did it.
5. Check every field and correct anything wrong. Add the **patient code** – a household code such as
   `MDP-H112-2` (never the patient's name or Aadhaar).
6. Choose the **main water source** and any **other sources** the patient used.
7. Click **Save**.

You can also skip the mic and type the description, or fill the form by hand.

**After saving**, one of two things happens:

- **Verified** – the report counts toward outbreak detection straight away.
- **Needs review** – it goes to the officer, for example when the same patient code was reported in the
  last 3 days, the onset date is after the report date or more than 30 days ago, or the age is above 105.

**Dashboard:** your village's recent cases, weekly trend, and **advisories approved by the officer** to
read out or share with residents. **Village cases** lists every report from your village.

### 5.2 Health Officer (`officer1`)

The officer sees **all villages** and makes every decision that reaches the public.

**Dashboard:** stat cards (open alerts, cases this week, reports to review, active investigations),
the weekly trend per village, cases per water source, the **water-source risk table**, and a **map** with
every source coloured by status.

**Review queue** – reports the automatic checks flagged. Open each one and **Verify** or **Reject** it.
Rejected reports never count toward alerts.

**Alerts** – two kinds:

| Alert | Raised when |
|---|---|
| Unusual increase in a village | Cases in the last 7 days reach 10, or are far above the village's normal level (z-score ≥ 2) |
| Cluster linked to a water source | At least 5 cases and at least 60% of the village's cases used the same source |

Open an alert to see the case count, source share, attack rate (cases per 100 households), z-score,
severity, the AI summary, recommended steps and the advisory draft. Then:

1. **Approve & start investigation** – an investigation opens and the water tester is assigned
   automatically – or **Dismiss** with a reason (kept in the history).
2. When the tester enters results, **confirm** the result (Safe / Needs attention / Unsafe).
3. Set the **source status**, e.g. *Association supported by investigation*.
4. Edit if needed and **approve the advisory** (English and Tamil). It now appears on the village
   health worker's dashboard.
5. After action is taken (chlorination, cleaning, repair), record it and **Close alert**.

**Run detection now** (button on the officer dashboard and the admin panel) checks every village immediately.

### 5.3 Water Testing Officer (`tester1`)

1. The dashboard lists the investigations assigned to you.
2. Click **Sample collected** after visiting the source.
3. Click **Enter result** and type the values you have (leave the rest empty):
   pH, turbidity (NTU), TDS (mg/L), residual chlorine (mg/L), nitrate (mg/L), total coliform, E. coli.
4. Save. AquaAlert compares the values with **IS 10500:2012** and suggests **Safe**, **Needs attention**
   or **Unsafe**, listing every value that failed. The officer confirms the final result.

| Parameter | Needs attention | Unsafe |
|---|---|---|
| pH | outside 6.5 – 8.5 | – |
| Turbidity (NTU) | above 1 | above 5 |
| TDS (mg/L) | above 500 | above 2000 |
| Residual chlorine (mg/L) | below 0.2 or above 1 | – |
| Nitrate (mg/L) | – | above 45 |
| Total coliform / E. coli | – | any detected (above 0) |

### 5.4 Admin (`admin`)

- **Admin panel** – AI status (Ready / not available, and which provider), counts, and the
  **activity log** of every action.
- **Simulate Madampatti outbreak** – adds 22 simulated cases over 4 days, 19 of them on the panchayat tank
  MDP-W01, and runs detection. Use this to show the full workflow.
- **Reset demo data** – deletes everything and reloads the clean demo data.
- **Manage data** (sidebar link to the Django admin, http://127.0.0.1:8000/django-admin/) – add or edit villages,
  water sources, symptoms and users. When you add a user, also set their **Profile** role and village.

---

## Part 6 – Voice reporting in English, Tamil and Tanglish

Voice input uses the browser's built-in speech recognition, so it needs **Chrome or Edge** and an internet
connection. It works on `127.0.0.1` / `localhost`. The first time, the browser asks for microphone
permission – click **Allow**.

| Language button | Use it when you speak | Example |
|---|---|---|
| English | English, or mostly English | "8 year old boy, loose motion and vomiting since yesterday, they drink from the overhead tank" |
| Tamil | Tamil, or mostly Tamil | "எட்டு வயசு பையன், நேத்து இருந்து வயிற்றுப்போக்கு, வாந்தி, டேங்க் தண்ணி" |
| Either | Tanglish (Tamil + English mixed) | "8 vayasu paiyan, nethu irundhu loose motion, vaanthi, thotti thanni" |

AquaAlert understands common Tanglish words such as *vayasu* (age), *paiyan / ponnu* (boy / girl),
*nethu / inniku / rendu naal* (yesterday / today / two days), *vaanthi* (vomiting), *kaichal* (fever),
*borewell, tank, thotti, adi pump, kinaru* (water sources), and English words spoken in Tamil script.

**Tips for good results**

- Speak in one go: age, gender, symptoms, since when, and which water source.
- Mention the source by name ("overhead tank", "school borewell") or by code ("MDP-W01").
- Always check the filled fields before saving – the worker is responsible for the final values.

---

## Part 7 – Turning on the AI model (optional)

Without an AI model AquaAlert uses its built-in rules and templates, and **everything still works**.
An AI model gives better form-filling for unusual sentences and better-written summaries and advisories.

### Option A – Ollama (free, offline, private)

1. Install Ollama from https://ollama.com and start it.
2. Download the model (about 2 GB, once):

   ```bash
   ollama pull llama3.2:3b
   ```

3. Keep `AI_PROVIDER=ollama` in `.env` (the default).
4. Restart AquaAlert. The Admin panel shows **AI status: Ready**.

With Ollama, case details never leave your computer.

### Option B – Google Gemini (free tier, online, for laptops with less RAM)

1. Get a free API key at https://aistudio.google.com
2. In `.env` set:

   ```
   AI_PROVIDER=gemini
   GEMINI_API_KEY=paste-your-key-here
   ```

3. Restart AquaAlert.

**Never upload your `.env` file** – it is already listed in `.gitignore`. Free-tier limits change over time;
check the provider's page before your demo.

### Option C – No AI

Set `AI_PROVIDER=none` to always use the built-in rules (fastest, fully predictable).

If the chosen AI does not answer within 2 seconds, AquaAlert switches to the built-in rules automatically
and tries the AI again a minute later, so the app never hangs during a demo.

---

## Part 8 – Full demo script (about 7 minutes)

**Before the demo**

```bash
python manage.py seed_demo --reset
python run.py
```

Use Chrome or Edge, check the microphone works, and (optionally) start Ollama.

| # | Login | Do this | Point out |
|---|---|---|---|
| 1 | – | Show the login page | Four roles, demo accounts |
| 2 | `worker1` | **New case** → mic → say *"8 vayasu paiyan, nethu irundhu loose motion, vaanthi, thotti thanni"* → **Fill form** → patient code `MDP-H112-2` → **Save** | Tanglish understood; highlighted fields; auto-verified |
| 3 | `admin` | **Simulate Madampatti outbreak** | 22 cases, 2 alerts raised; activity log |
| 4 | `officer1` | Dashboard → open the **MDP-W01** alert | 19 cases, 86% share, about 10.6 per 100 households, High severity, AI summary |
| 5 | `officer1` | **Approve & start investigation** | Tester assigned automatically |
| 6 | `tester1` | **Sample collected** → **Enter result**: pH 7.4, turbidity 6.2, coliform 40, E. coli 9 | Suggestion: **Unsafe**, failed values listed |
| 7 | `officer1` | Confirm **Unsafe** → source status *Association supported* → approve advisory → **Close alert** | Human approval at every step |
| 8 | `worker1` | Dashboard | Approved English + Tamil advisory to share with villagers |

To run it again: **Admin panel → Reset demo data**, or `python manage.py seed_demo --reset`.

---

## Part 9 – All commands

Activate the virtual environment first:
Windows `.\venv\Scripts\Activate.ps1` · macOS/Linux `source venv/bin/activate`.
(`run.py` and `install.py` work without activating it.)

| Command | What it does |
|---|---|
| `python install.py` | One-time setup (safe to run again) |
| `python run.py [port]` | Start the server and open the browser |
| `python manage.py runserver` | Start the server without opening the browser |
| `python manage.py seed_demo` | Load demo data into an empty database |
| `python manage.py seed_demo --reset` | Delete all AquaAlert data and reload the demo data |
| `python manage.py seed_demo --reset --with-outbreak` | Same, plus the Madampatti outbreak already loaded |
| `python manage.py check_alerts` | Run outbreak detection for every village |
| `python manage.py test` | Run the automated tests |
| `python manage.py createsuperuser` | Create a new admin login |
| `python manage.py changepassword <username>` | Change a user's password |
| `python manage.py migrate` | Apply database changes (after updating the code) |

### Running detection on a schedule (optional)

Detection already runs after every report. To also run it daily:

- **Windows Task Scheduler:** create a basic task, daily, action *Start a program*:
  program `C:\path\to\AquaAlert\venv\Scripts\python.exe`, arguments `manage.py check_alerts`,
  start in `C:\path\to\AquaAlert`.
- **Linux/macOS cron:** `0 7 * * * cd /path/to/AquaAlert && venv/bin/python manage.py check_alerts`

### Updating to the latest code

```bash
git pull
python install.py
```

---

## Part 10 – Settings (.env)

Edit `.env` in the project folder, then restart AquaAlert.

| Setting | Default | Meaning |
|---|---|---|
| `DJANGO_SECRET_KEY` | random (set by install.py) | Keep it secret |
| `DEBUG` | `True` | Set `False` for anything beyond a local demo |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` | Host names the server answers to |
| `AI_PROVIDER` | `ollama` | `ollama`, `gemini` or `none` |
| `OLLAMA_URL` / `OLLAMA_MODEL` | `http://127.0.0.1:11434` / `llama3.2:3b` | Local AI |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | empty / `gemini-2.5-flash` | Online AI |
| `AI_TIMEOUT_SECONDS` | `60` | Longest wait for an AI answer |
| `WINDOW_DAYS` | `7` | Length of the "current" period |
| `BASELINE_WEEKS` | `4` | Past periods used as the village's normal level |
| `MIN_CASES` | `5` | Never alert below this many cases |
| `VILLAGE_THRESHOLD` | `10` | Fixed count that always raises a village alert |
| `Z_SCORE` | `2.0` | How unusual a rise must be |
| `SOURCE_SHARE` | `0.6` | Share of cases on one source that makes a cluster |
| `DUPLICATE_DAYS` | `3` | Same patient code within this many days is a possible duplicate |

The detection numbers are demo settings, not medical standards.

---

## Part 11 – Running the tests

```bash
python manage.py test
```

Expected result: **`Ran 23 tests ... OK`**. The tests switch the AI off, so they give the same result on
every computer. They cover:

- IS 10500 water checks (4 tests)
- the detection engine: no false alert on normal history, outbreak alerts, no duplicates, updating open
  alerts, ignoring rejected cases, duplicate reports, z-score (7 tests)
- voice extraction in English, Tamil, Tanglish and Tamil-script English (6 tests)
- workflows: role dashboards, double-click login, access control, case submission, voice endpoint and the
  full alert-to-closure flow (6 tests)

---

## Part 12 – Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognised | Reinstall Python with *Add python.exe to PATH* ticked, or use `py` |
| PowerShell won't activate the venv | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pip install` fails | Check the internet connection; on Ubuntu run `sudo apt install python3-venv python3-pip` |
| "The project is not set up yet" | Run `python install.py` first |
| Port 8000 is busy | `python run.py 8080` |
| Page has no styling, charts or map | The browser needs internet for the CDN files |
| Mic button does nothing / greyed out | Use Chrome or Edge, allow the microphone (lock icon in the address bar), open the site as `127.0.0.1` or `localhost` |
| Voice text is wrong | Speak slower, pick the language you mostly speak, or type the sentence instead |
| "AI model not available" | Normal without Ollama/Gemini – rules are used. See Part 7. Check Ollama is running: `ollama list` |
| AI is slow the first time | Ollama loads the model on the first request; later requests are faster |
| "Forbidden (403) CSRF" after a long break | The page expired – reload it and log in again |
| No alerts after adding a few cases | Alerts need at least 5 cases in 7 days; use *Simulate outbreak* to see one |
| Want a clean start | `python manage.py seed_demo --reset` |
| Forgot a password | `python manage.py changepassword <username>` |
| Start completely fresh | Stop the server, delete `db.sqlite3`, run `python install.py` again |

### Opening AquaAlert from another device on the same Wi-Fi

1. Find your computer's IP address (`ipconfig` on Windows, e.g. `192.168.1.20`).
2. Add it to `ALLOWED_HOSTS` in `.env`: `ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.20`
3. Start with `python manage.py runserver 0.0.0.0:8000` and open `http://192.168.1.20:8000` on the phone.
4. Allow Python through the Windows firewall if asked.

Browsers allow the microphone only on `localhost` or HTTPS, so **voice input will not work** from another
device this way; typing and every other feature will.
