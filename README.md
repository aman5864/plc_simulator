# Siemens PLC Fault Simulation & Diagnostics Platform

A fully simulated industrial system built with **Django** that models Siemens PLC behavior on a conveyor inspection line. The platform injects controlled faults, automatically detects and diagnoses PLC failures, logs all events, and visualises system status through a web dashboard.

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────┐
│                    Web Dashboard                         │
│  (Bootstrap 5 · Chart.js · real-time AJAX polling)       │
├──────────────────────────────────────────────────────────┤
│              Django REST API Layer                        │
│  simulator/views.py  ·  diagnostics/views.py             │
├────────────────┬─────────────────┬───────────────────────┤
│  Simulation    │  Diagnostics    │  Logging              │
│  Engine        │  Detector       │  (SQLite + CSV)       │
│  (threaded)    │  (callbacks)    │                       │
├────────────────┴─────────────────┴───────────────────────┤
│                   Django ORM / Models                    │
│  SimulationSession · FaultScenario · FaultEvent · Alarm  │
└──────────────────────────────────────────────────────────┘
```

### Django Apps

| App | Purpose |
|---|---|
| **simulator** | PLC simulation engine, process physics, fault injection, state logging |
| **diagnostics** | Diagnostic rules, fault detection, alarm management |
| **dashboard** | HTML pages served by Django template views |

---

## Simulated Process — Conveyor Inspection Line

```
[ENTRY] ═══════▶ [SENSOR @ 400mm] ═══▶ [REJECT @ 600mm] ═══▶ [EXIT @ 1000mm]
                       │                      │
                  Detects products       Pushes defective
                  (I0.0)                 products off (Q0.1)
```

**PLC I/O Map**

| Address | Type | Description |
|---------|------|-------------|
| I0.0 | Input | Product sensor |
| I0.1 | Input | Safety sensor (NC) |
| I0.2 | Input | Motor running feedback |
| Q0.0 | Output | Motor enable |
| Q0.1 | Output | Reject actuator |
| Q0.2 | Output | Warning light |
| Q0.3 | Output | Fault light |
| M0.0 | Marker | Product detected (latch) |
| M0.1 | Marker | Reject command |
| M0.2 | Marker | System fault |
| M0.3 | Marker | System running |

---

## Fault Scenarios

| # | Fault | Type | Impact |
|---|-------|------|--------|
| 1 | Sensor Stuck ON | `sensor_stuck_on` | Continuous false detections |
| 2 | Sensor Stuck OFF | `sensor_stuck_off` | Products pass undetected |
| 3 | Sensor Intermittent | `sensor_intermittent` | Erratic detection |
| 4 | Timing Delay | `timing_delay` | Actuator fires too late |
| 5 | Actuator Failure | `actuator_failure` | Defects not removed |
| 6 | Communication Loss | `communication_loss` | System freeze |
| 7 | Logic Error | `logic_error` | Inverted reject logic |
| 8 | Safety Failure | `safety_failure` | Emergency stop |
| 9 | Motor Fault | `motor_fault` | Conveyor stops |
| 10 | Speed Deviation | `speed_deviation` | Timing misalignment |

---

## Diagnostic Rules

| Code | Check | Severity |
|------|-------|----------|
| DIAG_SENSOR_ON | Product sensor ON > 20 cycles | Warning |
| DIAG_SENSOR_OFF | No detection for 100+ cycles | Warning |
| DIAG_ACTUATOR | Reject cmd active but actuator OFF > 10 cycles | Critical |
| DIAG_MOTOR | Motor enable/feedback mismatch > 6 cycles | Critical |
| DIAG_SAFETY | Safety sensor = FALSE | Emergency |
| DIAG_COMM | All inputs FALSE simultaneously | Emergency |
| DIAG_TIMING | Timer preset deviation | Warning |
| DIAG_STATE | Impossible state (e.g. feedback without enable) | Critical |

---

## Quick Start

### Prerequisites

- Python 3.10+
- pip

### Installation

```bash
cd plc_logging

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate        # Linux/Mac
# .venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Seed predefined fault scenarios & diagnostic rules
python manage.py seed_data

# Create admin user (optional)
python manage.py createsuperuser

# Start the server
python manage.py runserver
```

Open **http://127.0.0.1:8000/** in your browser.

### Running Tests

```bash
python manage.py test
```

---

## Usage Walkthrough

### 1. Create a Simulation Session
- Go to **Dashboard** → click **New Session**
- Provide a name and scan cycle time (default 500 ms)

### 2. Start the Simulation
- Go to **Simulation** page or the session detail page
- Select the session and click **Start**
- Watch the conveyor animation — blue circles are good products, red circles are defective

### 3. Inject Faults
- While the simulation is running, click any fault scenario button to inject it
- Observe how the system reacts (sensor LEDs, actuator arm, fault light)
- The diagnostics engine will automatically detect abnormal conditions

### 4. View Logs
- Navigate to **Event Logs** to see all detected fault events
- Filter by session and severity
- Export to CSV

### 5. Manage Diagnostics
- Go to **Diagnostics** to see all diagnostic rules
- Enable/disable rules with the toggle switch
- View and acknowledge active alarms

---

## API Endpoints

### Simulator

| Method | URL | Description |
|--------|-----|-------------|
| GET/POST | `/api/simulator/sessions/` | List / create sessions |
| GET | `/api/simulator/sessions/{id}/` | Session detail |
| POST | `/api/simulator/sessions/{id}/start/` | Start simulation |
| POST | `/api/simulator/sessions/{id}/stop/` | Stop simulation |
| POST | `/api/simulator/sessions/{id}/pause/` | Pause |
| POST | `/api/simulator/sessions/{id}/resume/` | Resume |
| POST | `/api/simulator/sessions/{id}/reset/` | Reset |
| POST | `/api/simulator/sessions/{id}/inject/` | Inject fault |
| POST | `/api/simulator/sessions/{id}/clear-fault/` | Clear fault |
| GET | `/api/simulator/sessions/{id}/state/` | Live state (poll) |
| GET | `/api/simulator/sessions/{id}/history/` | State log history |
| GET | `/api/simulator/sessions/{id}/export-csv/` | Export state CSV |
| GET | `/api/simulator/dashboard-summary/` | Dashboard KPIs |
| GET/POST | `/api/simulator/fault-scenarios/` | Fault scenarios CRUD |

### Diagnostics

| Method | URL | Description |
|--------|-----|-------------|
| GET | `/api/diagnostics/rules/` | List diagnostic rules |
| POST | `/api/diagnostics/rules/{id}/toggle/` | Toggle rule |
| GET | `/api/diagnostics/events/` | List fault events |
| POST | `/api/diagnostics/events/{id}/resolve/` | Resolve event |
| GET | `/api/diagnostics/alarms/` | List alarms |
| POST | `/api/diagnostics/alarms/{id}/acknowledge/` | Acknowledge alarm |
| POST | `/api/diagnostics/alarms/acknowledge-all/` | Acknowledge all |
| GET | `/api/diagnostics/export-csv/` | Export faults CSV |
| GET | `/api/diagnostics/stats/` | Fault statistics |

---

## Project Structure

```
plc_logging/
├── manage.py
├── requirements.txt
├── plc_platform/          # Django project settings
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── simulator/             # PLC simulation engine
│   ├── models.py          # Session, FaultScenario, ActiveFault, StateLog
│   ├── engine.py          # PLCMemory, ProcessSimulator, PLCLogicExecutor, SimulationEngine
│   ├── views.py           # REST API endpoints
│   ├── serializers.py     # DRF serializers
│   ├── admin.py
│   ├── urls.py
│   └── management/commands/
│       └── seed_data.py   # Seed fault scenarios & diagnostic rules
├── diagnostics/           # Fault detection & alarm management
│   ├── models.py          # DiagnosticRule, FaultEvent, Alarm
│   ├── detector.py        # DiagnosticDetector (callback-based)
│   ├── views.py           # REST API endpoints
│   ├── serializers.py
│   ├── admin.py
│   └── urls.py
├── dashboard/             # Web dashboard
│   ├── views.py           # Template views
│   └── urls.py
├── templates/
│   ├── base.html          # Layout with sidebar
│   └── dashboard/
│       ├── index.html     # Main dashboard
│       ├── simulation.html # Simulation control + SVG animation
│       ├── faults.html    # Fault scenario management
│       ├── logs.html      # Fault event logs
│       ├── diagnostics.html # Rules & alarms
│       └── session_detail.html
└── static/
    ├── css/style.css
    └── js/
        ├── dashboard.js   # Global polling
        └── simulation.js  # Simulation page interactivity
```

---

## Demo Scenarios

### Normal Operation
1. Create a session and start the simulation
2. Observe products flowing through the conveyor
3. Defective products (red) are automatically rejected

### Sensor Failure Demo
1. Inject **Sensor Stuck ON** → observe continuous false detections
2. Clear and inject **Sensor Stuck OFF** → products pass undetected
3. Diagnostics automatically raises warnings

### Actuator Failure Demo
1. Inject **Actuator Failure**
2. Defective products now pass through without being rejected
3. A critical alarm is raised

### Communication Loss Demo
1. Inject **Communication Loss**
2. All inputs go FALSE → safety trips → conveyor stops
3. Emergency alarm is raised

### Recovery Scenario
1. After injecting any fault, click **Clear All Faults**
2. System recovers and resumes normal operation

---

## Technology Stack

- **Backend**: Django 4.2, Django REST Framework
- **Database**: SQLite (dev), PostgreSQL-ready
- **Frontend**: Bootstrap 5.3, Chart.js 4, Font Awesome 6
- **Real-time**: AJAX polling (500 ms interval)
- **Simulation**: Python threading, in-memory PLC state machine

---

## License

Internal use — Siemens PLC Fault Simulation & Diagnostics Platform.
