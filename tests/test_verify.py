"""Tests for caller verification (app/verify.py)."""
from app.data_loader import load_students
from app.verify import branches_match, verify_caller

STUDENTS = load_students()


def test_correct_roll_and_branch_verifies():
    student = verify_caller(STUDENTS, "2024001", "CSE-AI&ML")
    assert student is not None and student["name"] == "Aarav Sharma"


def test_branch_spelling_variants_match():
    assert verify_caller(STUDENTS, "2024001", "CSE AI ML") is not None
    assert verify_caller(STUDENTS, "2024001", "cse ai & ml") is not None
    assert branches_match("CSE-AI&ML", "CSE AI ML") is True


def test_wrong_branch_fails():
    assert verify_caller(STUDENTS, "2024001", "ECE") is None


def test_cse_matches_cse_aiml_student_but_not_the_reverse():
    """Real call, 3 Dec 2026: a CSE-AI&ML caller spelled "C S E" (heard as
    "See."). Saying just "CSE" verifies them; a pure-CSE student claiming
    "CSE AI ML" must still fail."""
    assert verify_caller(STUDENTS, "2024002", "CSE") is not None  # Ananya, CSE-AI&ML
    assert branches_match("CSE-AI&ML", "CSE") is True
    assert verify_caller(STUDENTS, "2024003", "CSE AI ML") is None  # Rohan, pure CSE
    assert branches_match("CSE", "CSE-AI&ML") is False


def test_wrong_roll_fails():
    assert verify_caller(STUDENTS, "2024999", "CSE-AI&ML") is None


def test_missing_roll_or_branch_fails():
    assert verify_caller(STUDENTS, "", "CSE-AI&ML") is None
    assert verify_caller(STUDENTS, "2024001", "") is None
