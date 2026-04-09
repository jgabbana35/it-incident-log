"""
IT Incident Log v1.0
Lightweight ticket tracker for IT professionals.
Log issues, track status, resolution notes, SLA timers, PDF/CSV export.
Dark theme · CustomTkinter · SQLite
"""

import tkinter as tk
import tkinter.filedialog as filedialog
import tkinter.messagebox as messagebox
import tkinter.simpledialog as simpledialog
from datetime import datetime, date
from pathlib import Path

import customtkinter as ctk

from database import (
    DB, PRIORITIES, STATUSES, CATEGORIES,
    PRIORITY_COLORS, STATUS_COLORS, SLA_HOURS,
)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ── Palette ────────────────────────────────────────────────────────────────────
BG_BASE      = "#0F1117"
BG_SURFACE   = "#1A1D27"
BG_SURFACE2  = "#222636"
BORDER       = "#2D3748"
ACCENT       = "#6C63FF"
ACCENT_HOVER = "#5A52E0"
ACCENT_LIGHT = "#2D2B4E"
TEXT_PRIMARY = "#F1F5F9"
TEXT_SEC     = "#94A3B8"
TEXT_MUTED   = "#475569"
GREEN        = "#10B981"
GREEN_LIGHT  = "#0D2B1F"
ORANGE       = "#F59E0B"
ORANGE_LIGHT = "#2D2010"
RED          = "#EF4444"
RED_LIGHT    = "#2D1515"
CYAN         = "#00D4FF"


def fmt_dt(s: str | None) -> str:
    if not s:
        return "—"
    return s[:16]

def hours_open(date_opened: str | None) -> str:
    if not date_opened:
        return ""
    try:
        opened = datetime.strptime(date_opened, "%Y-%m-%d %H:%M")
        delta  = datetime.now() - opened
        h = int(delta.total_seconds() // 3600)
        if h < 1:
            return f"{int(delta.total_seconds()//60)}m open"
        if h < 24:
            return f"{h}h open"
        return f"{h//24}d {h%24}h open"
    except Exception:
        return ""

def sla_status(priority: str, date_opened: str | None, status: str) -> tuple[str, str]:
    """Returns (label, color)."""
    if status in ("Resolved", "Closed"):
        return "✓ Resolved", GREEN
    if not date_opened:
        return "", TEXT_MUTED
    limit = SLA_HOURS.get(priority, 24)
    try:
        opened = datetime.strptime(date_opened, "%Y-%m-%d %H:%M")
        elapsed = (datetime.now() - opened).total_seconds() / 3600
        remaining = limit - elapsed
        if remaining < 0:
            return f"⚠ SLA Breached ({abs(int(remaining))}h over)", RED
        if remaining < limit * 0.25:
            return f"⚡ {int(remaining)}h left", ORANGE
        return f"✓ {int(remaining)}h left", GREEN
    except Exception:
        return "", TEXT_MUTED


# ── Incident Form Dialog ───────────────────────────────────────────────────────

class IncidentDialog(ctk.CTkToplevel):
    def __init__(self, parent, incident: dict | None = None):
        super().__init__(parent)
        self.title("Edit Incident" if incident else "New Incident")
        self.geometry("660x740")
        self.resizable(True, True)
        self.configure(fg_color=BG_SURFACE)
        self.grab_set()
        self.result: dict | None = None
        self._build(incident)

    def _build(self, inc: dict | None):
        scroll = ctk.CTkScrollableFrame(self, fg_color=BG_SURFACE,
                                         scrollbar_button_color=BORDER,
                                         scrollbar_button_hover_color=ACCENT)
        scroll.pack(fill="both", expand=True)
        scroll.columnconfigure((0, 1), weight=1)

        def lbl(text, row, col, span=1):
            ctk.CTkLabel(scroll, text=text, font=ctk.CTkFont("Segoe UI", 11),
                         text_color=TEXT_SEC, fg_color="transparent"
                         ).grid(row=row, column=col, columnspan=span,
                                sticky="w", padx=(14, 4), pady=(10, 0))

        def entry(row, col, placeholder="", span=1, width=None) -> ctk.CTkEntry:
            e = ctk.CTkEntry(scroll, height=34, fg_color=BG_SURFACE2,
                              text_color=TEXT_PRIMARY, border_color=BORDER,
                              corner_radius=8, placeholder_text=placeholder)
            kw = {"sticky": "ew", "padx": (14, 6), "pady": (0, 2)}
            if width:
                e.configure(width=width)
            e.grid(row=row, column=col, columnspan=span, **kw)
            return e

        def section(text, row):
            f = ctk.CTkFrame(scroll, fg_color=ACCENT_LIGHT, corner_radius=6, height=26)
            f.grid(row=row, column=0, columnspan=2, sticky="ew", padx=12, pady=(12, 4))
            f.pack_propagate(False)
            ctk.CTkLabel(f, text=text, font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=ACCENT, fg_color=ACCENT_LIGHT).pack(side="left", padx=10)

        # ── Core
        section("🚨 Incident Details", 0)
        lbl("Title *", 1, 0, 2)
        self._title = entry(2, 0, "Brief description of the issue", span=2)

        lbl("Category", 3, 0)
        lbl("Priority", 3, 1)
        self._cat_var = ctk.StringVar(value=inc["category"] if inc else "Other")
        ctk.CTkOptionMenu(scroll, values=CATEGORIES, variable=self._cat_var,
                          fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                          dropdown_fg_color=BG_SURFACE2, dropdown_text_color=TEXT_PRIMARY,
                          corner_radius=8, height=34
                          ).grid(row=4, column=0, sticky="ew", padx=(14, 6), pady=(0, 2))
        self._pri_var = ctk.StringVar(value=inc["priority"] if inc else "P3 — Medium")
        ctk.CTkOptionMenu(scroll, values=PRIORITIES, variable=self._pri_var,
                          fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                          dropdown_fg_color=BG_SURFACE2, dropdown_text_color=TEXT_PRIMARY,
                          corner_radius=8, height=34
                          ).grid(row=4, column=1, sticky="ew", padx=(6, 14), pady=(0, 2))

        lbl("Status", 5, 0)
        self._status_var = ctk.StringVar(value=inc["status"] if inc else "Open")
        ctk.CTkOptionMenu(scroll, values=STATUSES, variable=self._status_var,
                          fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                          dropdown_fg_color=BG_SURFACE2, dropdown_text_color=TEXT_PRIMARY,
                          corner_radius=8, height=34
                          ).grid(row=6, column=0, sticky="ew", padx=(14, 6), pady=(0, 2))

        # ── People / Systems
        section("👤 People & Systems", 7)
        lbl("Reporter", 8, 0)
        lbl("Assignee", 8, 1)
        self._reporter = entry(9, 0, "Who reported it")
        self._assignee = entry(9, 1, "Who is handling it")

        lbl("Affected User", 10, 0)
        lbl("Affected System", 10, 1)
        self._aff_user   = entry(11, 0, "e.g. john.doe@company.com")
        self._aff_system = entry(11, 1, "e.g. ERP, VPN, Print Server")

        # ── Description
        section("📝 Description", 12)
        ctk.CTkLabel(scroll, text="Full Description",
                     font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_SEC,
                     fg_color="transparent").grid(row=13, column=0, columnspan=2,
                                                   sticky="w", padx=14, pady=(4, 0))
        self._desc = ctk.CTkTextbox(scroll, height=90, fg_color=BG_SURFACE2,
                                     text_color=TEXT_PRIMARY, border_color=BORDER,
                                     border_width=1, corner_radius=8,
                                     font=ctk.CTkFont("Segoe UI", 12))
        self._desc.grid(row=14, column=0, columnspan=2, sticky="ew", padx=14, pady=(0, 4))

        # ── Resolution
        section("✅ Resolution", 15)
        ctk.CTkLabel(scroll, text="Resolution Notes",
                     font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_SEC,
                     fg_color="transparent").grid(row=16, column=0, columnspan=2,
                                                   sticky="w", padx=14, pady=(4, 0))
        self._resolution = ctk.CTkTextbox(scroll, height=80, fg_color=BG_SURFACE2,
                                           text_color=TEXT_PRIMARY, border_color=BORDER,
                                           border_width=1, corner_radius=8,
                                           font=ctk.CTkFont("Segoe UI", 12))
        self._resolution.grid(row=17, column=0, columnspan=2, sticky="ew", padx=14, pady=(0, 4))

        ctk.CTkLabel(scroll, text="Root Cause",
                     font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_SEC,
                     fg_color="transparent").grid(row=18, column=0, columnspan=2,
                                                   sticky="w", padx=14, pady=(4, 0))
        self._root_cause = ctk.CTkTextbox(scroll, height=60, fg_color=BG_SURFACE2,
                                           text_color=TEXT_PRIMARY, border_color=BORDER,
                                           border_width=1, corner_radius=8,
                                           font=ctk.CTkFont("Segoe UI", 12))
        self._root_cause.grid(row=19, column=0, columnspan=2, sticky="ew", padx=14, pady=(0, 4))

        lbl("Tags (comma-separated)", 20, 0, 2)
        self._tags = entry(21, 0, "vpn, firewall, user-error", span=2)

        # Populate
        if inc:
            def _s(w, v):
                if v:
                    if isinstance(w, ctk.CTkEntry):
                        w.delete(0, "end"); w.insert(0, str(v))
                    elif isinstance(w, ctk.CTkTextbox):
                        w.delete("1.0", "end"); w.insert("1.0", str(v))
            _s(self._title,      inc.get("title"))
            _s(self._reporter,   inc.get("reporter"))
            _s(self._assignee,   inc.get("assignee"))
            _s(self._aff_user,   inc.get("affected_user"))
            _s(self._aff_system, inc.get("affected_system"))
            _s(self._desc,       inc.get("description"))
            _s(self._resolution, inc.get("resolution_notes"))
            _s(self._root_cause, inc.get("root_cause"))
            _s(self._tags,       inc.get("tags"))

        # Buttons
        btn_row = ctk.CTkFrame(self, fg_color=BG_SURFACE)
        btn_row.pack(fill="x", padx=16, pady=12)
        ctk.CTkButton(btn_row, text="💾 Save Incident",
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=TEXT_PRIMARY, corner_radius=8, height=38,
                      font=ctk.CTkFont("Segoe UI", 13, "bold"),
                      command=self._save).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_row, text="Cancel",
                      fg_color=BG_SURFACE2, hover_color=BORDER,
                      text_color=TEXT_SEC, corner_radius=8, height=38,
                      command=self.destroy).pack(side="left")

    def _save(self):
        title = self._title.get().strip()
        if not title:
            messagebox.showerror("Required", "Title is required.", parent=self)
            return
        self.result = {
            "title":            title,
            "category":         self._cat_var.get(),
            "priority":         self._pri_var.get(),
            "status":           self._status_var.get(),
            "reporter":         self._reporter.get().strip() or None,
            "assignee":         self._assignee.get().strip() or None,
            "affected_user":    self._aff_user.get().strip() or None,
            "affected_system":  self._aff_system.get().strip() or None,
            "description":      self._desc.get("1.0", "end").strip() or None,
            "resolution_notes": self._resolution.get("1.0", "end").strip() or None,
            "root_cause":       self._root_cause.get("1.0", "end").strip() or None,
            "tags":             self._tags.get().strip() or None,
        }
        self.destroy()


# ── Detail Panel ───────────────────────────────────────────────────────────────

class DetailPanel(ctk.CTkFrame):
    def __init__(self, parent, db: DB, on_update, **kwargs):
        super().__init__(parent, fg_color=BG_SURFACE, corner_radius=12,
                         border_width=1, border_color=BORDER, **kwargs)
        self.db        = db
        self.on_update = on_update
        self._inc: dict | None = None
        self._show_empty()

    def _show_empty(self):
        for w in self.winfo_children():
            w.destroy()
        ctk.CTkLabel(self, text="Select an incident\nto view details",
                     font=ctk.CTkFont("Segoe UI", 13), text_color=TEXT_MUTED,
                     fg_color=BG_SURFACE, justify="center").pack(expand=True, pady=80)

    def load(self, inc: dict):
        self._inc = inc
        for w in self.winfo_children():
            w.destroy()

        scroll = ctk.CTkScrollableFrame(self, fg_color=BG_SURFACE,
                                         scrollbar_button_color=BORDER,
                                         scrollbar_button_hover_color=ACCENT)
        scroll.pack(fill="both", expand=True)

        # ── Header card
        pc = PRIORITY_COLORS.get(inc["priority"], ACCENT)
        hdr = ctk.CTkFrame(scroll, fg_color=BG_SURFACE2, corner_radius=10,
                           border_width=2, border_color=pc)
        hdr.pack(fill="x", padx=12, pady=(12, 6))

        top = ctk.CTkFrame(hdr, fg_color=BG_SURFACE2)
        top.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(top, text=inc.get("ticket_id", ""),
                     font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=ACCENT, fg_color=BG_SURFACE2).pack(side="left")
        sc = STATUS_COLORS.get(inc["status"], ACCENT)
        ctk.CTkLabel(top, text=f"● {inc['status']}",
                     font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=sc, fg_color=BG_SURFACE2).pack(side="right")

        ctk.CTkLabel(hdr, text=inc["title"],
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_PRIMARY, fg_color=BG_SURFACE2,
                     wraplength=280, justify="left").pack(anchor="w", padx=14, pady=(0, 4))

        badge_row = ctk.CTkFrame(hdr, fg_color=BG_SURFACE2)
        badge_row.pack(fill="x", padx=14, pady=(0, 8))
        ctk.CTkLabel(badge_row, text=inc["priority"],
                     font=ctk.CTkFont("Segoe UI", 10, "bold"),
                     text_color=pc, fg_color=BG_SURFACE2).pack(side="left")
        ctk.CTkLabel(badge_row, text=f"  {inc['category']}",
                     font=ctk.CTkFont("Segoe UI", 10),
                     text_color=TEXT_MUTED, fg_color=BG_SURFACE2).pack(side="left")

        # SLA
        sla_lbl, sla_color = sla_status(inc["priority"], inc.get("date_opened"), inc["status"])
        if sla_lbl:
            ctk.CTkLabel(hdr, text=sla_lbl,
                         font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=sla_color, fg_color=BG_SURFACE2).pack(anchor="w", padx=14, pady=(0, 10))

        # ── Action buttons
        acts = ctk.CTkFrame(scroll, fg_color=BG_SURFACE)
        acts.pack(fill="x", padx=12, pady=(4, 6))

        ctk.CTkButton(acts, text="✏ Edit", width=72, height=28, corner_radius=8,
                      fg_color=ACCENT_LIGHT, hover_color=ACCENT, text_color=TEXT_PRIMARY,
                      command=self._edit).pack(side="left", padx=(0, 4))

        status_menu_var = ctk.StringVar(value=inc["status"])
        ctk.CTkOptionMenu(acts, values=STATUSES, variable=status_menu_var,
                          width=140, height=28,
                          fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                          dropdown_fg_color=BG_SURFACE2, dropdown_text_color=TEXT_PRIMARY,
                          corner_radius=8,
                          command=lambda v: self._quick_status(v)
                          ).pack(side="left", padx=4)

        ctk.CTkButton(acts, text="💬 Note", width=72, height=28, corner_radius=8,
                      fg_color=BG_SURFACE2, hover_color=BORDER, text_color=TEXT_SEC,
                      border_width=1, border_color=BORDER,
                      command=self._add_note).pack(side="left", padx=4)

        # ── Info rows
        def info(label, value, color=TEXT_SEC):
            if not value or value == "—":
                return
            row = ctk.CTkFrame(scroll, fg_color=BG_SURFACE)
            row.pack(fill="x", padx=16, pady=2)
            ctk.CTkLabel(row, text=f"{label}:", width=120,
                         font=ctk.CTkFont("Segoe UI", 11),
                         text_color=TEXT_MUTED, fg_color=BG_SURFACE, anchor="w").pack(side="left")
            ctk.CTkLabel(row, text=str(value),
                         font=ctk.CTkFont("Segoe UI", 11),
                         text_color=color, fg_color=BG_SURFACE,
                         wraplength=220, justify="left").pack(side="left", padx=4)

        def section(text):
            f = ctk.CTkFrame(scroll, fg_color=ACCENT_LIGHT, corner_radius=6, height=24)
            f.pack(fill="x", padx=12, pady=(10, 4))
            f.pack_propagate(False)
            ctk.CTkLabel(f, text=text, font=ctk.CTkFont("Segoe UI", 10, "bold"),
                         text_color=ACCENT, fg_color=ACCENT_LIGHT).pack(side="left", padx=8)

        section("📋 Details")
        info("Reporter",    inc.get("reporter"))
        info("Assignee",    inc.get("assignee"), CYAN)
        info("Affected User",   inc.get("affected_user"))
        info("Affected System", inc.get("affected_system"), ORANGE)
        info("Opened",      fmt_dt(inc.get("date_opened")))
        info("Resolved",    fmt_dt(inc.get("date_resolved")), GREEN)
        info("Time Open",   hours_open(inc.get("date_opened")))
        if inc.get("tags"):
            info("Tags", inc["tags"], TEXT_MUTED)

        if inc.get("description"):
            section("📝 Description")
            ctk.CTkLabel(scroll, text=inc["description"],
                         font=ctk.CTkFont("Segoe UI", 11),
                         text_color=TEXT_SEC, fg_color=BG_SURFACE,
                         wraplength=280, justify="left").pack(anchor="w", padx=16, pady=(0, 6))

        if inc.get("resolution_notes"):
            section("✅ Resolution")
            ctk.CTkLabel(scroll, text=inc["resolution_notes"],
                         font=ctk.CTkFont("Segoe UI", 11),
                         text_color=GREEN, fg_color=BG_SURFACE,
                         wraplength=280, justify="left").pack(anchor="w", padx=16, pady=(0, 4))

        if inc.get("root_cause"):
            section("🔍 Root Cause")
            ctk.CTkLabel(scroll, text=inc["root_cause"],
                         font=ctk.CTkFont("Segoe UI", 11),
                         text_color=ORANGE, fg_color=BG_SURFACE,
                         wraplength=280, justify="left").pack(anchor="w", padx=16, pady=(0, 6))

        # ── Timeline
        timeline = self.db.get_timeline(inc["id"])
        section(f"🕐 Timeline ({len(timeline)})")
        for entry in timeline[:15]:
            tcard = ctk.CTkFrame(scroll, fg_color=BG_SURFACE2, corner_radius=6)
            tcard.pack(fill="x", padx=12, pady=2)
            top_r = ctk.CTkFrame(tcard, fg_color=BG_SURFACE2)
            top_r.pack(fill="x", padx=10, pady=(6, 2))
            ctk.CTkLabel(top_r, text=entry["action"],
                         font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=ACCENT, fg_color=BG_SURFACE2).pack(side="left")
            ctk.CTkLabel(top_r, text=entry.get("timestamp", "")[:16],
                         font=ctk.CTkFont("Segoe UI", 9),
                         text_color=TEXT_MUTED, fg_color=BG_SURFACE2).pack(side="right")
            if entry.get("note"):
                ctk.CTkLabel(tcard, text=entry["note"],
                             font=ctk.CTkFont("Segoe UI", 10),
                             text_color=TEXT_SEC, fg_color=BG_SURFACE2,
                             wraplength=260, justify="left").pack(anchor="w", padx=10, pady=(0, 4))
            if entry.get("actor") and entry["actor"] != "System":
                ctk.CTkLabel(tcard, text=f"by {entry['actor']}",
                             font=ctk.CTkFont("Segoe UI", 9),
                             text_color=TEXT_MUTED, fg_color=BG_SURFACE2).pack(anchor="w", padx=10, pady=(0, 6))

    def _edit(self):
        if not self._inc:
            return
        dlg = IncidentDialog(self, incident=self._inc)
        self.wait_window(dlg)
        if dlg.result:
            self.db.update_incident(self._inc["id"], dlg.result)
            updated = self.db.get_incident(self._inc["id"])
            self.load(updated)
            self.on_update()

    def _quick_status(self, status: str):
        if not self._inc or status == self._inc["status"]:
            return
        actor = simpledialog.askstring("Actor", "Your name (for timeline):", parent=self) or ""
        self.db.update_status(self._inc["id"], status, actor)
        updated = self.db.get_incident(self._inc["id"])
        self.load(updated)
        self.on_update()

    def _add_note(self):
        if not self._inc:
            return
        note = simpledialog.askstring("Add Note", "Note:", parent=self)
        if not note:
            return
        actor = simpledialog.askstring("Actor", "Your name:", parent=self) or ""
        self.db.add_note(self._inc["id"], note, actor)
        updated = self.db.get_incident(self._inc["id"])
        self.load(updated)


# ── Analytics View ─────────────────────────────────────────────────────────────

class AnalyticsView(ctk.CTkScrollableFrame):
    def __init__(self, parent, db: DB, **kwargs):
        super().__init__(parent, fg_color=BG_BASE,
                         scrollbar_button_color=BORDER,
                         scrollbar_button_hover_color=ACCENT, **kwargs)
        self.db = db
        self.columnconfigure((0, 1, 2, 3), weight=1)

    def refresh(self):
        for w in self.winfo_children():
            w.destroy()
        data = self.db.get_analytics()

        # Stat cards
        cards = ctk.CTkFrame(self, fg_color=BG_BASE)
        cards.pack(fill="x", padx=8, pady=(8, 0))
        cards.columnconfigure((0, 1, 2, 3, 4), weight=1)

        def stat(col, value, label, color=ACCENT, sub=""):
            card = ctk.CTkFrame(cards, fg_color=BG_SURFACE, corner_radius=12,
                                border_width=1, border_color=BORDER)
            card.grid(row=0, column=col, sticky="nsew", padx=5, pady=5)
            ctk.CTkLabel(card, text=str(value),
                         font=ctk.CTkFont("Segoe UI", 34, "bold"),
                         text_color=color, fg_color=BG_SURFACE).pack(pady=(14, 0))
            ctk.CTkLabel(card, text=label,
                         font=ctk.CTkFont("Segoe UI", 11),
                         text_color=TEXT_SEC, fg_color=BG_SURFACE).pack()
            if sub:
                ctk.CTkLabel(card, text=sub,
                             font=ctk.CTkFont("Segoe UI", 9),
                             text_color=TEXT_MUTED, fg_color=BG_SURFACE).pack(pady=(0, 12))
            else:
                ctk.CTkFrame(card, height=12, fg_color=BG_SURFACE).pack()

        stat(0, data["total"],       "Total Incidents",  ACCENT)
        stat(1, data["open"],        "Open",             RED)
        stat(2, data["resolved"],    "Resolved",         GREEN)
        stat(3, f"{data['avg_res_hours']}h" if data['avg_res_hours'] else "—",
             "Avg Resolution",   CYAN)
        stat(4, data["sla_breaches"],"SLA Breaches",
             RED if data["sla_breaches"] else GREEN)

        def section(text):
            ctk.CTkLabel(self, text=text, font=ctk.CTkFont("Segoe UI", 13, "bold"),
                         text_color=TEXT_PRIMARY, fg_color=BG_BASE
                         ).pack(anchor="w", padx=14, pady=(16, 4))

        def horiz_bars(data_dict: dict, total: int, color_map: dict | None = None):
            frame = ctk.CTkFrame(self, fg_color=BG_SURFACE, corner_radius=10,
                                 border_width=1, border_color=BORDER)
            frame.pack(fill="x", padx=8, pady=(0, 4))
            for label, count in sorted(data_dict.items(), key=lambda x: -x[1]):
                pct   = count / total if total else 0
                color = (color_map or {}).get(label, ACCENT)
                row   = ctk.CTkFrame(frame, fg_color=BG_SURFACE)
                row.pack(fill="x", padx=14, pady=5)
                ctk.CTkLabel(row, text=label, width=160,
                             font=ctk.CTkFont("Segoe UI", 11),
                             text_color=TEXT_SEC, fg_color=BG_SURFACE, anchor="w").pack(side="left")
                bar_bg = ctk.CTkFrame(row, fg_color=BG_SURFACE2, corner_radius=4, height=16)
                bar_bg.pack(side="left", fill="x", expand=True, padx=(4, 8))
                bar_bg.pack_propagate(False)
                if pct > 0:
                    ctk.CTkFrame(bar_bg, fg_color=color, corner_radius=4, height=16
                                 ).place(relx=0, rely=0, relwidth=min(pct, 1), relheight=1)
                ctk.CTkLabel(row, text=str(count), width=30,
                             font=ctk.CTkFont("Segoe UI", 11, "bold"),
                             text_color=TEXT_PRIMARY, fg_color=BG_SURFACE).pack(side="right")

        if data["by_priority"]:
            section("🚨 By Priority")
            horiz_bars(data["by_priority"], data["total"], PRIORITY_COLORS)

        if data["by_status"]:
            section("📊 By Status")
            horiz_bars(data["by_status"], data["total"], STATUS_COLORS)

        if data["by_category"]:
            section("🗂 By Category")
            horiz_bars(data["by_category"], data["total"])

        if data["by_month"]:
            section("📅 Monthly Trend")
            frame = ctk.CTkFrame(self, fg_color=BG_SURFACE, corner_radius=10,
                                 border_width=1, border_color=BORDER)
            frame.pack(fill="x", padx=8, pady=(0, 4))
            max_c = max(r["cnt"] for r in data["by_month"]) or 1
            for r in reversed(data["by_month"]):
                pct = r["cnt"] / max_c
                row = ctk.CTkFrame(frame, fg_color=BG_SURFACE)
                row.pack(fill="x", padx=14, pady=4)
                ctk.CTkLabel(row, text=r["month"], width=80,
                             font=ctk.CTkFont("Segoe UI", 11),
                             text_color=TEXT_SEC, fg_color=BG_SURFACE).pack(side="left")
                bar_bg = ctk.CTkFrame(row, fg_color=BG_SURFACE2, corner_radius=4, height=16)
                bar_bg.pack(side="left", fill="x", expand=True, padx=(4, 8))
                bar_bg.pack_propagate(False)
                ctk.CTkFrame(bar_bg, fg_color=ACCENT, corner_radius=4, height=16
                             ).place(relx=0, rely=0, relwidth=pct, relheight=1)
                ctk.CTkLabel(row, text=str(r["cnt"]), width=30,
                             font=ctk.CTkFont("Segoe UI", 11, "bold"),
                             text_color=TEXT_PRIMARY, fg_color=BG_SURFACE).pack(side="right")

        if data["top_assignees"]:
            section("👤 Top Assignees")
            frame = ctk.CTkFrame(self, fg_color=BG_SURFACE, corner_radius=10,
                                 border_width=1, border_color=BORDER)
            frame.pack(fill="x", padx=8, pady=(0, 12))
            for r in data["top_assignees"]:
                row = ctk.CTkFrame(frame, fg_color=BG_SURFACE)
                row.pack(fill="x", padx=14, pady=5)
                ctk.CTkLabel(row, text=r["assignee"],
                             font=ctk.CTkFont("Segoe UI", 12),
                             text_color=TEXT_PRIMARY, fg_color=BG_SURFACE).pack(side="left")
                ctk.CTkLabel(row, text=f"{r['cnt']} tickets",
                             font=ctk.CTkFont("Segoe UI", 11),
                             text_color=TEXT_MUTED, fg_color=BG_SURFACE).pack(side="right")


# ── Main App ───────────────────────────────────────────────────────────────────

class ITIncidentLog(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("IT Incident Log")
        self.geometry("1400x880")
        self.minsize(1100, 680)
        self.configure(fg_color=BG_BASE)

        self.db              = DB()
        self._filter_status  = "All"
        self._filter_priority = "All"
        self._filter_category = "All"
        self._search         = ""
        self._view           = "list"   # "list" or "analytics"

        self._build()
        self._refresh()

    # ── Build ───────────────────────────────────────────────────────────────

    def _build(self):
        # ── Top bar
        topbar = ctk.CTkFrame(self, fg_color=BG_SURFACE, corner_radius=0, height=58)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)

        logo = ctk.CTkFrame(topbar, fg_color=BG_SURFACE)
        logo.pack(side="left", padx=16)
        ctk.CTkLabel(logo, text="IT",
                     font=ctk.CTkFont("Segoe UI", 20, "bold"),
                     text_color=ACCENT, fg_color=BG_SURFACE).pack(side="left")
        ctk.CTkLabel(logo, text=" Incident Log",
                     font=ctk.CTkFont("Segoe UI", 20, "bold"),
                     text_color=TEXT_PRIMARY, fg_color=BG_SURFACE).pack(side="left")

        # Search
        self._search_entry = ctk.CTkEntry(
            topbar, width=280, height=34,
            fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
            border_color=BORDER, corner_radius=20,
            placeholder_text="🔍  Search ticket, title, user, system…")
        self._search_entry.pack(side="left", padx=12)
        self._search_entry.bind("<KeyRelease>", self._on_search)

        # Filters
        self._status_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(topbar, width=140, height=32,
                          values=["All"] + STATUSES,
                          variable=self._status_var,
                          fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                          dropdown_fg_color=BG_SURFACE2, dropdown_text_color=TEXT_PRIMARY,
                          corner_radius=8,
                          command=self._on_filter
                          ).pack(side="left", padx=4)

        self._pri_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(topbar, width=150, height=32,
                          values=["All"] + PRIORITIES,
                          variable=self._pri_var,
                          fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                          dropdown_fg_color=BG_SURFACE2, dropdown_text_color=TEXT_PRIMARY,
                          corner_radius=8,
                          command=self._on_filter
                          ).pack(side="left", padx=4)

        self._cat_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(topbar, width=160, height=32,
                          values=["All"] + CATEGORIES,
                          variable=self._cat_var,
                          fg_color=BG_SURFACE2, text_color=TEXT_PRIMARY,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                          dropdown_fg_color=BG_SURFACE2, dropdown_text_color=TEXT_PRIMARY,
                          corner_radius=8,
                          command=self._on_filter
                          ).pack(side="left", padx=4)

        # Right buttons
        right = ctk.CTkFrame(topbar, fg_color=BG_SURFACE)
        right.pack(side="right", padx=12)
        ctk.CTkButton(right, text="📊 Analytics", height=34, corner_radius=8,
                      fg_color=BG_SURFACE2, hover_color=BORDER, text_color=TEXT_SEC,
                      border_width=1, border_color=BORDER,
                      command=self._toggle_analytics).pack(side="left", padx=4)
        ctk.CTkButton(right, text="📥 Export CSV", height=34, corner_radius=8,
                      fg_color=BG_SURFACE2, hover_color=BORDER, text_color=TEXT_SEC,
                      border_width=1, border_color=BORDER,
                      command=self._export_csv).pack(side="left", padx=4)
        ctk.CTkButton(right, text="📄 PDF Report", height=34, corner_radius=8,
                      fg_color=BG_SURFACE2, hover_color=BORDER, text_color=TEXT_SEC,
                      border_width=1, border_color=BORDER,
                      command=self._export_pdf).pack(side="left", padx=4)
        ctk.CTkButton(right, text="＋ New Incident", height=34, corner_radius=8,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=TEXT_PRIMARY,
                      font=ctk.CTkFont("Segoe UI", 13, "bold"),
                      command=self._new_incident).pack(side="left", padx=4)

        # ── Stats strip
        self._stats_bar = ctk.CTkFrame(self, fg_color=BG_SURFACE2, corner_radius=0, height=38)
        self._stats_bar.pack(fill="x")
        self._stats_bar.pack_propagate(False)
        self._stats_labels: dict[str, ctk.CTkLabel] = {}
        for key, label, color in [
            ("total",   "Total",      TEXT_PRIMARY),
            ("open",    "Open",       RED),
            ("in_prog", "In Progress",ORANGE),
            ("resolved","Resolved",   GREEN),
            ("sla",     "SLA Breach", RED),
        ]:
            f = ctk.CTkFrame(self._stats_bar, fg_color=BG_SURFACE2)
            f.pack(side="left", padx=20, pady=6)
            lbl = ctk.CTkLabel(f, text="0",
                               font=ctk.CTkFont("Segoe UI", 14, "bold"),
                               text_color=color, fg_color=BG_SURFACE2)
            lbl.pack(side="left")
            ctk.CTkLabel(f, text=f"  {label}",
                         font=ctk.CTkFont("Segoe UI", 11),
                         text_color=TEXT_MUTED, fg_color=BG_SURFACE2).pack(side="left")
            self._stats_labels[key] = lbl

        # ── Body
        body = ctk.CTkFrame(self, fg_color=BG_BASE)
        body.pack(fill="both", expand=True, padx=0, pady=0)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0)
        body.rowconfigure(0, weight=1)

        # List panel
        self._list_panel = ctk.CTkFrame(body, fg_color=BG_SURFACE, corner_radius=12,
                                         border_width=1, border_color=BORDER)
        self._list_panel.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
        self._list_panel.rowconfigure(1, weight=1)
        self._list_panel.columnconfigure(0, weight=1)
        self._build_list_headers()

        # Analytics panel
        self._analytics = AnalyticsView(body, self.db)

        # Detail panel
        self._detail = DetailPanel(body, self.db, self._refresh)
        self._detail.grid(row=0, column=1, sticky="nsew", padx=(0, 8), pady=8)
        self._detail.configure(width=330)

    def _build_list_headers(self):
        hdr = ctk.CTkFrame(self._list_panel, fg_color=BG_SURFACE2,
                           corner_radius=0, height=36)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.pack_propagate(False)
        for i, (label, w) in enumerate([
            ("Ticket",    80), ("Priority",  130), ("Title",     260),
            ("Category",  140), ("Status",   120), ("Assignee",  120),
            ("Opened",    120), ("SLA",      150), ("",           50),
        ]):
            ctk.CTkLabel(hdr, text=label, width=w,
                         font=ctk.CTkFont("Segoe UI", 10, "bold"),
                         text_color=TEXT_MUTED, fg_color=BG_SURFACE2, anchor="w"
                         ).grid(row=0, column=i, sticky="w", padx=6, pady=8)

        self._list_scroll = ctk.CTkScrollableFrame(
            self._list_panel, fg_color=BG_SURFACE, corner_radius=0,
            scrollbar_button_color=BORDER, scrollbar_button_hover_color=ACCENT)
        self._list_scroll.grid(row=1, column=0, sticky="nsew")

    # ── Refresh ─────────────────────────────────────────────────────────────

    def _refresh(self):
        incidents = self.db.get_incidents(
            status=self._filter_status if self._filter_status != "All" else None,
            priority=self._filter_priority if self._filter_priority != "All" else None,
            category=self._filter_category if self._filter_category != "All" else None,
            search=self._search or None,
        )
        self._rebuild_list(incidents)
        self._update_stats()

    def _update_stats(self):
        all_inc = self.db.get_incidents()
        analytics = self.db.get_analytics()
        self._stats_labels["total"].configure(text=str(analytics["total"]))
        self._stats_labels["open"].configure(text=str(
            analytics["by_status"].get("Open", 0)))
        self._stats_labels["in_prog"].configure(text=str(
            analytics["by_status"].get("In Progress", 0)))
        self._stats_labels["resolved"].configure(text=str(analytics["resolved"]))
        self._stats_labels["sla"].configure(text=str(analytics["sla_breaches"]))

    def _rebuild_list(self, incidents: list[dict]):
        for w in self._list_scroll.winfo_children():
            w.destroy()

        if not incidents:
            ctk.CTkLabel(self._list_scroll,
                         text="No incidents found. Click '＋ New Incident' to log one.",
                         font=ctk.CTkFont("Segoe UI", 13), text_color=TEXT_MUTED,
                         fg_color=BG_SURFACE).pack(pady=60)
            return

        for inc in incidents:
            pc = PRIORITY_COLORS.get(inc["priority"], ACCENT)
            sc = STATUS_COLORS.get(inc["status"], ACCENT)
            sla_lbl, sla_color = sla_status(inc["priority"], inc.get("date_opened"), inc["status"])

            row = ctk.CTkFrame(self._list_scroll, fg_color=BG_SURFACE,
                               corner_radius=0, height=46, cursor="hand2")
            row.pack(fill="x")
            row.pack_propagate(False)

            def _enter(e, r=row, c=pc): r.configure(fg_color=BG_SURFACE2)
            def _leave(e, r=row): r.configure(fg_color=BG_SURFACE)
            def _click(e, i=inc): self._on_select(i)
            row.bind("<Button-1>", _click)
            row.bind("<Enter>",    _enter)
            row.bind("<Leave>",    _leave)

            ctk.CTkLabel(row, text=inc.get("ticket_id", ""), width=80,
                         font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=ACCENT, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=0, padx=8, sticky="w")

            ctk.CTkLabel(row, text=inc["priority"].split(" — ")[0], width=130,
                         font=ctk.CTkFont("Segoe UI", 10, "bold"),
                         text_color=pc, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=1, padx=4, sticky="w")

            ctk.CTkLabel(row, text=inc["title"][:45] + ("…" if len(inc["title"]) > 45 else ""),
                         width=260, font=ctk.CTkFont("Segoe UI", 12),
                         text_color=TEXT_PRIMARY, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=2, padx=4, sticky="w")

            ctk.CTkLabel(row, text=inc["category"], width=140,
                         font=ctk.CTkFont("Segoe UI", 10),
                         text_color=TEXT_MUTED, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=3, padx=4, sticky="w")

            ctk.CTkLabel(row, text=f"● {inc['status']}", width=120,
                         font=ctk.CTkFont("Segoe UI", 10, "bold"),
                         text_color=sc, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=4, padx=4, sticky="w")

            ctk.CTkLabel(row, text=inc.get("assignee") or "—", width=120,
                         font=ctk.CTkFont("Segoe UI", 10),
                         text_color=TEXT_SEC, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=5, padx=4, sticky="w")

            ctk.CTkLabel(row, text=hours_open(inc.get("date_opened")), width=120,
                         font=ctk.CTkFont("Segoe UI", 10),
                         text_color=TEXT_MUTED, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=6, padx=4, sticky="w")

            ctk.CTkLabel(row, text=sla_lbl, width=150,
                         font=ctk.CTkFont("Segoe UI", 10, "bold"),
                         text_color=sla_color, fg_color="transparent", anchor="w"
                         ).grid(row=0, column=7, padx=4, sticky="w")

            acts = ctk.CTkFrame(row, fg_color="transparent")
            acts.grid(row=0, column=8, padx=6, sticky="e")
            ctk.CTkButton(acts, text="🗑", width=28, height=28, corner_radius=6,
                          fg_color=RED_LIGHT, hover_color=RED, text_color=RED,
                          command=lambda i=inc: self._delete(i)
                          ).pack()

            ctk.CTkFrame(self._list_scroll, fg_color=BORDER, height=1).pack(fill="x")

    # ── Actions ─────────────────────────────────────────────────────────────

    def _new_incident(self):
        dlg = IncidentDialog(self)
        self.wait_window(dlg)
        if dlg.result:
            self.db.add_incident(dlg.result)
            self._refresh()

    def _on_select(self, inc: dict):
        full = self.db.get_incident(inc["id"])
        self._detail.load(full)

    def _delete(self, inc: dict):
        if messagebox.askyesno("Delete",
                               f"Delete {inc.get('ticket_id','')} — {inc['title']}?\nThis cannot be undone.",
                               parent=self):
            self.db.delete_incident(inc["id"])
            self._detail._show_empty()
            self._refresh()

    def _on_search(self, event=None):
        self._search = self._search_entry.get().strip()
        self._refresh()

    def _on_filter(self, _=None):
        self._filter_status   = self._status_var.get()
        self._filter_priority = self._pri_var.get()
        self._filter_category = self._cat_var.get()
        self._refresh()

    def _toggle_analytics(self):
        if self._view == "list":
            self._view = "analytics"
            self._list_panel.grid_remove()
            self._analytics.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
            self._analytics.refresh()
        else:
            self._view = "list"
            self._analytics.grid_remove()
            self._list_panel.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)

    def _export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile=f"incidents_{date.today().isoformat()}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            parent=self
        )
        if path:
            count = self.db.export_csv(
                path,
                status=self._filter_status if self._filter_status != "All" else None,
                priority=self._filter_priority if self._filter_priority != "All" else None,
            )
            messagebox.showinfo("Exported", f"{count} incidents saved to:\n{path}", parent=self)

    def _export_pdf(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=f"incident_report_{date.today().isoformat()}.pdf",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
            parent=self
        )
        if path:
            ok = self.db.export_pdf_report(path)
            if ok:
                messagebox.showinfo("Exported", f"PDF report saved to:\n{path}", parent=self)
            else:
                messagebox.showwarning("PDF unavailable",
                                       "Install reportlab for PDF export:\n  pip install reportlab",
                                       parent=self)


# ── Entry ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = ITIncidentLog()
    app.mainloop()
