"""CLI trigger for outbound calls.

Usage:
  python scripts/trigger_outbound.py --drive-id cognizant-genc
  python scripts/trigger_outbound.py --drive-id cognizant-genc --csv data/outbound_list.csv

With no Twilio keys this prints a clear dry-run message, logs the jobs
as dry_run, and dials nothing. Re-running the same command skips the
duplicates (same phone + drive + date) instead of calling twice.
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db
from app.data_loader import find_drive, load_drives, load_outbound_list, load_students
from app.outbound import create_jobs, run_outbound_batch


def main():
    parser = argparse.ArgumentParser(description="Trigger outbound placement-drive calls")
    parser.add_argument("--drive-id", default="cognizant-genc")
    parser.add_argument("--csv", default=None, help="CSV with phone,student_roll,drive_id")
    args = parser.parse_args()

    db.init_db()
    drives = load_drives()
    drive = find_drive(drives, args.drive_id)
    if drive is None:
        print(f"ERROR: unknown drive_id: {args.drive_id}")
        print("Known drives:", ", ".join(d["drive_id"] for d in drives))
        raise SystemExit(1)

    rows = load_outbound_list(args.csv) if args.csv else load_outbound_list()
    rows = [r for r in rows if not r.get("drive_id") or r["drive_id"] == args.drive_id]

    conn = db.get_connection()
    try:
        created, skipped = create_jobs(conn, rows, args.drive_id, drive["date"])
    finally:
        conn.close()

    if not config.TWILIO_CONFIGURED:
        print("Twilio not configured (no TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / "
              "TWILIO_PHONE_NUMBER in .env) — dry-run only, nothing will be dialled.")
    print(f"Drive: {drive['company']} on {drive['date']} | "
          f"new jobs: {len(created)} | skipped duplicates: {len(skipped)}")
    for s in skipped:
        print(f"  skipped duplicate: {s['phone']} ({s['reason']})")

    students_by_phone = {s["phone"]: s for s in load_students()}
    results = asyncio.run(run_outbound_batch(created, students_by_phone))
    for job_id, status in results:
        print(f"  {job_id}: {status}")


if __name__ == "__main__":
    main()
