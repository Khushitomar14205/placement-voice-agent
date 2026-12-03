"""Tests for the rule-based dialogue engine (app/dialogue.py)."""
import pytest

from app.data_loader import load_drives, load_faq, load_students
from app.dialogue import (CallState, check_eligibility, detect_language,
                          extract_branch, handle_turn)

STUDENTS = load_students()
DRIVES = load_drives()
FAQ = load_faq()


def new_state(drive_id="cognizant-genc", is_outbound=False):
    return CallState("test-call", drive_id=drive_id, is_outbound=is_outbound)


def verified_state(roll="2024001", branch="CSE AI ML"):
    state = new_state()
    reply, intent, _ = handle_turn(state, f"roll {roll} branch {branch}", STUDENTS, DRIVES, FAQ)
    assert state.verified, reply
    return state


def test_hindi_detected_from_devanagari():
    assert detect_language("मुझे venue बताइए") == "hi"


def test_hindi_detected_from_hinglish_words():
    assert detect_language("Mujhe venue batayein") == "hi"


def test_english_detected():
    assert detect_language("When is the Cognizant drive?") == "en"


def test_greeting_asks_for_verification():
    state = new_state()
    reply, intent, _ = handle_turn(state, "Hello", STUDENTS, DRIVES, FAQ)
    assert "roll number" in reply.lower()
    assert not state.verified


def test_greeting_gives_no_example_roll():
    """Khushi's fix (2 Dec): the intro must NOT give an example roll/branch —
    a caller may just repeat the example instead of giving their own."""
    state = new_state()
    reply, _, _ = handle_turn(state, "Hello", STUDENTS, DRIVES, FAQ)
    assert "for example" not in reply.lower()
    assert "2024001" not in reply
    state_hi = new_state()
    reply_hi, _, lang_hi = handle_turn(state_hi, "Namaste", STUDENTS, DRIVES, FAQ)
    assert lang_hi == "hi"
    assert "jaise" not in reply_hi.lower()
    assert "2024001" not in reply_hi


def test_personal_details_blocked_before_verification():
    """Asking CTC before verifying must NOT reveal the CTC number."""
    state = new_state()
    reply, intent, _ = handle_turn(state, "What is the CTC?", STUDENTS, DRIVES, FAQ)
    assert "4.50" not in reply and "4.5" not in reply
    assert intent in ("verify_prompt", "verify_fail")


def test_verification_succeeds_with_roll_and_branch():
    state = verified_state()
    assert state.student["name"] == "Aarav Sharma"


def test_eligibility_yes_for_eligible_student():
    state = verified_state("2024001", "CSE AI ML")  # Aarav, CGPA 8.81, CSE-AI&ML
    reply, intent, _ = handle_turn(state, "Am I eligible for Cognizant?", STUDENTS, DRIVES, FAQ)
    assert intent == "eligibility"
    assert "eligible" in reply.lower() and "not eligible" not in reply.lower()


def test_eligibility_no_for_low_cgpa():
    # Harsh: CGPA 6.20, HCLTech needs 7.00.
    state = new_state(drive_id="hcltech-get")
    handle_turn(state, "roll 2024019 branch CSE AI ML", STUDENTS, DRIVES, FAQ)
    assert state.verified
    reply, intent, _ = handle_turn(state, "Am I eligible?", STUDENTS, DRIVES, FAQ)
    assert "not eligible" in reply.lower() or "Sorry" in reply


def test_eligibility_check_function_directly():
    student = next(s for s in STUDENTS if s["roll_no"] == "2024001")
    drive = next(d for d in DRIVES if d["drive_id"] == "cognizant-genc")
    ok, _, _ = check_eligibility(student, drive)
    assert ok is True


def test_date_answer_uses_mock_drive_data():
    state = verified_state()
    reply, intent, _ = handle_turn(state, "When is the drive?", STUDENTS, DRIVES, FAQ)
    assert intent == "date"
    assert "2026-12-09" in reply


def test_out_of_scope_declines_and_offers_callback():
    state = verified_state()
    reply, intent, _ = handle_turn(state, "What is the weather today?", STUDENTS, DRIVES, FAQ)
    assert intent == "out_of_scope"
    assert "cannot help" in reply.lower()
    assert "callback" in reply.lower()


def test_see_means_cse_when_verifying():
    """Real call, 3 Dec 2026: the caller spelled "C S E" fast and STT
    heard "See." — the branch was never matched, so the agent asked for
    it three times. A bare "see" during verification is CSE."""
    assert extract_branch("See.") == "CSE"
    assert extract_branch("let me see") is None
    state = new_state()
    handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    assert state.pending_roll == "2024002"
    reply, intent, _ = handle_turn(state, "See.", STUDENTS, DRIVES, FAQ)
    assert state.verified, reply
    assert state.student["name"] == "Ananya Singh"


def test_branch_spelled_with_and_matches_cse_aiml():
    """Real call, 3 Dec 2026: "C S E A I and M L." failed verification
    TWICE — the "and" between AI and ML (and the spaces inside "A I" /
    "M L") broke both the "aiml" and the raw "ai"+"ml" checks, so it
    fell through to plain CSE. Spelled-out with "and" is CSE-AI&ML."""
    assert extract_branch("C S E A I and M L.") == "CSE-AI&ML"
    assert extract_branch("C S E A I M L") == "CSE-AI&ML"
    assert extract_branch("CSE, AI and ML.") == "CSE-AI&ML"
    assert extract_branch("C S E") == "CSE"
    state = new_state()
    handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "C S E A I and M L.", STUDENTS, DRIVES, FAQ)
    assert state.verified, reply
    assert state.student["name"] == "Ananya Singh"


def test_hello_after_opening_greeting_is_not_greeted_again():
    """Real call, 3 Dec 2026: the agent greeted at pickup, the caller
    said "Hello.", and the agent greeted AGAIN with the same sentence.
    Once greeted, a hello goes straight to the verify prompt."""
    state = new_state()
    reply, intent, _ = handle_turn(state, "Hello", STUDENTS, DRIVES, FAQ)
    assert intent == "greeting"
    state2 = new_state()
    state2.greeting_spoken = True
    reply2, intent2, _ = handle_turn(state2, "Hello", STUDENTS, DRIVES, FAQ)
    assert intent2 == "verify_prompt"
    assert "Namaste, this is" not in reply2
    assert "roll number" in reply2.lower()


def test_branch_reprompt_hints_how_to_say_it_on_repeat():
    """Real call, 3 Dec 2026: "Yes, Madam." then "See." got the identical
    'tell me your branch' sentence three times. The second ask must say
    HOW to say the branch instead of repeating the first sentence."""
    state = new_state()
    reply1, intent1, _ = handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    assert intent1 == "verify_need_branch"
    assert "letter by letter" not in reply1.lower()
    reply2, intent2, _ = handle_turn(state, "Yes, Madam.", STUDENTS, DRIVES, FAQ)
    assert intent2 == "verify_need_branch"
    assert "letter by letter" in reply2.lower()
    assert reply2 != reply1


def test_callback_no_after_offer_is_understood():
    """Real call, 3 Dec 2026: after the out of scope reply offered a
    callback, the caller's "No." fell through to out of scope again and
    the same long reply played a third time. "No" must decline the offer."""
    state = verified_state()
    handle_turn(state, "What is the weather today?", STUDENTS, DRIVES, FAQ)
    assert state.callback_offered
    reply, intent, _ = handle_turn(state, "No.", STUDENTS, DRIVES, FAQ)
    assert intent == "callback_declined"
    assert "cannot help" not in reply.lower()
    assert not state.callback_offered


def test_callback_yes_after_offer_confirms():
    state = verified_state()
    handle_turn(state, "What is the weather today?", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "Yes, please.", STUDENTS, DRIVES, FAQ)
    assert intent == "callback"
    assert state.callback_requested
    assert not state.callback_offered


def test_devanagari_okay_confirms_callback_offer():
    """Same gap as attendance: "ओके।" to the callback offer must
    confirm it, not fall through to out of scope (real call, 3 Dec 2026)."""
    state = verified_state()
    handle_turn(state, "What is the weather today?", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "ओके।", STUDENTS, DRIVES, FAQ)
    assert intent == "callback"
    assert state.callback_requested
    assert not state.callback_offered


def test_devanagari_nau_declines_callback_offer():
    """Real call, 3 Dec 2026: "नौ।" (STT's rendering of "no") to the
    attendance question came back as out of scope. Same for the offer."""
    state = verified_state()
    handle_turn(state, "What is the weather today?", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "नौ।", STUDENTS, DRIVES, FAQ)
    assert intent == "callback_declined"
    assert not state.callback_offered


def test_callback_offer_cleared_by_a_real_question():
    """After the offer, a normal drive question is answered normally —
    and a later "No." is no longer treated as an answer to the offer."""
    state = verified_state()
    handle_turn(state, "What is the weather today?", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "What is the CTC?", STUDENTS, DRIVES, FAQ)
    assert intent == "ctc"
    assert not state.callback_offered
    _, intent2, _ = handle_turn(state, "No.", STUDENTS, DRIVES, FAQ)
    assert intent2 == "out_of_scope"


def test_silence_prompts_again():
    state = verified_state()
    reply, intent, _ = handle_turn(state, "   ", STUDENTS, DRIVES, FAQ)
    assert intent == "silence"


def test_company_name_is_remembered_in_call():
    state = verified_state()
    handle_turn(state, "Tell me about TCS", STUDENTS, DRIVES, FAQ)
    assert state.drive_id == "tcs-nqt"
    reply, intent, _ = handle_turn(state, "When is the drive?", STUDENTS, DRIVES, FAQ)
    assert "2026-12-12" in reply


def test_language_switch_to_hindi():
    state = verified_state()
    reply, intent, lang = handle_turn(state, "Please speak Hindi", STUDENTS, DRIVES, FAQ)
    assert lang == "hi" and state.language == "hi"


def test_decline_is_accepted_and_logged():
    """Saying no to the drive is a 'declined' outcome, not a failure or a retry."""
    state = verified_state()
    text, intent, _ = handle_turn(state, "I won't attend, sorry", STUDENTS, DRIVES, FAQ)
    assert intent == "declined"
    assert state.declined is True
    assert "will not call you again" in text


def test_date_answer_has_no_venue():
    state = verified_state()
    text, intent, _ = handle_turn(state, "When is the drive?", STUDENTS, DRIVES, FAQ)
    assert intent == "date"
    assert "Auditorium" not in text
    assert "2026-12-09" in text


def test_venue_answer_has_no_date():
    state = verified_state()
    text, intent, _ = handle_turn(state, "Where is the drive?", STUDENTS, DRIVES, FAQ)
    assert intent == "venue"
    assert "2026-12-09" not in text
    assert "Auditorium" in text


def test_verification_remembers_roll_across_turns():
    """First real call (2 Dec 2026): Khushi gave the roll number in one
    turn and the branch in the next, and the agent repeated the same
    question forever because it only accepted both in ONE turn."""
    state = new_state()
    reply, intent, _ = handle_turn(state, "Yes, my roll number is 2024002 and my name is Ananya Singh.", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"
    assert not state.verified
    reply, intent, _ = handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"
    assert not state.verified
    reply, intent, _ = handle_turn(state, "CSC, AI and ML.", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert state.verified
    assert state.student["name"] == "Ananya Singh"


def test_verification_branch_first_then_roll():
    state = new_state()
    reply, intent, _ = handle_turn(state, "CSE, AI and ML.", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_roll"
    assert not state.verified
    reply, intent, _ = handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert state.student["name"] == "Ananya Singh"


def test_verification_asks_only_for_the_missing_half():
    state = new_state()
    reply, intent, _ = handle_turn(state, "2024001", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"
    assert "branch" in reply.lower()
    state2 = new_state()
    reply2, intent2, _ = handle_turn(state2, "ECE", STUDENTS, DRIVES, FAQ)
    assert intent2 == "verify_need_roll"
    assert "roll number" in reply2.lower()


def test_verification_mismatch_across_turns_clears_pending():
    state = new_state()
    handle_turn(state, "2024001", STUDENTS, DRIVES, FAQ)  # Aarav's roll
    reply, intent, _ = handle_turn(state, "ECE", STUDENTS, DRIVES, FAQ)  # not Aarav's branch
    assert intent == "verify_fail"
    assert not state.verified
    assert state.pending_roll is None and state.pending_branch is None
    # Caller starts fresh afterwards.
    reply, intent, _ = handle_turn(state, "2024001", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"


def test_extract_roll_spaced_digits():
    """STT often returns a digit-by-digit roll with a gap: '2024 002'."""
    from app.dialogue import extract_roll
    assert extract_roll("2024 002") == "2024002"
    assert extract_roll("my roll is 2024 002") == "2024002"
    assert extract_roll("2024002") == "2024002"


def test_extract_roll_spoken_number_words():
    """Roll spoken as words: 'two zero two four zero zero two'."""
    from app.dialogue import extract_roll
    assert extract_roll("two zero two four zero zero two") == "2024002"
    assert extract_roll("my roll number is two zero two four zero zero two") == "2024002"


def test_extract_branch_spelled_out_letters():
    """Branch codes are spelled out on a call: 'C S E A I M L'."""
    from app.dialogue import extract_branch
    assert extract_branch("C S E A I M L") == "CSE-AI&ML"
    assert extract_branch("C.S.E. A.I.M.L.") == "CSE-AI&ML"
    assert extract_branch("CSE AIML") == "CSE-AI&ML"
    assert extract_branch("CSC, AI and ML.") == "CSE-AI&ML"
    assert extract_branch("E C E") == "ECE"
    assert extract_branch("CSE") == "CSE"


def test_verification_with_spelled_out_branch():
    """Second real call (2 Dec 2026): roll accepted, branch spelled out
    letter by letter was never heard — the agent kept repeating that it
    had the roll number. Now the spelled-out branch verifies."""
    state = new_state()
    reply, intent, _ = handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"
    reply, intent, _ = handle_turn(state, "C S E A I M L", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert state.student["name"] == "Ananya Singh"


def test_extract_branch_iot():
    """IOT branch added to the mock data (2 Dec 2026)."""
    from app.dialogue import extract_branch
    assert extract_branch("IOT") == "IOT"
    assert extract_branch("I O T") == "IOT"


def test_verification_iot_student():
    """Mohit Sharma (2024032, IOT) verifies; no drive lists IOT, so the
    eligibility answer is honestly 'not eligible' for Cognizant."""
    state = new_state()
    reply, intent, _ = handle_turn(state, "2024032", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"
    reply, intent, _ = handle_turn(state, "I O T", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert state.student["name"] == "Mohit Sharma"
    reply, intent, _ = handle_turn(state, "Am I eligible for Cognizant?", STUDENTS, DRIVES, FAQ)
    assert intent == "eligibility"
    assert "not eligible" in reply.lower()


def test_new_students_present():
    """Mock data: 34 students after the 2 Dec 2026 additions."""
    assert len(STUDENTS) == 34
    by_roll = {s["roll_no"]: s for s in STUDENTS}
    assert by_roll["2024002"]["name"] == "Ananya Singh"
    assert by_roll["2024031"]["name"] == "Raghav Sharma"
    assert by_roll["2024031"]["branch"] == "CSE"
    assert by_roll["2024032"]["name"] == "Mohit Sharma"
    assert by_roll["2024032"]["branch"] == "IOT"
    assert by_roll["2024033"]["name"] == "Nandini Sharma"
    assert by_roll["2024033"]["branch"] == "CSE"
    assert by_roll["2024034"]["name"] == "Sara Khan"
    assert by_roll["2024034"]["branch"] == "ECE"


def test_not_eligible_girl_for_cognizant():
    """Sara Khan (2024034, ECE) is the designated not-eligible record:
    ECE is not in Cognizant's eligible branches, so the agent must say
    so plainly instead of sharing drive details as if she were eligible."""
    state = new_state()
    reply, intent, _ = handle_turn(state, "2024034", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"
    reply, intent, _ = handle_turn(state, "ECE", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert state.student["name"] == "Sara Khan"
    reply, intent, _ = handle_turn(state, "Am I eligible for Cognizant?", STUDENTS, DRIVES, FAQ)
    assert intent == "eligibility"
    # Just yes or no — no branch/CGPA details (Khushi, 3 Dec 2026).
    assert reply == "Sorry, you are not eligible for Cognizant."


def test_bare_drive_question_answers_date():
    """'What is the TCS drive?' has no date word, but the drive is the
    thing being asked about — answer with its date, don't refuse.
    (Real call, 2 Dec 2026: 'when' was heard as 'what' and the agent
    refused a question it could answer.)"""
    state = new_state()
    handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    handle_turn(state, "CSE AI ML", STUDENTS, DRIVES, FAQ)
    for q in ("what is the TCS drive", "tell me about TCS drive",
              "TCS drive"):
        reply, intent, _ = handle_turn(state, q, STUDENTS, DRIVES, FAQ)
        assert intent == "date", (q, intent, reply)
        assert "2026-12-12" in reply


def test_hindi_replies_use_masculine_first_person():
    """The TTS voice is male (Shubh), so the agent must not speak
    about itself in the feminine ('kar sakti hoon' — heard on a real
    Hindi call, 2 Dec 2026). Lock every Hindi string."""
    from app.dialogue import REPLIES, reply
    texts = [langs.get("hi", "") for langs in REPLIES.values()]
    texts += [item.get("answer_hi", "") for item in FAQ]
    for t in texts:
        assert "sakti" not in t, t
        assert "karungi" not in t, t
        assert "payi" not in t, t  # "samajh nahi payi" was the same bug
    assert "kar sakta" in reply("out_of_scope", "hi")


def _verified_state(**kwargs):
    """A state verified as Ananya Singh (2024002, CSE-AI&ML)."""
    state = new_state(**kwargs)
    handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    handle_turn(state, "CSE AI ML", STUDENTS, DRIVES, FAQ)
    assert state.verified
    return state


def test_outbound_flow_verify_announce_questions_attendance():
    """The outbound flow Khushi specified (3 Dec 2026): verify -> the
    agent announces the latest drive -> the caller asks questions ->
    attendance is asked LAST, never at the start."""
    state = new_state(is_outbound=True)
    reply, intent, _ = handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    assert intent == "verify_need_branch"
    reply, intent, _ = handle_turn(state, "CSE AI ML", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert "Cognizant" in reply and "2026-12-09" in reply
    assert "Which company" not in reply
    # Caller asks questions; the agent answers, it does not ask back.
    reply, intent, _ = handle_turn(state, "Am I eligible for TCS?", STUDENTS, DRIVES, FAQ)
    assert intent == "eligibility"
    assert "eligible" in reply.lower()
    # Caller wraps up: attendance is asked before goodbye.
    reply, intent, _ = handle_turn(state, "thank you", STUDENTS, DRIVES, FAQ)
    assert intent == "ask_attendance", reply
    assert "attending" in reply.lower()
    # "Yes" confirms and closes the call (intent goodbye).
    reply, intent, _ = handle_turn(state, "yes", STUDENTS, DRIVES, FAQ)
    assert intent == "goodbye", reply
    assert "see you" in reply.lower()


def test_attendance_no_is_a_decline_not_a_goodbye():
    """Answering the attendance question with 'no' is a decline: the
    drive is noted as not-attending and never retried."""
    state = _verified_state(is_outbound=True)
    reply, intent, _ = handle_turn(state, "thank you", STUDENTS, DRIVES, FAQ)
    assert intent == "ask_attendance"
    reply, intent, _ = handle_turn(state, "No, I won't attend", STUDENTS, DRIVES, FAQ)
    assert intent == "declined", reply
    assert state.declined


def test_eligibility_answer_is_just_yes_or_no():
    """Khushi (3 Dec 2026): 'am I eligible?' must answer only yes or
    no — no branch/CGPA details."""
    state = _verified_state()
    reply, intent, _ = handle_turn(state, "Am I eligible for TCS?", STUDENTS, DRIVES, FAQ)
    assert intent == "eligibility"
    assert reply == "Yes Ananya Singh, you are eligible for TCS."
    state = new_state()
    handle_turn(state, "2024034", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "ECE", STUDENTS, DRIVES, FAQ)
    assert intent == "verified"
    reply, intent, _ = handle_turn(state, "Am I eligible for Cognizant?", STUDENTS, DRIVES, FAQ)
    assert reply == "Sorry, you are not eligible for Cognizant."


def test_attendance_short_answers():
    """Short answers to 'will you be attending?' — 'yeah', 'okay',
    'ji' count as yes; a bare 'no' counts as a decline, not out of
    scope. Devanagari forms too: STT returns "okay" as "ओके" on a
    Hindi call, and the Latin-only check missed it (real call,
    3 Dec 2026: "ओके।" came back as out of scope)."""
    for yes in ("yeah", "okay", "ji", "yep", "ओके।", "हाँ", "जी", "ठीक है", "यस"):
        state = _verified_state(is_outbound=True)
        handle_turn(state, "thank you", STUDENTS, DRIVES, FAQ)
        reply, intent, _ = handle_turn(state, yes, STUDENTS, DRIVES, FAQ)
        assert intent == "goodbye", (yes, intent, reply)
        # English replies say "see you"; Devanagari yeses flip the call
        # to Hindi, where the same reply says "milte hain".
        assert "see you" in reply.lower() or "milte hain" in reply.lower(), reply
    for no in ("no", "nahi", "नहीं।", "नही", "नौ।", "नो"):
        state = _verified_state(is_outbound=True)
        handle_turn(state, "thank you", STUDENTS, DRIVES, FAQ)
        reply, intent, _ = handle_turn(state, no, STUDENTS, DRIVES, FAQ)
        assert intent == "declined", (no, intent, reply)
        assert state.declined


def test_devanagari_hindi_eligibility_understood():
    """Khushi's real question (3 Dec 2026): 'kya m tcs drive ke lie
    eligible hoon' spoken in Hindi came back from STT in Devanagari
    and was refused as out of scope. The engine must understand
    Devanagari keywords and company names too."""
    state = _verified_state()
    for q in ("क्या मैं टीसीएस ड्राइव के लिए एलिजिबल हूँ",
              "टीसीएस ड्राइव के लिए एलिजिबल हूँ क्या",
              "kya m tcs drive ke lie eligible hoon"):
        reply, intent, _ = handle_turn(state, q, STUDENTS, DRIVES, FAQ)
        assert intent == "eligibility", (q, intent, reply)
        assert "TCS" in reply
        assert "eligible" in reply.lower()
    reply, intent, _ = handle_turn(state, "टीसीएस ड्राइव कब है", STUDENTS, DRIVES, FAQ)
    assert intent == "date", reply
    assert "2026-12-12" in reply


def test_inbound_flow_takes_request_and_asks_attendance():
    """The inbound flow Khushi specified (3 Dec 2026): the student
    called in, so after verification the agent takes their request —
    no drive announcement. But at the end it still asks whether they
    will attend, inbound or outbound."""
    state = new_state()  # inbound by default
    handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "CSE AI ML", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert "How can I help" in reply
    assert "Cognizant" not in reply
    reply, intent, _ = handle_turn(state, "Am I eligible for TCS?", STUDENTS, DRIVES, FAQ)
    assert intent == "eligibility"
    reply, intent, _ = handle_turn(state, "thank you", STUDENTS, DRIVES, FAQ)
    assert intent == "ask_attendance", reply
    assert "attending" in reply.lower()
    reply, intent, _ = handle_turn(state, "yes", STUDENTS, DRIVES, FAQ)
    assert intent == "goodbye", reply


def test_closing_variants_close_the_call():
    """'okay thank you' came back from STT as 'okay thanks' / 'thankyou'
    / Devanagari and was refused as out of scope (3 Dec 2026). All
    closing variants must close the call — outbound asks attendance."""
    state = _verified_state(is_outbound=True)
    for closing in ("okay thanks", "thankyou", "ओके थैंक यू", "thanks"):
        reply, intent, _ = handle_turn(state, closing, STUDENTS, DRIVES, FAQ)
        assert intent == "ask_attendance", (closing, intent, reply)
        state.attendance_asked = False  # reset for the next variant


def test_devanagari_branch_verifies():
    """Branch given in Devanagari verifies the same student."""
    state = new_state()
    handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "सीएसई एआई एमएल", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert state.student["name"] == "Ananya Singh"


def test_csc_heard_as_cse_verifies():
    """STT hears 'CSE' as 'CSC' (first live outbound call, 3 Dec 2026:
    verification took two tries on the branch). CSC means CSE."""
    state = new_state()
    handle_turn(state, "2024002", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "CSC AI and ML", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    state = new_state()
    handle_turn(state, "2024003", STUDENTS, DRIVES, FAQ)
    reply, intent, _ = handle_turn(state, "CSC", STUDENTS, DRIVES, FAQ)
    assert intent == "verified", reply
    assert state.student["name"] == "Rohan Gupta"
