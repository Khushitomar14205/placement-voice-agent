"""Load the MOCK data files. All data is fictional, for the demo only.

students.csv — 30 mock students. drives.csv — 6 mock drives.
faq.json — 12 Q&As, each with an English and a Hindi answer.
"""
import csv
import json
from pathlib import Path

from . import config


def _read_csv(name):
    """Read a CSV, skipping '#' comment lines (the MOCK-data headers)."""
    path = config.DATA_DIR / name
    with open(path, newline="", encoding="utf-8") as f:
        lines = [line for line in f if not line.startswith("#")]
    return list(csv.DictReader(lines))


def load_students():
    return _read_csv("students.csv")


def load_drives():
    return _read_csv("drives.csv")


def load_faq():
    with open(config.DATA_DIR / "faq.json", encoding="utf-8") as f:
        return json.load(f)


def find_student_by_roll(students, roll_no):
    """Exact roll-number match, ignoring case and spaces."""
    wanted = str(roll_no).strip().upper()
    for s in students:
        if str(s["roll_no"]).strip().upper() == wanted:
            return s
    return None


def find_student_by_phone(students, phone):
    digits = "".join(c for c in str(phone) if c.isdigit())[-10:]
    for s in students:
        s_digits = "".join(c for c in s["phone"] if c.isdigit())[-10:]
        if s_digits and s_digits == digits:
            return s
    return None


def find_drive(drives, drive_id):
    for d in drives:
        if d["drive_id"].strip().lower() == str(drive_id).strip().lower():
            return d
    return None


def load_outbound_list(path=None):
    path = Path(path) if path else config.DATA_DIR / "outbound_list.csv"
    with open(path, newline="", encoding="utf-8") as f:
        lines = [line for line in f if not line.startswith("#")]
    return list(csv.DictReader(lines))
