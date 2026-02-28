import os, csv, random, sqlite3, threading, webbrowser
from datetime import datetime, date, timedelta
from tkinter import messagebox, filedialog
import tkinter as tk

import customtkinter as ctk
from tkcalendar import Calendar, DateEntry

try:
    from plyer import notification as plyer_notify
    _PLYER = True
except Exception:
    _PLYER = False

try:
    import pygame
    pygame.mixer.init()
    _PYGAME = True
except Exception:
    _PYGAME = False


DB_FILE = "birthdays.db"

# ─── Avatar palette ──────────────────────────────────────────────
AVATAR_COLORS = [
    "#FF6B6B","#FF9F43","#FECA57","#1DD1A1","#54A0FF",
    "#5F27CD","#FF9FF3","#48DBFB","#FF6348","#2ECC71",
]

def _safe_grab(win):
    """Wait until the window is visible before calling grab_set."""
    win.update_idletasks()
    win.update()
    try:
        win.grab_set()
    except Exception:
        win.after(50, lambda: _safe_grab(win))

def avatar_color(name: str) -> str:
    return AVATAR_COLORS[sum(ord(c) for c in name) % len(AVATAR_COLORS)]

def initials(name: str) -> str:
    parts = name.strip().split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return name[:2].upper() if name else "??"

# ─── Helpers ─────────────────────────────────────────────────────
def iso(d: date) -> str:
    return d.strftime("%Y-%m-%d")

def parse_iso(s: str) -> date:
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()

def next_bday_on(dob: date, ref: date) -> date:
    try:
        this_year = dob.replace(year=ref.year)
    except ValueError:          # Feb 29 edge-case
        this_year = date(ref.year, 3, 1)
    return this_year if this_year >= ref else this_year.replace(year=ref.year + 1)

def age_on(dob: date, on: date) -> int:
    years = on.year - dob.year
    had = (on.month, on.day) >= (dob.month, dob.day)
    return years if had else years - 1

def progress_pct(dob: date) -> float:
    """Fraction of current year between last birthday and next birthday."""
    today = date.today()
    try:
        last = dob.replace(year=today.year)
    except ValueError:
        last = date(today.year, 3, 1)
    if last > today:
        try:
            last = last.replace(year=today.year - 1)
        except ValueError:
            last = date(today.year - 1, 3, 1)
    nxt = next_bday_on(dob, today)
    total = (nxt - last).days
    elapsed = (today - last).days
    return max(0.0, min(1.0, elapsed / total if total else 0))

# ─── DB Layer ────────────────────────────────────────────────────
def ensure_db():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS birthdays (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL,
            dob         TEXT    NOT NULL,
            phone       TEXT,
            email       TEXT,
            note        TEXT,
            created_at  TEXT    DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit(); conn.close()

class Repo:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path
        ensure_db()

    def _cx(self):
        return sqlite3.connect(self.db_path)

    def add(self, name, dob_iso, phone="", email="", note=""):
        cx = self._cx(); cx.execute(
            "INSERT INTO birthdays(name,dob,phone,email,note) VALUES(?,?,?,?,?)",
            (name.strip(), dob_iso, phone.strip(), email.strip(), note.strip())
        ); cx.commit(); cx.close()

    def update(self, row_id, name, dob_iso, phone="", email="", note=""):
        cx = self._cx(); cx.execute(
            "UPDATE birthdays SET name=?,dob=?,phone=?,email=?,note=? WHERE id=?",
            (name.strip(), dob_iso, phone.strip(), email.strip(), note.strip(), row_id)
        ); cx.commit(); cx.close()

    def delete(self, row_id):
        cx = self._cx(); cx.execute("DELETE FROM birthdays WHERE id=?", (row_id,))
        cx.commit(); cx.close()

    def list_all(self):
        cx = self._cx()
        rows = cx.execute(
            "SELECT id,name,dob,phone,email,note FROM birthdays ORDER BY name COLLATE NOCASE"
        ).fetchall(); cx.close(); return rows

    def search(self, q):
        q = f"%{q.strip()}%"
        cx = self._cx()
        rows = cx.execute(
            """SELECT id,name,dob,phone,email,note FROM birthdays
               WHERE name LIKE ? OR phone LIKE ? OR email LIKE ?
               ORDER BY name COLLATE NOCASE""",
            (q, q, q)
        ).fetchall(); cx.close(); return rows


# ─── Main App ────────────────────────────────────────────────────
class BirthdayApp:
    BG          = "#FDF6FF"
    CARD_BG     = "#FFFFFF"
    TOP_BG      = "#EAF3FF"
    ACCENT      = "#C77DFF"
    ACCENT2     = "#4D96FF"
    DANGER      = "#FF6B6B"
    TEXT_MAIN   = "#2D2D2D"
    TEXT_MUTED  = "#888888"

    def __init__(self, root: ctk.CTk):
        self.root = root
        self.repo = Repo()
        self.mode = "all"
        self.search_var = ctk.StringVar()

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.root.title("🎂 Smart Birthday Reminder")
        self.root.geometry("540x780")
        self.root.configure(fg_color=self.BG)
        self.root.minsize(480, 640)

        self._build_ui()
        self.render()
        self._startup_tasks()

    # ── UI skeleton ──────────────────────────────────────────────
    def _build_ui(self):
        # ── Header
        hdr = ctk.CTkFrame(self.root, fg_color="#F8E8FF", corner_radius=0, height=64)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="🎂  Smart Birthday Reminder",
                     font=("Helvetica", 22, "bold"),
                     text_color="#7B2FBE").pack(side="left", padx=20, pady=14)

        # stats badge
        self.stats_lbl = ctk.CTkLabel(hdr, text="", font=("Helvetica", 12),
                                       text_color=self.TEXT_MUTED, fg_color="#EDD6FF",
                                       corner_radius=10)
        self.stats_lbl.pack(side="right", padx=16, pady=14)

        # ── Top controls
        top = ctk.CTkFrame(self.root, corner_radius=0, fg_color=self.TOP_BG)
        top.pack(fill="x", padx=0, pady=0)

        # Search row
        s_row = ctk.CTkFrame(top, fg_color="transparent")
        s_row.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkEntry(s_row, textvariable=self.search_var,
                     placeholder_text="🔍  Search name / phone / email",
                     height=36, corner_radius=18).pack(fill="x")
        self.search_var.trace_add("write", lambda *_: self.render())

        # Action buttons
        a_row = ctk.CTkFrame(top, fg_color="transparent")
        a_row.pack(fill="x", padx=14, pady=4)
        for col in range(5): a_row.grid_columnconfigure(col, weight=1)
        btns = [
            ("＋ Add",       self.open_add_dialog),
            ("✏️ Bulk",      self.open_bulk_dialog),
            ("📅 Calendar",  self.open_calendar),
            ("⬆ Export",    self.export_csv),
            ("⬇ Import",    self.import_csv),
        ]
        for i, (txt, cmd) in enumerate(btns):
            ctk.CTkButton(a_row, text=txt, command=cmd, height=32,
                          corner_radius=14, font=("Helvetica", 12, "bold")
                          ).grid(row=0, column=i, padx=4, sticky="ew")

        # Filter row
        f_row = ctk.CTkFrame(top, fg_color="transparent")
        f_row.pack(fill="x", padx=14, pady=(4, 10))
        for col in range(3): f_row.grid_columnconfigure(col, weight=1)
        self._filter_btns = {}
        for i, (mode, label) in enumerate([("all","All 📋"),("upcoming","Upcoming 30d ⏳"),("today","Today 🎉")]):
            b = ctk.CTkButton(f_row, text=label, height=30, corner_radius=14,
                              font=("Helvetica", 12),
                              command=lambda m=mode: self.set_mode(m))
            b.grid(row=0, column=i, padx=4, sticky="ew")
            self._filter_btns[mode] = b
        self._highlight_filter()

        # ── Scrollable list
        self.list_frame = ctk.CTkScrollableFrame(
            self.root, corner_radius=0, fg_color=self.BG)
        self.list_frame.pack(fill="both", expand=True, padx=0, pady=0)

    # ── Data ─────────────────────────────────────────────────────
    def _enrich(self, rows):
        today = date.today()
        items = []
        for row in rows:
            _id, name, dob_iso, phone, email, note = row
            try:
                dob = parse_iso(dob_iso)
            except Exception:
                continue
            nxt   = next_bday_on(dob, today)
            left  = (nxt - today).days
            items.append(dict(
                id=_id, name=name, dob=dob, dob_iso=dob_iso,
                phone=phone or "", email=email or "", note=note or "",
                next=nxt, days_left=left,
                age_turning=age_on(dob, nxt),
                progress=progress_pct(dob),
            ))
        return items

    def fetch_filtered(self):
        q = self.search_var.get().strip()
        raw = self.repo.search(q) if q else self.repo.list_all()
        items = self._enrich(raw)
        if self.mode == "upcoming":
            items = [x for x in items if 0 <= x["days_left"] <= 30]
        elif self.mode == "today":
            items = [x for x in items if x["days_left"] == 0]
        items.sort(key=lambda x: (x["days_left"], x["name"].lower()))
        return items

    def set_mode(self, mode):
        self.mode = mode
        self._highlight_filter()
        self.render()

    def _highlight_filter(self):
        for m, b in self._filter_btns.items():
            if m == self.mode:
                b.configure(fg_color=self.ACCENT, hover_color="#9B59B6")
            else:
                b.configure(fg_color=self.ACCENT2, hover_color="#2980B9")

    # ── Render ───────────────────────────────────────────────────
    def render(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        items = self.fetch_filtered()

        # stats badge
        total = len(self.repo.list_all())
        today_ct = sum(1 for it in self._enrich(self.repo.list_all()) if it["days_left"] == 0)
        badge = f"  {total} contacts"
        if today_ct:
            badge += f"  •  🎉 {today_ct} today"
        self.stats_lbl.configure(text=badge)

        if not items:
            ctk.CTkLabel(self.list_frame,
                         text="No entries found.\nClick  ＋ Add  to get started!",
                         font=("Helvetica", 14), text_color=self.TEXT_MUTED
                         ).pack(pady=40)
            return
        for it in items:
            self._render_card(it)

    def _render_card(self, it):
        is_today = it["days_left"] == 0
        card_color = "#FFF0F8" if is_today else self.CARD_BG
        border_color = "#FF6B6B" if is_today else "#E8E0FF"

        outer = ctk.CTkFrame(self.list_frame, fg_color=border_color,
                              corner_radius=22)
        outer.pack(fill="x", padx=14, pady=6)

        card = ctk.CTkFrame(outer, fg_color=card_color, corner_radius=20)
        card.pack(fill="x", padx=2, pady=2)

        # ── Avatar circle (Canvas)
        avatar_col = avatar_color(it["name"])
        av_size = 64
        av_canvas = tk.Canvas(card, width=av_size, height=av_size,
                              bg=card_color, highlightthickness=0)
        av_canvas.grid(row=0, column=0, rowspan=4, padx=(14, 8), pady=14, sticky="n")
        av_canvas.create_oval(2, 2, av_size-2, av_size-2, fill=avatar_col, outline="")
        av_canvas.create_text(av_size//2, av_size//2, text=initials(it["name"]),
                              font=("Helvetica", 20, "bold"), fill="white")

        # ── Info column
        info = ctk.CTkFrame(card, fg_color="transparent")
        info.grid(row=0, column=1, sticky="ew", padx=4, pady=(14, 0))
        card.grid_columnconfigure(1, weight=1)

        # Name + today badge
        name_row = ctk.CTkFrame(info, fg_color="transparent")
        name_row.pack(fill="x")
        ctk.CTkLabel(name_row, text=it["name"],
                     font=("Helvetica", 17, "bold"),
                     text_color=self.TEXT_MAIN).pack(side="left")
        if is_today:
            ctk.CTkLabel(name_row, text=" 🎉 Today!",
                         font=("Helvetica", 13, "bold"),
                         text_color="#FF6B6B").pack(side="left", padx=6)

        # DOB + age
        dob_str = it["dob"].strftime("%B %d, %Y")
        ctk.CTkLabel(info, text=f"🗓  {dob_str}  •  Turning {it['age_turning']}",
                     font=("Helvetica", 12), text_color=self.TEXT_MUTED).pack(anchor="w")

        # Days left
        days_txt = "🎂 Celebrate today!" if is_today else f"⏳ {it['days_left']} day{'s' if it['days_left']!=1 else ''} to go"
        ctk.CTkLabel(info, text=days_txt,
                     font=("Helvetica", 12, "bold"),
                     text_color=self.ACCENT if not is_today else "#FF6B6B"
                     ).pack(anchor="w", pady=(2, 0))

        # Contact info
        contact_parts = []
        if it["phone"]: contact_parts.append(f"📞 {it['phone']}")
        if it["email"]: contact_parts.append(f"✉️ {it['email']}")
        if contact_parts:
            ctk.CTkLabel(info, text="   ".join(contact_parts),
                         font=("Helvetica", 11), text_color="#555555"
                         ).pack(anchor="w", pady=(1, 0))

        if it["note"]:
            ctk.CTkLabel(info, text=f"📝 {it['note']}",
                         font=("Helvetica", 11, "italic"),
                         text_color="#9B59B6").pack(anchor="w", pady=(1, 0))

        # ── Age progress bar
        prog_frame = ctk.CTkFrame(card, fg_color="transparent")
        prog_frame.grid(row=1, column=1, sticky="ew", padx=4, pady=(4, 0))
        pct = it["progress"]
        ctk.CTkLabel(prog_frame, text=f"Year progress: {int(pct*100)}%",
                     font=("Helvetica", 10), text_color=self.TEXT_MUTED
                     ).pack(anchor="w")
        prog_bar = ctk.CTkProgressBar(prog_frame, height=8, corner_radius=4,
                                       progress_color=avatar_color(it["name"]),
                                       fg_color="#EEE0FF")
        prog_bar.pack(fill="x", pady=(2, 4))
        prog_bar.set(pct)

        # ── Action buttons
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=2, column=1, sticky="w", padx=4, pady=(4, 12))

        ctk.CTkButton(btn_frame, text="✏️", width=36, height=28,
                      corner_radius=10, fg_color="#F0E6FF", text_color="#7B2FBE",
                      hover_color="#DEC9FF",
                      command=lambda it=it: self.open_edit_dialog(it)
                      ).pack(side="left", padx=3)

        ctk.CTkButton(btn_frame, text="🗑", width=36, height=28,
                      corner_radius=10, fg_color="#FFE0E0", text_color="#FF4444",
                      hover_color="#FFBBBB",
                      command=lambda _id=it["id"], n=it["name"]: self.delete_entry(_id, n)
                      ).pack(side="left", padx=3)

        ctk.CTkButton(btn_frame, text="📋 Wish", width=72, height=28,
                      corner_radius=10, fg_color="#E6F0FF", text_color="#2255CC",
                      hover_color="#C9D9FF",
                      command=lambda n=it["name"]: self.copy_wish(n)
                      ).pack(side="left", padx=3)

        ctk.CTkButton(btn_frame, text="💚 WhatsApp", width=96, height=28,
                      corner_radius=10, fg_color="#E8FFE8", text_color="#128C7E",
                      hover_color="#C0F0C0",
                      command=lambda it=it: self.open_whatsapp(it)
                      ).pack(side="left", padx=3)

        ctk.CTkButton(btn_frame, text="🎴 Card", width=68, height=28,
                      corner_radius=10, fg_color="#FFF0F8", text_color="#CC2288",
                      hover_color="#FFD6F0",
                      command=lambda it=it: self.open_card_popup(it)
                      ).pack(side="left", padx=3)

    # ── Actions ──────────────────────────────────────────────────
    def copy_wish(self, name):
        msg = f"Happy Birthday, {name}! 🎉🎂 Wishing you a wonderful day and an amazing year ahead filled with joy and laughter!"
        self.root.clipboard_clear()
        self.root.clipboard_append(msg)
        messagebox.showinfo("Copied ✅", "Birthday wish copied to clipboard!")

    def open_whatsapp(self, it):
        phone = it["phone"].strip().replace(" ", "").replace("-", "").replace("+", "")
        if not phone:
            messagebox.showerror("No phone", f"No phone number saved for {it['name']}.")
            return
        msg = f"Happy Birthday {it['name']}! 🎂🎉 Wishing you a fantastic year ahead!"
        import urllib.parse
        url = f"https://wa.me/{phone}?text={urllib.parse.quote(msg)}"
        webbrowser.open(url)

    def delete_entry(self, row_id, name):
        if messagebox.askyesno("Confirm Delete", f"Delete {name}'s birthday?"):
            self.repo.delete(row_id)
            self.render()

    # ── Add/Edit Dialog ──────────────────────────────────────────
    def _entry_form(self, win, defaults=None):
        """Returns a dict of CTk entry/widget references."""
        d = defaults or {}
        frm = ctk.CTkFrame(win, corner_radius=16, fg_color="#FDF6FF")
        frm.pack(fill="both", expand=True, padx=14, pady=14)

        fields = {}
        for label, key, placeholder in [
            ("Name *",  "name",  "Full name"),
            ("Phone",   "phone", "e.g. +91 9876543210"),
            ("Email",   "email", "optional@example.com"),
            ("Note",    "note",  "e.g. Best friend 🌟"),
        ]:
            ctk.CTkLabel(frm, text=label, font=("Helvetica", 12, "bold"),
                         text_color=self.TEXT_MAIN).pack(anchor="w", padx=10, pady=(10,2))
            e = ctk.CTkEntry(frm, placeholder_text=placeholder, height=34, corner_radius=12)
            if d.get(key):
                e.insert(0, d[key])
            e.pack(fill="x", padx=10)
            fields[key] = e

        ctk.CTkLabel(frm, text="Date of Birth *", font=("Helvetica", 12, "bold"),
                     text_color=self.TEXT_MAIN).pack(anchor="w", padx=10, pady=(10,2))
        dob_e = DateEntry(frm, date_pattern="yyyy-mm-dd",
                          background="#C77DFF", foreground="white",
                          normalbackground="#FDF6FF", font=("Helvetica", 11))
        if d.get("dob_iso"):
            try:
                dob_e.set_date(parse_iso(d["dob_iso"]))
            except Exception:
                pass
        dob_e.pack(fill="x", padx=10, pady=(0, 6))
        fields["dob_e"] = dob_e
        return frm, fields

    def open_add_dialog(self):
        win = ctk.CTkToplevel(self.root)
        win.title("Add Birthday"); win.geometry("380x480"); _safe_grab(win)
        ctk.CTkLabel(win, text="＋ Add Birthday",
                     font=("Helvetica", 18, "bold"),
                     text_color="#7B2FBE").pack(pady=(16, 4))
        _, fields = self._entry_form(win)

        def save():
            name = fields["name"].get().strip()
            if not name:
                messagebox.showerror("Invalid", "Name is required."); return
            dob_iso = fields["dob_e"].get_date().strftime("%Y-%m-%d")
            self.repo.add(name, dob_iso,
                          fields["phone"].get(), fields["email"].get(), fields["note"].get())
            win.destroy(); self.render()

        ctk.CTkButton(win, text="💾 Save", command=save, height=38,
                      corner_radius=14, fg_color=self.ACCENT,
                      hover_color="#9B59B6").pack(pady=6, padx=20, fill="x")
        ctk.CTkButton(win, text="Cancel", fg_color="#CCCCCC", text_color="#333",
                      hover_color="#BBBBBB", command=win.destroy,
                      height=34, corner_radius=14).pack(pady=2, padx=20, fill="x")

    def open_edit_dialog(self, it):
        win = ctk.CTkToplevel(self.root)
        win.title("Edit Birthday"); win.geometry("380x480"); _safe_grab(win)
        ctk.CTkLabel(win, text="✏️ Edit Birthday",
                     font=("Helvetica", 18, "bold"),
                     text_color="#7B2FBE").pack(pady=(16, 4))
        _, fields = self._entry_form(win, defaults=it)

        def save():
            name = fields["name"].get().strip()
            if not name:
                messagebox.showerror("Invalid", "Name is required."); return
            dob_iso = fields["dob_e"].get_date().strftime("%Y-%m-%d")
            self.repo.update(it["id"], name, dob_iso,
                             fields["phone"].get(), fields["email"].get(), fields["note"].get())
            win.destroy(); self.render()

        ctk.CTkButton(win, text="💾 Save Changes", command=save, height=38,
                      corner_radius=14, fg_color=self.ACCENT,
                      hover_color="#9B59B6").pack(pady=6, padx=20, fill="x")
        ctk.CTkButton(win, text="Cancel", fg_color="#CCCCCC", text_color="#333",
                      hover_color="#BBBBBB", command=win.destroy,
                      height=34, corner_radius=14).pack(pady=2, padx=20, fill="x")

    # ── Bulk entry dialog ────────────────────────────────────────
    def open_bulk_dialog(self):
        win = ctk.CTkToplevel(self.root)
        win.title("Bulk Add Birthdays"); win.geometry("520x520"); _safe_grab(win)
        ctk.CTkLabel(win, text="✏️ Bulk Birthday Entry",
                     font=("Helvetica", 18, "bold"),
                     text_color="#7B2FBE").pack(pady=(16, 4))
        ctk.CTkLabel(win,
            text="One per line:  Name, YYYY-MM-DD, Phone (opt), Email (opt), Note (opt)",
            font=("Helvetica", 11), text_color=self.TEXT_MUTED
        ).pack(padx=14, pady=(0, 6))

        example = (
            "Alice Johnson, 1995-03-15, +91 9876543210, alice@email.com, Best friend\n"
            "Bob Smith, 1988-07-22\n"
            "Charlie Brown, 2000-12-01, +1-555-0101"
        )
        txt = tk.Text(win, height=14, font=("Courier", 11),
                      bg="#FDF6FF", fg="#2D2D2D", insertbackground="#7B2FBE",
                      relief="flat", padx=8, pady=8, wrap="word")
        txt.insert("1.0", example)
        txt.pack(fill="both", expand=True, padx=14, pady=6)

        result_lbl = ctk.CTkLabel(win, text="", font=("Helvetica", 12))
        result_lbl.pack(pady=4)

        def save():
            lines = txt.get("1.0", "end").strip().splitlines()
            added = skipped = 0
            for line in lines:
                line = line.strip()
                if not line or line.startswith("#"): continue
                parts = [p.strip() for p in line.split(",")]
                if len(parts) < 2: skipped += 1; continue
                name = parts[0]
                try:
                    dob_iso = parse_iso(parts[1]).strftime("%Y-%m-%d")
                except Exception:
                    skipped += 1; continue
                phone = parts[2] if len(parts) > 2 else ""
                email = parts[3] if len(parts) > 3 else ""
                note  = parts[4] if len(parts) > 4 else ""
                self.repo.add(name, dob_iso, phone, email, note)
                added += 1
            result_lbl.configure(text=f"✅ Added {added}   ⚠️ Skipped {skipped}",
                                  text_color="#27AE60" if skipped == 0 else "#E67E22")
            self.render()
            if added:
                win.after(1500, win.destroy)

        ctk.CTkButton(win, text="💾 Save All", command=save, height=38,
                      corner_radius=14, fg_color=self.ACCENT,
                      hover_color="#9B59B6").pack(pady=6, padx=14, fill="x")

    # ── Calendar ─────────────────────────────────────────────────
    def open_calendar(self):
        items = self.fetch_filtered()
        win = ctk.CTkToplevel(self.root)
        win.title("Birthday Calendar"); win.geometry("430x470"); _safe_grab(win)
        today = date.today()
        cal = Calendar(win, selectmode="none", date_pattern="yyyy-mm-dd",
                       year=today.year, month=today.month, day=today.day,
                       background="#C77DFF", foreground="white",
                       normalforeground="#2D2D2D", weekendforeground="#9B59B6")
        cal.pack(padx=10, pady=10, fill="both", expand=True)
        for it in items:
            try:
                cal.calevent_create(it["next"],
                                    f"{it['name']} ({it['age_turning']})", "bday")
            except Exception:
                pass
        try:
            cal.tag_config("bday", background="#FFD1E8", foreground="#7B2FBE")
        except Exception:
            pass

    # ── CSV export/import ────────────────────────────────────────
    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV files","*.csv")])
        if not path: return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["name","dob","phone","email","note"])
            for row in self.repo.list_all():
                w.writerow([row[1], row[2], row[3] or "", row[4] or "", row[5] or ""])
        messagebox.showinfo("Export ✅", "Birthdays exported successfully.")

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files","*.csv")])
        if not path: return
        added = skipped = 0
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            # flexible header aliases
            name_keys  = ["name","full_name","person","Name"]
            dob_keys   = ["dob","date_of_birth","birthday","DOB","date","Date"]
            phone_keys = ["phone","mobile","cell","Phone","Mobile"]
            email_keys = ["email","Email","e-mail"]
            note_keys  = ["note","notes","Note","Notes"]

            def gv(row, keys):
                for k in keys:
                    if k in row and row[k]: return row[k].strip()
                return ""

            for row in reader:
                name    = gv(row, name_keys)
                dob_raw = gv(row, dob_keys)
                if not name or not dob_raw: skipped += 1; continue
                try:
                    dob_iso = parse_iso(dob_raw).strftime("%Y-%m-%d")
                except Exception:
                    skipped += 1; continue
                self.repo.add(name, dob_iso,
                              gv(row, phone_keys), gv(row, email_keys), gv(row, note_keys))
                added += 1
        self.render()
        messagebox.showinfo("Import ✅", f"Imported {added} • Skipped {skipped}")

    # ── Personalised birthday card popup ────────────────────────
    def open_card_popup(self, it):
        win = ctk.CTkToplevel(self.root)
        win.title(f"🎴 Card for {it['name']}")
        win.geometry("520x400"); _safe_grab(win)

        # Canvas background
        canvas = tk.Canvas(win, width=520, height=400, highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        # pastel gradient bg
        for i in range(400):
            r = int(255 - i * 0.15)
            g = int(220 - i * 0.10)
            b = int(255)
            canvas.create_line(0, i, 520, i, fill=f"#{r:02x}{g:02x}{b:02x}")

        # confetti
        colors = ["#FF6B6B","#FFD166","#06D6A0","#4D96FF","#C77DFF","#FF9F1C"]
        for _ in range(80):
            x = random.randint(0, 520)
            y = random.randint(0, 400)
            s = random.randint(4, 9)
            canvas.create_oval(x, y, x+s, y+s, fill=random.choice(colors), outline="")

        # Avatar circle
        avc = avatar_color(it["name"])
        canvas.create_oval(200, 30, 320, 150, fill=avc, outline="white", width=4)
        canvas.create_text(260, 90, text=initials(it["name"]),
                           font=("Helvetica", 36, "bold"), fill="white")

        # Name
        canvas.create_text(260, 170,
                           text=f"Happy Birthday, {it['name']}! 🎉",
                           font=("Helvetica", 20, "bold"), fill="#5A00A0",
                           width=480, justify="center")

        # Sub-message
        age = it["age_turning"]
        msg = (
            f"You're turning {age} today! 🎂\n"
            f"May this year bring you joy, success,\n"
            f"and everything your heart desires! 🌟✨"
        )
        canvas.create_text(260, 250, text=msg,
                           font=("Helvetica", 13), fill="#3D0070",
                           width=460, justify="center")

        # Born
        canvas.create_text(260, 330,
                           text=f"Born: {it['dob'].strftime('%B %d, %Y')}",
                           font=("Helvetica", 11, "italic"), fill="#6600AA")

        # Share wish button
        def share():
            wish = (
                f"🎉🎂 Happy Birthday {it['name']}! 🎂🎉\n"
                f"Wishing you a wonderful {age}th birthday!\n"
                f"May all your dreams come true! 🌟"
            )
            self.root.clipboard_clear()
            self.root.clipboard_append(wish)
            messagebox.showinfo("Copied", "Personalised card message copied!")

        share_btn = tk.Button(win, text="📋 Copy Wish", command=share,
                              bg="#C77DFF", fg="white",
                              font=("Helvetica", 12, "bold"),
                              relief="flat", padx=14, pady=6, cursor="hand2")
        canvas.create_window(260, 374, window=share_btn)

    # ── Startup tasks ────────────────────────────────────────────
    def _startup_tasks(self):
        threading.Thread(target=self._notifications, daemon=True).start()

    def _notifications(self):
        items = self._enrich(self.repo.list_all())
        today = [it for it in items if it["days_left"] == 0]
        soon  = [it for it in items if 1 <= it["days_left"] <= 7]

        if today:
            self._play_sound()
            if _PLYER:
                try:
                    plyer_notify.notify(
                        title="🎉 Birthday Today!",
                        message=", ".join(it["name"] for it in today),
                        timeout=6)
                except Exception: pass
            self.root.after(500, lambda: self._show_confetti_multi(today))

        if soon and _PLYER:
            try:
                plyer_notify.notify(
                    title="⏳ Upcoming Birthdays",
                    message=", ".join(f"{it['name']} ({it['days_left']}d)" for it in soon),
                    timeout=5)
            except Exception: pass

    def _play_sound(self):
        if _PYGAME and os.path.exists("alert.mp3"):
            try:
                pygame.mixer.music.load("alert.mp3")
                pygame.mixer.music.play()
            except Exception: pass

    def _show_confetti_multi(self, today_items):
        names = ", ".join(it["name"] for it in today_items)
        self._confetti_window(names)

    def _confetti_window(self, names: str):
        top = ctk.CTkToplevel(self.root)
        top.title("🎉 Celebrate!")
        top.geometry("600x430+80+80")

        canvas = tk.Canvas(top, width=600, height=430, bg="#E9F7FF",
                           highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        tk.Label(top, text=f"🎉  Happy Birthday, {names}!",
                 font=("Helvetica", 20, "bold"),
                 bg="#E9F7FF", fg="#7B2FBE").place(relx=0.5, rely=0.1, anchor="n")

        tk.Label(top, text="Wishing you a day as wonderful as you are! 🎂🌟",
                 font=("Helvetica", 13),
                 bg="#E9F7FF", fg="#555").place(relx=0.5, rely=0.22, anchor="n")

        COLORS = ["#FF6B6B","#FFD166","#06D6A0","#4D96FF","#C77DFF","#FF9F1C"]
        pieces = []
        for _ in range(150):
            x = random.randint(0, 600)
            y = random.randint(-430, 0)
            s = random.randint(4, 11)
            c = random.choice(COLORS)
            shape = canvas.create_rectangle(x, y, x+s, y+s, fill=c, outline=c)
            speed = random.uniform(1.5, 4.0)
            pieces.append([shape, speed])

        def tick():
            for p in pieces:
                canvas.move(p[0], 0, p[1])
                x1, y1, x2, y2 = canvas.coords(p[0])
                if y1 > 440:
                    nx = random.randint(-280, 280)
                    canvas.move(p[0], -x1 + 300 + nx, -y1 - random.randint(10, 430))
            top.after(18, tick)

        tick()
        top.after(8000, top.destroy)


# ── Entry point ──────────────────────────────────────────────────
if __name__ == "__main__":
    ensure_db()
    root = ctk.CTk()
    app = BirthdayApp(root)
    root.mainloop()
