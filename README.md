# 🎂 Smart Birthday Reminder

> A beautiful, feature-rich desktop birthday manager built with Python & CustomTkinter — never miss a birthday again.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)
![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-purple?style=flat-square)
![SQLite](https://img.shields.io/badge/Storage-SQLite-lightblue?style=flat-square&logo=sqlite)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey?style=flat-square)

---

## ✨ Features

| Feature | Description |
|---|---|
| 🧑‍🤝‍🧑 **Avatar Cards** | Large tiles with coloured initials and birthday countdown |
| 📊 **Age Progress Bar** | Visual bar showing how far through the year each person is |
| ✏️ **Full CRUD** | Add, edit, and delete entries with a clean dialog UI |
| 📋 **Bulk Entry** | Paste multiple birthdays at once in plain text |
| 📅 **Calendar View** | Visual month calendar with birthday events highlighted |
| 🔍 **Live Search** | Filter by name, phone, or email instantly |
| 🗂️ **Filter Modes** | View All, Upcoming (30 days), or Today's birthdays |
| 🔔 **Desktop Notifications** | OS-level alerts on startup for today and upcoming (7 days) |
| 🔊 **Sound Alert** | Plays `alert.mp3` when it's someone's birthday today |
| 💚 **WhatsApp Wish** | One-click opens WhatsApp with a pre-filled birthday message |
| 📋 **Copy Wish** | Copies a personalised birthday message to clipboard |
| 🎴 **Birthday Card Popup** | Animated confetti card with personalised message |
| ⬆️ **CSV Export** | Export all contacts to a standard CSV file |
| ⬇️ **CSV Import** | Import from CSV with flexible column header detection |
| 📝 **Notes** | Add a personal note to each contact (e.g. "Best friend 🌟") |

---

## 📸 Preview

```
┌─────────────────────────────────────────────────────┐
│  🎂  Smart Birthday Reminder              12 contacts│
├─────────────────────────────────────────────────────┤
│  🔍 Search name / phone / email                      │
│  [＋ Add] [✏️ Bulk] [📅 Calendar] [⬆ Export] [⬇ Import]│
│  [  All 📋  ] [ Upcoming 30d ⏳ ] [  Today 🎉  ]    │
├─────────────────────────────────────────────────────┤
│ ╭─────────────────────────────────────────────────╮ │
│ │  🟣  Alice Johnson          Turning 30         | │
│ │  AJ  🗓 March 15, 1995  •  Turning 30           │ │
│ │      ⏳ 15 days to go                           │ │
│ │      📞 +91 9876543210  ✉️ alice@email.com       │ │
│ │      Year progress: 72% ████████████░░░░        │ │
│ │      [✏️] [🗑] [📋 Wish] [💚 WhatsApp] [🎴 Card] │ │
│ ╰─────────────────────────────────────────────────╯ │
└─────────────────────────────────────────────────────┘
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10 or higher
- pip

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/smart-birthday-reminder.git
cd smart-birthday-reminder
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv

# Activate — Linux / macOS
source .venv/bin/activate

# Activate — Windows
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the app

```bash
python3 app.py
```

---

## 📦 Dependencies

```txt
customtkinter>=5.2.0
tkcalendar>=1.6.1
plyer>=2.1.0
pygame>=2.6.0
Pillow>=10.0.0
```

Save this as `requirements.txt` or install manually:

```bash
pip install customtkinter tkcalendar plyer pygame Pillow
```

---

## 🗂️ Project Structure

```
smart-birthday-reminder/
│
├── app.py              # Main application (all-in-one)
├── birthdays.db        # SQLite database (auto-created on first run)
├── alert.mp3           # Birthday sound alert (optional, add your own)
├── requirements.txt    # Python dependencies
└── README.md           # You are here
```

---

## 📋 Usage Guide

### Adding a Birthday

Click **＋ Add** → fill in the name, date of birth, and optional phone/email/note → click **Save**.

### Bulk Adding Birthdays

Click **✏️ Bulk** → paste entries in this format (one per line):

```
Name, YYYY-MM-DD, Phone (optional), Email (optional), Note (optional)
```

**Example:**
```
Alice Johnson, 1995-03-15, +91 9876543210, alice@email.com, Best friend
Bob Smith, 1988-07-22
Charlie Brown, 2000-12-01, +1-555-0101
```

### Importing from CSV

Click **⬇ Import** and select a `.csv` file. The importer accepts flexible column headers:

| Field | Accepted Headers |
|---|---|
| Name | `name`, `full_name`, `person` |
| Date of Birth | `dob`, `date_of_birth`, `birthday`, `date` |
| Phone | `phone`, `mobile`, `cell` |
| Email | `email`, `e-mail` |
| Note | `note`, `notes` |

### WhatsApp Wishing

Each card has a **💚 WhatsApp** button. It opens WhatsApp Web (or the app) with a pre-filled message. Requires a phone number saved in international format (e.g. `+91 9876543210`).

### Sound Alert

Place any `.mp3` file named `alert.mp3` in the project folder. It will play automatically on startup when someone has a birthday today.

---

## 🗃️ Database Schema

The app uses a local SQLite database (`birthdays.db`) with the following schema:

```sql
CREATE TABLE birthdays (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    dob         TEXT    NOT NULL,       -- ISO format: YYYY-MM-DD
    phone       TEXT,
    email       TEXT,
    note        TEXT,
    created_at  TEXT    DEFAULT CURRENT_TIMESTAMP
);
```

The database is created automatically on first launch. No setup required.

---

## 🐛 Troubleshooting

### `grab failed: window not viewable`
This was a known bug fixed in v2.0. Make sure you are using the latest `app.py`. The fix uses a `_safe_grab()` helper that waits for the window to be fully rendered before calling `grab_set()`.

### Desktop notifications not working
Install `plyer`:
```bash
pip install plyer
```
On Linux, also ensure `libnotify` is installed:
```bash
sudo apt install libnotify-bin
```

### Sound not playing
- Ensure `alert.mp3` is in the same directory as `app.py`.
- Install pygame: `pip install pygame`
- On Linux/WSL, audio support may require PulseAudio or PipeWire to be running.

### `tkcalendar` not found
```bash
pip install tkcalendar
```

### App is slow to open popups on WSL
This is a WSL display latency issue. The `_safe_grab()` helper with a 50ms retry handles this gracefully.

---

## 🗺️ Roadmap

- [ ] Dark mode toggle
- [ ] Recurring reminders via system scheduler (cron / Task Scheduler)
- [ ] Photo avatars (upload a contact picture)
- [ ] Email wish sender (SMTP integration)
- [ ] Birthday statistics dashboard
- [ ] Android companion export (`.ics` calendar file)
- [ ] Multi-language support

---

## 🤝 Contributing

Contributions are welcome! To get started:

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m "Add my feature"`
4. Push: `git push origin feature/my-feature`
5. Open a Pull Request

Please keep code style consistent and test on both Windows and Linux before submitting.

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgements

- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) — modern Tkinter UI framework
- [tkcalendar](https://github.com/j4321/tkcalendar) — calendar widget
- [plyer](https://github.com/kivy/plyer) — cross-platform desktop notifications
- [pygame](https://www.pygame.org/) — audio playback

---

<p align="center">Made with ❤️ and Python &nbsp;•&nbsp; Never miss a birthday again 🎂</p>
