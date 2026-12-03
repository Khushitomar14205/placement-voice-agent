"""Caller verification. Rule: NO personal details before verification.

A caller is verified only when BOTH match a mock student record:
  1. roll number (exact), and
  2. branch (case-insensitive, "CSE-AI&ML" also accepts "CSE AI ML" / "AI ML").
"""
from .data_loader import find_student_by_roll


def normalise_branch(branch):
    """'CSE-AI&ML' -> 'cse aiml'; 'AI & ML' -> 'ai ml'."""
    text = str(branch or "").lower()
    for ch in "-_&":
        text = text.replace(ch, " ")
    return " ".join(text.split())


def branches_match(a, b):
    na, nb = normalise_branch(a), normalise_branch(b)
    if na == nb:
        return True
    # "cse aiml" should match "cse ai ml" (with/without the '&' split).
    if na.replace(" ", "") == nb.replace(" ", ""):
        return True
    # A caller saying just "CSE" for a CSE-AI&ML student is the same
    # department family (real call, 3 Dec 2026: "See." = spelled-out
    # "C S E" from a CSE-AI&ML caller). The student's branch starting
    # with the given branch matches — but NOT the other way round: a
    # pure-CSE student claiming "CSE AI ML" must still fail.
    return na.startswith(nb)


def verify_caller(students, roll_no, branch):
    """Return the student dict if roll + branch both match, else None."""
    if not roll_no or not branch:
        return None
    student = find_student_by_roll(students, roll_no)
    if student is None:
        return None
    if not branches_match(student["branch"], branch):
        return None
    return student
