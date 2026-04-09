# IT Incident Log

A lightweight IT ticket tracker for freelance techs, help desk teams, and IT support professionals. Log incidents, track resolution status, monitor SLA timers, and export reports — all locally with no subscriptions or cloud accounts required.

![Python](https://img.shields.io/badge/Python-3.10+-blue) ![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-6C63FF) ![SQLite](https://img.shields.io/badge/Storage-SQLite-green) ![License](https://img.shields.io/badge/License-MIT-orange)

---

## Features

- **Log incidents** with ticket ID (auto-generated), title, category, priority, status, reporter, assignee, affected user/system, description, resolution notes, and root cause
- **Priority levels** — P1 Critical / P2 High / P3 Medium / P4 Low with color coding
- **SLA timer** — real-time countdown per priority (P1: 1h, P2: 4h, P3: 24h, P4: 72h). Breached SLAs highlighted in red
- **Status tracking** — Open → In Progress → Awaiting User → Resolved → Closed
- **Timeline / audit log** — every status change and note is recorded with actor and timestamp
- **Quick status update** from the detail panel without opening an edit dialog
- **Add notes** to any incident for ongoing updates
- **Stats strip** — live counts of Total / Open / In Progress / Resolved / SLA Breaches at a glance
- **Filters** — filter by status, priority, and category simultaneously
- **Live search** across ticket ID, title, affected user, and affected system
- **Analytics dashboard** — bar charts by priority, status, category, monthly trend, top assignees
- **CSV export** — respects active filters, exports only what you see
- **PDF report** — generates a formatted incident summary report (requires `reportlab`)
- Fully local — SQLite database, no internet required

---

## Installation

```bash
pip install customtkinter pillow
# Optional — for PDF report export:
pip install reportlab
```

## Run

```bash
python main.py
```

## Project Structure

```
it_incident_log/
├── main.py         # GUI application
├── database.py     # SQLite database layer + PDF export
├── incidents.db    # Auto-created on first run
└── README.md
```

## SLA Reference

| Priority    | SLA Target |
|-------------|-----------|
| P1 Critical | 1 hour    |
| P2 High     | 4 hours   |
| P3 Medium   | 24 hours  |
| P4 Low      | 72 hours  |

## Usage

1. Click **＋ New Incident** to log a ticket
2. Click any row to open the **detail panel** on the right
3. Use the **status dropdown** in the detail panel for quick updates
4. Click **💬 Note** to add a timestamped update to the timeline
5. Click **📊 Analytics** to see charts and breakdowns
6. Use **📥 Export CSV** or **📄 PDF Report** to share reports
