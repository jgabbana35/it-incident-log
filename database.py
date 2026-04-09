"""
IT Incident Log — Database Layer
SQLite backend for incident tracking, resolution notes, and reporting.
"""

import sqlite3
import csv
from datetime import datetime, date
from pathlib import Path

DB_PATH = Path(__file__).parent / "incidents.db"

PRIORITIES   = ["P1 — Critical", "P2 — High", "P3 — Medium", "P4 — Low"]
STATUSES     = ["Open", "In Progress", "Awaiting User", "Resolved", "Closed"]
CATEGORIES   = [
    "Network", "Hardware", "Software", "Security", "Access / Permissions",
    "Email", "VPN", "Printer", "Server", "Database",
    "Application", "Cloud / SaaS", "Backup / Recovery", "Other",
]

PRIORITY_COLORS = {
    "P1 — Critical": "#EF4444",
    "P2 — High":     "#F59E0B",
    "P3 — Medium":   "#6C63FF",
    "P4 — Low":      "#10B981",
}
STATUS_COLORS = {
    "Open":            "#EF4444",
    "In Progress":     "#F59E0B",
    "Awaiting User":   "#00D4FF",
    "Resolved":        "#10B981",
    "Closed":          "#475569",
}
SLA_HOURS = {
    "P1 — Critical": 1,
    "P2 — High":     4,
    "P3 — Medium":   24,
    "P4 — Low":      72,
}


class DB:
    def __init__(self):
        self.conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS incidents (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id       TEXT    UNIQUE,
                title           TEXT    NOT NULL,
                description     TEXT,
                category        TEXT    NOT NULL,
                priority        TEXT    NOT NULL DEFAULT 'P3 — Medium',
                status          TEXT    NOT NULL DEFAULT 'Open',
                reporter        TEXT,
                assignee        TEXT,
                affected_system TEXT,
                affected_user   TEXT,
                date_opened     TEXT    NOT NULL,
                date_resolved   TEXT,
                date_closed     TEXT,
                resolution_notes TEXT,
                root_cause      TEXT,
                tags            TEXT,
                created_at      TEXT    DEFAULT CURRENT_TIMESTAMP,
                updated_at      TEXT    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS timeline (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
                action      TEXT    NOT NULL,
                note        TEXT,
                actor       TEXT,
                timestamp   TEXT    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS attachments (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
                filename    TEXT    NOT NULL,
                filepath    TEXT    NOT NULL,
                added_at    TEXT    DEFAULT CURRENT_TIMESTAMP
            );
        """)
        self.conn.commit()
        self._seed_ticket_counter()

    def _seed_ticket_counter(self):
        row = self.conn.execute("SELECT MAX(id) FROM incidents").fetchone()
        self._last_id = row[0] or 0

    def _gen_ticket_id(self, inc_id: int) -> str:
        return f"INC-{inc_id:04d}"

    # ── Incidents ─────────────────────────────────────────────────────────

    def add_incident(self, data: dict) -> int:
        data.setdefault("date_opened", datetime.now().strftime("%Y-%m-%d %H:%M"))
        data.setdefault("updated_at",  datetime.now().strftime("%Y-%m-%d %H:%M"))
        cols = ", ".join(data.keys())
        placeholders = ", ".join("?" * len(data))
        cur = self.conn.execute(
            f"INSERT INTO incidents ({cols}) VALUES ({placeholders})",
            list(data.values())
        )
        inc_id = cur.lastrowid
        ticket_id = self._gen_ticket_id(inc_id)
        self.conn.execute("UPDATE incidents SET ticket_id=? WHERE id=?", (ticket_id, inc_id))
        self.conn.commit()
        self._log_timeline(inc_id, "Opened", f"Incident created — {data.get('priority','')}", data.get("assignee"))
        return inc_id

    def update_incident(self, inc_id: int, data: dict, actor: str = ""):
        data["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        sets = ", ".join(f"{k}=?" for k in data)
        self.conn.execute(
            f"UPDATE incidents SET {sets} WHERE id=?",
            list(data.values()) + [inc_id]
        )
        self.conn.commit()
        self._log_timeline(inc_id, "Updated", ", ".join(data.keys()), actor)

    def update_status(self, inc_id: int, status: str, actor: str = ""):
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        updates: dict = {"status": status, "updated_at": now}
        if status == "Resolved":
            updates["date_resolved"] = now
        elif status == "Closed":
            updates["date_closed"] = now
        sets = ", ".join(f"{k}=?" for k in updates)
        self.conn.execute(
            f"UPDATE incidents SET {sets} WHERE id=?",
            list(updates.values()) + [inc_id]
        )
        self.conn.commit()
        self._log_timeline(inc_id, f"Status → {status}", "", actor)

    def delete_incident(self, inc_id: int):
        self.conn.execute("DELETE FROM incidents WHERE id=?", (inc_id,))
        self.conn.commit()

    def get_incidents(self, status: str | None = None, priority: str | None = None,
                      category: str | None = None, search: str | None = None) -> list[dict]:
        query = "SELECT * FROM incidents WHERE 1=1"
        params: list = []
        if status and status != "All":
            query += " AND status=?"
            params.append(status)
        if priority and priority != "All":
            query += " AND priority=?"
            params.append(priority)
        if category and category != "All":
            query += " AND category=?"
            params.append(category)
        if search:
            s = f"%{search}%"
            query += " AND (title LIKE ? OR ticket_id LIKE ? OR reporter LIKE ? OR affected_user LIKE ? OR affected_system LIKE ?)"
            params += [s, s, s, s, s]
        query += " ORDER BY CASE priority WHEN 'P1 — Critical' THEN 1 WHEN 'P2 — High' THEN 2 WHEN 'P3 — Medium' THEN 3 ELSE 4 END, updated_at DESC"
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_incident(self, inc_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM incidents WHERE id=?", (inc_id,)).fetchone()
        return dict(row) if row else None

    # ── Timeline ──────────────────────────────────────────────────────────

    def _log_timeline(self, inc_id: int, action: str, note: str = "", actor: str = ""):
        self.conn.execute(
            "INSERT INTO timeline (incident_id, action, note, actor) VALUES (?,?,?,?)",
            (inc_id, action, note, actor or "System")
        )
        self.conn.commit()

    def add_note(self, inc_id: int, note: str, actor: str = ""):
        self._log_timeline(inc_id, "Note", note, actor)

    def get_timeline(self, inc_id: int) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM timeline WHERE incident_id=? ORDER BY timestamp DESC",
            (inc_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ── Analytics ─────────────────────────────────────────────────────────

    def get_analytics(self) -> dict:
        total = self.conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        open_count = self.conn.execute(
            "SELECT COUNT(*) FROM incidents WHERE status IN ('Open','In Progress','Awaiting User')"
        ).fetchone()[0]
        resolved = self.conn.execute(
            "SELECT COUNT(*) FROM incidents WHERE status IN ('Resolved','Closed')"
        ).fetchone()[0]

        by_status = {r["status"]: r["cnt"] for r in self.conn.execute(
            "SELECT status, COUNT(*) as cnt FROM incidents GROUP BY status"
        ).fetchall()}

        by_priority = {r["priority"]: r["cnt"] for r in self.conn.execute(
            "SELECT priority, COUNT(*) as cnt FROM incidents GROUP BY priority"
        ).fetchall()}

        by_category = {r["category"]: r["cnt"] for r in self.conn.execute(
            "SELECT category, COUNT(*) as cnt FROM incidents GROUP BY category ORDER BY cnt DESC LIMIT 8"
        ).fetchall()}

        # Avg resolution time in hours for resolved incidents
        resolved_rows = self.conn.execute(
            "SELECT date_opened, date_resolved FROM incidents WHERE date_resolved IS NOT NULL"
        ).fetchall()
        avg_res_hours = None
        if resolved_rows:
            deltas = []
            for r in resolved_rows:
                try:
                    fmt = "%Y-%m-%d %H:%M"
                    opened   = datetime.strptime(r["date_opened"],   fmt)
                    resolved = datetime.strptime(r["date_resolved"],  fmt)
                    deltas.append((resolved - opened).total_seconds() / 3600)
                except Exception:
                    pass
            if deltas:
                avg_res_hours = round(sum(deltas) / len(deltas), 1)

        # SLA breach count
        sla_breaches = 0
        open_rows = self.conn.execute(
            "SELECT priority, date_opened, status FROM incidents WHERE status NOT IN ('Resolved','Closed')"
        ).fetchall()
        now = datetime.now()
        for r in open_rows:
            sla_limit = SLA_HOURS.get(r["priority"], 24)
            try:
                opened = datetime.strptime(r["date_opened"], "%Y-%m-%d %H:%M")
                if (now - opened).total_seconds() / 3600 > sla_limit:
                    sla_breaches += 1
            except Exception:
                pass

        by_month = self.conn.execute(
            "SELECT strftime('%Y-%m', date_opened) as month, COUNT(*) as cnt "
            "FROM incidents GROUP BY month ORDER BY month DESC LIMIT 6"
        ).fetchall()

        top_assignees = self.conn.execute(
            "SELECT assignee, COUNT(*) as cnt FROM incidents WHERE assignee IS NOT NULL "
            "GROUP BY assignee ORDER BY cnt DESC LIMIT 5"
        ).fetchall()

        return {
            "total":          total,
            "open":           open_count,
            "resolved":       resolved,
            "avg_res_hours":  avg_res_hours,
            "sla_breaches":   sla_breaches,
            "by_status":      by_status,
            "by_priority":    by_priority,
            "by_category":    by_category,
            "by_month":       [dict(r) for r in by_month],
            "top_assignees":  [dict(r) for r in top_assignees],
        }

    # ── Export ────────────────────────────────────────────────────────────

    def export_csv(self, path: str, **filters):
        incidents = self.get_incidents(**filters)
        if not incidents:
            return 0
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=incidents[0].keys())
            writer.writeheader()
            writer.writerows(incidents)
        return len(incidents)

    def export_pdf_report(self, path: str):
        """Generate a summary PDF report."""
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.units import inch
            from reportlab.platypus import (SimpleDocTemplate, Paragraph,
                                            Spacer, Table, TableStyle, HRFlowable)
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.colors import HexColor
            from reportlab.lib.enums import TA_LEFT

            data = self.get_analytics()
            incidents = self.get_incidents()

            doc = SimpleDocTemplate(path, pagesize=letter,
                                    leftMargin=inch, rightMargin=inch,
                                    topMargin=inch, bottomMargin=inch)
            styles = getSampleStyleSheet()
            title_s  = ParagraphStyle("T", parent=styles["Heading1"],
                                       textColor=HexColor("#6C63FF"), fontSize=20, spaceAfter=4)
            meta_s   = ParagraphStyle("M", parent=styles["Normal"],
                                       textColor=HexColor("#64748B"), fontSize=9, spaceAfter=8)
            h2_s     = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13, spaceAfter=4)
            body_s   = ParagraphStyle("B", parent=styles["Normal"], fontSize=10, leading=14)

            story = [
                Paragraph("IT Incident Report", title_s),
                Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M')}  ·  Total Incidents: {data['total']}", meta_s),
                HRFlowable(width="100%", thickness=0.5, color=HexColor("#2D3748")),
                Spacer(1, 10),
                Paragraph("Summary", h2_s),
                Paragraph(f"Open: {data['open']}   Resolved: {data['resolved']}   "
                          f"SLA Breaches: {data['sla_breaches']}   "
                          f"Avg Resolution: {data['avg_res_hours']}h", body_s),
                Spacer(1, 14),
                Paragraph("Recent Incidents", h2_s),
            ]

            if incidents:
                table_data = [["Ticket", "Title", "Priority", "Status", "Opened", "Assignee"]]
                for inc in incidents[:30]:
                    table_data.append([
                        inc.get("ticket_id", ""),
                        (inc.get("title", "") or "")[:40],
                        inc.get("priority", "").split(" — ")[-1],
                        inc.get("status", ""),
                        (inc.get("date_opened", "") or "")[:10],
                        inc.get("assignee", "") or "—",
                    ])
                t = Table(table_data, colWidths=[70, 180, 70, 90, 80, 80])
                t.setStyle(TableStyle([
                    ("BACKGROUND",  (0, 0), (-1, 0), HexColor("#6C63FF")),
                    ("TEXTCOLOR",   (0, 0), (-1, 0), HexColor("#FFFFFF")),
                    ("FONTSIZE",    (0, 0), (-1, 0), 9),
                    ("FONTSIZE",    (0, 1), (-1, -1), 8),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                     [HexColor("#1A1D27"), HexColor("#222636")]),
                    ("TEXTCOLOR",   (0, 1), (-1, -1), HexColor("#E2E8F0")),
                    ("GRID",        (0, 0), (-1, -1), 0.25, HexColor("#2D3748")),
                    ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING",  (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]))
                story.append(t)

            doc.build(story)
            return True
        except ImportError:
            return False
