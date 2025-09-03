# smart_birthday_reminder.py
# ------------------------------------------------------------
# Minor Engineering Project: Smart Birthday Reminder
# Features: CustomTkinter UI, SQLite storage, Calendar view,
# Desktop notifications, Confetti popup, CSV import/export
# ------------------------------------------------------------

import os
import csv
import random
import sqlite3
from datetime import datetime, date, timedelta

import customtkinter as ctk
from tkinter import messagebox, filedialog
from tkcalendar import Calendar, DateEntry
from plyer import notification
from PIL import Image, ImageTk  # (Used if you later add avatars)

DB_FILE = "birthdays.db"

# ---------------------------- Utilities ----------------------------
def ensure_db():
    """Create SQLite DB and table if not exists."""
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS birthdays (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            dob TEXT NOT NULL,       -- ISO 'YYYY-MM-DD'
            phone TEXT,
            email TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


def iso(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def parse_iso(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def next_bday_on(dob: date, ref: date) -> date:
    """Next birthday date after/on ref."""
    this_year = dob.replace(year=ref.year)
    return this_year if this_year >= ref else this_year.replace(year=ref.year + 1)


def age_on(dob: date, on: date) -> int:
    years = on.year - dob.year
    had = (on.month, on.day) >= (dob.month, dob.day)
    return years if had else years - 1


# ---------------------------- Data Layer ----------------------------
class Repo:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path
        ensure_db()

    def add(self, name, dob_iso, phone, email):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO birthdays(name, dob, phone, email) VALUES(?,?,?,?)",
            (name.strip(), dob_iso, phone.strip(), email.strip()),
        )
        conn.commit()
        conn.close()

    def delete(self, row_id):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("DELETE FROM birthdays WHERE id=?", (row_id,))
        conn.commit()
        conn.close()

    def list_all(self):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, dob, phone, email FROM birthdays ORDER BY name COLLATE NOCASE"
        )
        rows = cur.fetchall()
        conn.close()
        return rows

    def search(self, q: str):
        q = f"%{q.strip()}%"
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, name, dob, phone, email
            FROM birthdays
            WHERE name LIKE ? OR phone LIKE ? OR email LIKE ?
            ORDER BY name COLLATE NOCASE
            """,
            (q, q, q),
        )
        rows = cur.fetchall()
        conn.close()
        return rows


# ---------------------------- UI ----------------------------
class BirthdayApp:
    def __init__(self, root):
        self.root = root
        self.repo = Repo()
        self.mode = "all"  # 'all' | 'upcoming' | 'today'
        self.search_text = ctk.StringVar()

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.root.title("🎂 Smart Birthday Reminder")
        self.root.geometry("480x720")

        # Header
        header = ctk.CTkFrame(self.root, fg_color="#ffffff")
        header.pack(fill="x")
        ctk.CTkLabel(
            header, text="Smart Birthday Reminder", font=("Arial Rounded MT Bold", 22)
        ).pack(pady=12)

        # Top controls
        top = ctk.CTkFrame(self.root, corner_radius=16, fg_color="#EAF3FF")
        top.pack(fill="x", padx=12, pady=(4, 10))
        # search
        search_entry = ctk.CTkEntry(
            top, textvariable=self.search_text, placeholder_text="Search name / phone / email"
        )
        search_entry.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        search_entry.bind("<KeyRelease>", lambda e: self.render())
        top.grid_columnconfigure(0, weight=1)

        # buttons row
        btn_row = ctk.CTkFrame(top, fg_color="transparent")
        btn_row.grid(row=1, column=0, padx=8, pady=(0, 10), sticky="ew")
        btn_row.grid_columnconfigure((0, 1, 2, 3), weight=1)

        ctk.CTkButton(btn_row, text="+ Add", command=self.open_add_dialog).grid(
            row=0, column=0, padx=6
        )
        ctk.CTkButton(btn_row, text="Calendar", command=self.open_calendar).grid(
            row=0, column=1, padx=6
        )
        ctk.CTkButton(btn_row, text="Export CSV", command=self.export_csv).grid(
            row=0, column=2, padx=6
        )
        ctk.CTkButton(btn_row, text="Import CSV", command=self.import_csv).grid(
            row=0, column=3, padx=6
        )

        # filter row
        filter_row = ctk.CTkFrame(top, fg_color="transparent")
        filter_row.grid(row=2, column=0, padx=8, pady=(0, 12), sticky="ew")
        filter_row.grid_columnconfigure((0, 1, 2), weight=1)
        self.all_btn = ctk.CTkButton(
            filter_row, text="All", command=lambda: self.set_mode("all")
        )
        self.upcoming_btn = ctk.CTkButton(
            filter_row, text="Upcoming (30d)", command=lambda: self.set_mode("upcoming")
        )
        self.today_btn = ctk.CTkButton(
            filter_row, text="Today 🎉", command=lambda: self.set_mode("today")
        )
        self.all_btn.grid(row=0, column=0, padx=6)
        self.upcoming_btn.grid(row=0, column=1, padx=6)
        self.today_btn.grid(row=0, column=2, padx=6)

        # Scrollable list area
        self.list_frame = ctk.CTkScrollableFrame(
            self.root, corner_radius=16, fg_color="#ffffff"
        )
        self.list_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # First render & notifications
        self.render()
        self.notify_today_and_upcoming()
        self.show_confetti_if_needed()

    # ---------- Actions ----------
    def set_mode(self, mode):
        self.mode = mode
        self.render()

    def fetch_filtered(self):
        q = self.search_text.get().strip()
        data = self.repo.search(q) if q else self.repo.list_all()
        today = date.today()

        # add computed fields
        items = []
        for _id, name, dob_iso, phone, email in data:
            dob = parse_iso(dob_iso)
            nxt = next_bday_on(dob, today)
            left = (nxt - today).days
            items.append(
                {
                    "id": _id,
                    "name": name,
                    "dob": dob,
                    "dob_iso": dob_iso,
                    "phone": phone or "",
                    "email": email or "",
                    "next": nxt,
                    "days_left": left,
                    "age_turning": age_on(dob, nxt),
                }
            )

        if self.mode == "upcoming":
            items = [it for it in items if 0 <= it["days_left"] <= 30]
        elif self.mode == "today":
            items = [it for it in items if it["days_left"] == 0]

        # Sort by "next birthday"
        items.sort(key=lambda x: (x["days_left"], x["name"].lower()))
        return items

    def render(self):
        # Clear
        for w in self.list_frame.winfo_children():
            w.destroy()

        items = self.fetch_filtered()
        if not items:
            empty = ctk.CTkLabel(
                self.list_frame,
                text="No entries. Click “+ Add” to create your first birthday.",
                text_color="gray",
            )
            empty.pack(pady=20)
            return

        for it in items:
            self.render_card(it)

    def render_card(self, it):
        card = ctk.CTkFrame(self.list_frame, corner_radius=18, fg_color="#FDF1F7")
        card.pack(fill="x", padx=8, pady=8)

        # Left block text
        name_lbl = ctk.CTkLabel(
            card, text=it["name"], font=("Arial Rounded MT Bold", 16)
        )
        name_lbl.grid(row=0, column=0, sticky="w", padx=14, pady=(10, 0))

        info = f"🎂 {it['dob'].strftime('%B %d')}  •  Turning {it['age_turning']}"
        ctk.CTkLabel(card, text=info, text_color="gray").grid(
            row=1, column=0, sticky="w", padx=14
        )

        days_text = (
            "🎉 Today!" if it["days_left"] == 0 else f"⏳ {it['days_left']} days left"
        )
        ctk.CTkLabel(card, text=days_text).grid(row=2, column=0, sticky="w", padx=14, pady=(0, 10))

        contact_line = []
        if it["phone"]:
            contact_line.append(f"📞 {it['phone']}")
        if it["email"]:
            contact_line.append(f"✉️ {it['email']}")
        if contact_line:
            ctk.CTkLabel(card, text="   ".join(contact_line), text_color="#444444").grid(
                row=3, column=0, sticky="w", padx=14, pady=(0, 10)
            )

        # Right side buttons
        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=0, column=1, rowspan=4, padx=10, pady=10, sticky="e")
        ctk.CTkButton(
            btns, text="Delete", fg_color="#FF6B6B", hover_color="#ff5252",
            command=lambda _id=it["id"], name=it["name"]: self.delete_entry(_id, name)
        ).pack(padx=4, pady=4)
        ctk.CTkButton(
            btns, text="Wish 🎈", command=lambda name=it["name"]: self.copy_wish(name)
        ).pack(padx=4, pady=4)

        card.grid_columnconfigure(0, weight=1)

    def copy_wish(self, name):
        text = f"Happy Birthday, {name}! 🎉🎂 Wishing you a fantastic year ahead!"
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Copied", "Birthday wish copied to clipboard!")

    def delete_entry(self, row_id, name):
        if messagebox.askyesno("Confirm", f"Delete {name}'s birthday?"):
            self.repo.delete(row_id)
            self.render()

    # ---------- Add Dialog ----------
    def open_add_dialog(self):
        win = ctk.CTkToplevel(self.root)
        win.title("Add Birthday")
        win.geometry("360x360")
        win.grab_set()

        frm = ctk.CTkFrame(win, corner_radius=16, fg_color="#FFFFFF")
        frm.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(frm, text="Name").pack(anchor="w", padx=12, pady=(12, 2))
        name_e = ctk.CTkEntry(frm, placeholder_text="Person's name")
        name_e.pack(fill="x", padx=12)

        ctk.CTkLabel(frm, text="DOB").pack(anchor="w", padx=12, pady=(12, 2))
        # DateEntry (tkcalendar)
        dob_e = DateEntry(frm, date_pattern="yyyy-mm-dd", background="white")
        dob_e.pack(fill="x", padx=12, pady=(0, 6))

        ctk.CTkLabel(frm, text="Phone").pack(anchor="w", padx=12, pady=(8, 2))
        phone_e = ctk.CTkEntry(frm, placeholder_text="Optional")
        phone_e.pack(fill="x", padx=12)

        ctk.CTkLabel(frm, text="Email").pack(anchor="w", padx=12, pady=(8, 2))
        email_e = ctk.CTkEntry(frm, placeholder_text="Optional")
        email_e.pack(fill="x", padx=12)

        def save():
            name = name_e.get().strip()
            dob_iso = dob_e.get_date().strftime("%Y-%m-%d")
            phone = phone_e.get().strip()
            email = email_e.get().strip()
            if not name:
                messagebox.showerror("Invalid", "Name is required.")
                return
            try:
                # validate
                _ = parse_iso(dob_iso)
            except Exception:
                messagebox.showerror("Invalid", "DOB must be a valid date.")
                return
            self.repo.add(name, dob_iso, phone, email)
            win.destroy()
            self.render()

        ctk.CTkButton(frm, text="Save", command=save).pack(pady=14)
        ctk.CTkButton(frm, text="Cancel", fg_color="#AAAAAA", command=win.destroy).pack()

    # ---------- Calendar ----------
    def open_calendar(self):
        items = self.fetch_filtered()
        win = ctk.CTkToplevel(self.root)
        win.title("Birthday Calendar")
        win.geometry("420x460")
        win.grab_set()

        today = date.today()
        cal = Calendar(win, selectmode="none", date_pattern="yyyy-mm-dd",
                       year=today.year, month=today.month, day=today.day)
        cal.pack(padx=10, pady=10, fill="both", expand=True)

        for it in items:
            ev_date = it["next"]
            label = f"{it['name']} ({it['age_turning']})"
            try:
                cal.calevent_create(ev_date, label, "bday")
            except Exception:
                pass
        try:
            cal.tag_config("bday", background="#FFD1E8", foreground="black")
        except Exception:
            pass

    # ---------- CSV ----------
    def export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")]
        )
        if not path:
            return
        rows = self.repo.list_all()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["name", "dob", "phone", "email"])
            for _id, name, dob, phone, email in rows:
                w.writerow([name, dob, phone or "", email or ""])
        messagebox.showinfo("Export", "Exported to CSV successfully.")

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        added = 0
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                name = (row.get("name") or "").strip()
                dob = (row.get("dob") or "").strip()
                phone = (row.get("phone") or "").strip()
                email = (row.get("email") or "").strip()
                if not name or not dob:
                    continue
                try:
                    _ = parse_iso(dob)
                    self.repo.add(name, dob, phone, email)
                    added += 1
                except Exception:
                    continue
        self.render()
        messagebox.showinfo("Import", f"Imported {added} contacts.")

    # ---------- Notifications & Confetti ----------
    def notify_today_and_upcoming(self):
        """OS notifications for today and next 7 days."""
        try:
            items = self.fetch_filtered()
            today = [it for it in items if it["days_left"] == 0]
            soon = [it for it in items if 1 <= it["days_left"] <= 7]
            if today:
                names = ", ".join(it["name"] for it in today)
                notification.notify(
                    title="🎉 Birthday Today!",
                    message=f"Wish: {names}",
                    timeout=5,
                )
            if soon:
                names = ", ".join(f"{it['name']}({it['days_left']}d)" for it in soon)
                notification.notify(
                    title="Upcoming Birthdays",
                    message=names,
                    timeout=5,
                )
        except Exception:
            # Ignore if notifications not supported on the platform
            pass

    def show_confetti_if_needed(self):
        items = self.fetch_filtered()
        today = [it for it in items if it["days_left"] == 0]
        if today:
            names = ", ".join(it["name"] for it in today)
            self.open_confetti(names)

    def open_confetti(self, names: str):
        # Simple falling confetti animation
        top = ctk.CTkToplevel(self.root)
        top.title("🎉 Celebrate!")
        top.geometry("600x420+80+80")
        top.grab_set()

        # use classic Tk canvas for animation
        import tkinter as tk
        canvas = tk.Canvas(top, width=600, height=420, bg="#E9F7FF", highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        title = tk.Label(
            top, text=f"🎉 It's {names}'s Birthday!", font=("Arial Rounded MT Bold", 20),
            bg="#E9F7FF"
        )
        title.place(relx=0.5, rely=0.08, anchor="n")

        confetti = []
        colors = ["#FF6B6B", "#FFD166", "#06D6A0", "#4D96FF", "#C77DFF", "#FF9F1C"]

        for _ in range(120):
            x = random.randint(0, 600)
            y = random.randint(-420, 0)
            size = random.randint(4, 10)
            col = random.choice(colors)
            shape = canvas.create_rectangle(x, y, x + size, y + size, fill=col, outline=col)
            speed = random.uniform(1.2, 3.4)
            confetti.append((shape, speed))

        def tick():
            for i, (shape, speed) in enumerate(confetti):
                canvas.move(shape, 0, speed)
                x1, y1, x2, y2 = canvas.coords(shape)
                if y1 > 440:
                    # reset to top
                    dx = random.randint(-280, 280)
                    canvas.move(shape, -x1 + 300 + dx, -y1 - random.randint(10, 420))
            top.after(20, tick)

        tick()
        # auto-close in ~7 seconds
        top.after(7000, top.destroy)


# ---------------------------- Main ----------------------------
if __name__ == "__main__":
    ensure_db()
    root = ctk.CTk()
    app = BirthdayApp(root)
    root.mainloop() 