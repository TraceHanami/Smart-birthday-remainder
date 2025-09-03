🎂 Smart Birthday Reminder

A desktop application built with Python, CustomTkinter, and SQLite to help you keep track of birthdays in a fun and interactive way.

It features a modern UI, birthday notifications, calendar view, CSV import/export, and even a confetti celebration when it’s someone’s special day! 🎉

✨ Features

📅 Birthday Management: Add, delete, and search birthdays

🗂️ SQLite Storage: Local database to store all birthdays

🎨 Modern UI: Built using CustomTkinter

📆 Calendar View: Visualize birthdays with tkcalendar

🔔 Desktop Notifications: Get notified for birthdays today and in the upcoming week (via plyer)

🎉 Confetti Celebration: Fun popup animation when it's someone’s birthday

📤 Export / 📥 Import CSV: Backup or bulk add birthdays

📝 Clipboard Wishes: One-click copy of a birthday greeting
🛠️ Installation
1. Clone the Repository
git clone https://github.com/TraceHanami/Smart-birthday-remainder.git
cd Smart-birthday-remainder

2. Create a Virtual Environment (Optional but recommended)
python -m venv venv
source venv/bin/activate   # On Linux/Mac
venv\Scripts\activate      # On Windows

3. Install Dependencies
pip install -r requirements.txt


If you don’t have a requirements.txt yet, here’s the list of required packages:

customtkinter
tkcalendar
plyer
pillow

🚀 Usage

Run the application with:

python smart_birthday_reminder.py

🎯 Key Actions in the App

+ Add → Add a new birthday

Calendar → See birthdays on a calendar

Export CSV → Save all birthdays to a .csv file

Import CSV → Import birthdays from an existing .csv file

Search bar → Find birthdays by name, phone, or email
💾 Database

Uses a local SQLite database (birthdays.db).

Stores: id, name, dob, phone, email, and created_at.

📤 Example CSV Format
name,dob,phone,email
Alice,1995-03-15,1234567890,alice@example.com
Bob,2000-07-21,,bob@example.com

🤝 Contributing

Fork the repo

Create your feature branch (git checkout -b feature-name)

Commit changes (git commit -m "Add new feature")

Push to branch (git push origin feature-name)

Open a Pull Request

📜 License

This project is licensed under the MIT License.

Today 🎉 → Show birthdays happening today

Upcoming (30d) → Show birthdays coming in the next 30 days
