"""Create the SQLite database and print how many mock records loaded.

Usage: python scripts/seed_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import db
from app.data_loader import load_drives, load_faq, load_students

if __name__ == "__main__":
    db.init_db()
    students = load_students()
    drives = load_drives()
    faq = load_faq()
    print(f"Database ready. Mock students: {len(students)}, "
          f"mock drives: {len(drives)}, FAQ entries: {len(faq)}")
