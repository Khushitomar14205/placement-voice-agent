"""Rule-based dialogue engine. This is the brain of the agent — on purpose.

Why rule-based first: it is deterministic, fast (<100 ms), free, and
Khushi can explain every reply in an interview. Gemini is only an
optional extra for open questions (see twilio_app.py) and the call
never depends on it.

Flow per call:
  1. Detect language (Devanagari / Hindi words / Hinglish -> 'hi', else 'en').
  2. If not verified: ask for roll number + branch. Nothing personal
     is shared until roll + branch BOTH match a mock student.
  3. If verified: match an intent (eligibility, date, venue, CTC,
     rounds, documents, dress, mock reschedule, result, contact, slot),
     answer from the mock drives/FAQ, remember the drive + language.
  4. Unknown / out of scope: say so plainly and offer a callback.
  5. Silence / empty input: prompt again, then offer a callback.
"""
import re

from .data_loader import find_drive
from .verify import verify_caller

# Words that mean Hindi/Hinglish even when written in Roman letters.
HINDI_WORDS = {
    "namaste", "kab", "kahan", "kya", "kaise", "kitne", "mera", "meri", "mujhe",
    "batao", "bataiye", "dhanyavad", "shukriya", "hindi", "samajh", "nahi",
    "chahiye", "kabhi", "aaj", "kal", "baje", "paise", "pagar", "yogya",
}
DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def detect_language(text):
    """'hi' if Devanagari or Hindi/Hinglish words are present, else 'en'."""
    if not text:
        return "en"
    if DEVANAGARI.search(text):
        return "hi"
    words = set(re.findall(r"[a-z]+", text.lower()))
    if words & HINDI_WORDS:
        return "hi"
    return "en"


_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

NUM_WORDS = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3",
             "four": "4", "five": "5", "six": "6", "seven": "7",
             "eight": "8", "nine": "9"}


# Yes/no in both scripts: STT returns "okay" as Devanagari "ओके" on a
# Hindi call, and the old Latin-only word check missed it entirely
# (real call, 3 Dec 2026: "ओके।" to the attendance question came back
# as out of scope). Tokens are stripped of the danda (।) so "ओके।"
# matches "ओके".
def _devanagari_words(text):
    return {w.strip("।॥.!?, ") for w in
            re.findall(r"[\u0900-\u097F]+", text or "")}


def _is_yes(text, low):
    """A yes in English or Hindi, either script."""
    words = set(re.findall(r"[a-z]+", low))
    if words & {"yes", "yeah", "yep", "ya", "haan", "ha", "sure",
                "bilkul", "ok", "okay", "ji"}:
        return True
    return bool(_devanagari_words(text) &
                {"ओके", "ओक", "हाँ", "हां", "जी", "ठीक", "बिल्कुल", "जरूर", "ज़रूर", "यस"})


def _is_no(text, low):
    """A no in English or Hindi, either script.

    "नौ"/"नो" are STT's Devanagari renderings of the English word "no"
    (real call, 3 Dec 2026: "नौ।" to the attendance question came back
    as out of scope). "नौ" also means nine — but these helpers are only
    consulted when the agent just asked a yes/no question (attendance
    or callback offer), where a bare "नौ" is the answer "no", not a
    number."""
    words = set(re.findall(r"[a-z]+", low))
    if "no" in words or "nahi" in words or "nahin" in words:
        return True
    return bool(_devanagari_words(text) & {"नहीं", "नही", "ना", "नौ", "नो"})


def extract_roll(text):
    """Mock roll numbers look like 2024001 (7 digits starting 2024).

    On a phone call people say the digits one by one, so STT may return
    '2024 002', 'two zero two four zero zero two', or Devanagari digits.
    Join the digit runs / number words before matching — the old code
    needed 7 digits with no gap, so a spaced-out roll was never heard
    (second real call, 2 Dec 2026: the roll took two tries)."""
    raw = (text or "").translate(_DEVANAGARI_DIGITS)
    digit_runs = "".join(re.findall(r"\d+", raw))
    match = re.search(r"(2024\d{3})", digit_runs)
    if match:
        return match.group(1)
    if len(digit_runs) == 7:
        return digit_runs
    words = re.findall(r"[a-z]+", raw.lower())
    word_digits = "".join(NUM_WORDS[w] for w in words if w in NUM_WORDS)
    match = re.search(r"(2024\d{3})", word_digits)
    if match:
        return match.group(1)
    if len(word_digits) == 7:
        return word_digits
    return None


def extract_branch(text):
    """Return a branch string if the caller names one, else None.

    Branch codes are spelled out letter by letter on a call, so STT
    returns 'C S E A I M L' (or 'C.S.E. A.I.M.L.'). Matching on the
    letters with all spaces/punctuation removed catches that; the old
    code needed the letters joined up, so a spelled-out branch was
    never heard (second real call, 2 Dec 2026)."""
    low = (text or "").lower()
    # Devanagari branch names (STT returns Devanagari on a Hindi call).
    if "एआई" in text and "सीएसई" in text:
        return "CSE-AI&ML"
    if "ईसीई" in text:
        return "ECE"
    if "आईओटी" in text:
        return "IOT"
    if "सीएसई" in text:
        return "CSE"
    if "आईटी" in text:
        return "IT"
    nospace = re.sub(r"[^a-z]", "", low)
    if nospace == "see":
        # STT hears a quickly spelled "C S E" as the word "See."
        # (real call, 3 Dec 2026: "See." was never matched, so the agent
        # asked for the branch three times). Only a bare "see" counts —
        # "let me see" (nospace "letmesee") must NOT match a branch.
        return "CSE"
    # Check "ai"+"ml" on the letters with spaces removed, not on the raw
    # text: "C S E A I and M L." (real call, 3 Dec 2026) has "and"
    # between AI and ML and spaces inside "A I" / "M L", so neither
    # "aiml" nor the raw "ai"+"ml" check matched it — it fell through
    # to plain "CSE" and verification failed twice.
    if "aiml" in nospace or ("ai" in nospace and "ml" in nospace):
        return "CSE-AI&ML"
    if "ece" in nospace:
        return "ECE"
    if "iot" in nospace:
        return "IOT"
    if "cse" in nospace or "csc" in nospace:
        # STT often hears "CSE" as "CSC" (3 Dec 2026: verification
        # took two tries because the branch came back as CSC).
        return "CSE"
    if re.search(r"\bit\b", low):
        return "IT"
    return None


# Devanagari company names (STT returns Devanagari on a Hindi call).
_DEVANAGARI_COMPANIES = {
    "टीसीएस": "tcs", "कॉग्निजेंट": "cognizant", "इन्फोसिस": "infosys",
    "विप्रो": "wipro", "एक्सेंचर": "accenture", "एचसीएल": "hcltech",
}


def extract_company(text, drives):
    for dev, key in _DEVANAGARI_COMPANIES.items():
        if dev in (text or ""):
            for d in drives:
                if d["company"].lower().split()[0] == key:
                    return d
    low = (text or "").lower()
    for d in drives:
        if d["company"].lower().split()[0] in low:
            return d
    return None


# Every reply exists in both English and Hindi. Keep them short: this is
# a phone call, not a web page.
REPLIES = {
    "greeting": {
        "en": "Namaste, this is the MIET placement drive assistant. May I have your roll number and branch, please?",
        "hi": "Namaste, main MIET placement drive assistant hoon. Kripya apna roll number aur branch batayein.",
    },
    "verify_prompt": {
        "en": "To share your details, I need to verify you first. Please tell me your roll number and branch.",
        "hi": "Aapki details batane se pehle, mujhe aapko verify karna hoga. Kripya apna roll number aur branch batayein.",
    },
    "verify_need_branch": {
        "en": "Thank you, I have your roll number. Now please tell me your branch.",
        "hi": "Dhanyavad, aapka roll number mil gaya hai. Ab kripya apni branch batayein.",
    },
    "verify_need_branch_hint": {
        # Second ask onwards: the first ask already failed (usually STT
        # mangled the branch), so say HOW to say it instead of repeating
        # the same sentence — a repeated identical question sounds like
        # a bug to the caller (real call, 3 Dec 2026).
        "en": "Please tell me your branch — you can spell it out letter by letter, like C S E, I T, or E C E.",
        "hi": "Kripya apni branch batayein — aap use akshar-akshar karke bol sakte hain, jaise C S E, I T, ya E C E.",
    },
    "verify_need_roll": {
        "en": "Thank you, I have your branch. Now please tell me your roll number.",
        "hi": "Dhanyavad, aapki branch mil gayi hai. Ab kripya apna roll number batayein.",
    },
    "verify_fail": {
        "en": "Sorry, that roll number and branch did not match our records. Please check and tell me again, or I can arrange a callback from the placement office.",
        "hi": "Maaf kijiye, yeh roll number aur branch hamare record se match nahi hua. Kripya dobara check karke batayein, ya main placement office se callback arrange kar sakta hoon.",
    },
    "verified": {
        # Outbound calls announce the drive — the agent must NOT ask the
        # caller for queries ("which company?") after verification. It
        # tells them about the latest approaching drive, answers their
        # questions, and asks about attendance only at the end.
        "en": "Thank you {name}. You are verified. The next drive is {company}, {role}, on {date}, {slot_time}, at {venue}. CTC is {ctc} LPA. You can ask me if you are eligible, or about rounds and documents.",
        "hi": "Dhanyavad {name}. Aap verify ho gaye hain. Agla drive {company}, {role}, {date} ko hai, {slot_time}, {venue} mein. CTC {ctc} LPA hai. Aap eligibility, rounds ya documents ke baare mein pooch sakte hain.",
    },
    "verified_inbound": {
        # Inbound: the student called in with a request — take it, do
        # not announce a drive unasked.
        "en": "Thank you {name}. You are verified. How can I help you? You can ask about eligibility, date, venue, CTC, rounds, or documents.",
        "hi": "Dhanyavad {name}. Aap verify ho gaye hain. Main aapki kya madad kar sakta hoon? Aap eligibility, date, venue, CTC, rounds, ya documents ke baare mein pooch sakte hain.",
    },
    "ask_attendance": {
        "en": "Before I go — will you be attending the {company} drive on {date}?",
        "hi": "Jaane se pehle — kya aap {date} ko {company} drive mein attend karenge?",
    },
    "attendance_yes": {
        "en": "Great, see you at the {company} drive on {date}. All the best. Goodbye.",
        "hi": "Bahut achha, {date} ko {company} drive mein milte hain. All the best. Alvida.",
    },
    "out_of_scope": {
        "en": "Sorry, I cannot help with that. I can only answer about placement drives — eligibility, date, venue, CTC, rounds, and documents. Would you like a callback from the placement office?",
        "hi": "Maaf kijiye, isme main madad nahi kar sakta. Main sirf placement drives ke baare mein bata sakta hoon — eligibility, date, venue, CTC, rounds, aur documents. Kya aap placement office se callback chahte hain?",
    },
    "callback_offer": {
        "en": "No problem. I have noted a callback request for you. The placement office will call you back. Is there anything else about the drive I can help with?",
        "hi": "Koi baat nahi. Maine aapke liye callback request note kar li hai. Placement office aapko wapas call karega. Drive ke baare mein aur kuch poochna hai?",
    },
    "callback_declined": {
        # The caller said no to the callback offer — do NOT fall through
        # to out of scope and repeat the offer (real call, 3 Dec 2026:
        # "No." after the offer came back as out of scope a third time).
        "en": "No problem. Is there anything else about the placement drives I can help with?",
        "hi": "Koi baat nahi. Placement drives ke baare mein aur kuch poochna hai?",
    },
    "fallback": {
        "en": "Sorry, I did not understand that. Could you please repeat? You can ask about eligibility, date, venue, CTC, rounds, or documents.",
        "hi": "Maaf kijiye, main samajh nahi paya. Kripya dobara boliye? Aap eligibility, date, venue, CTC, rounds, ya documents ke baare mein pooch sakte hain.",
    },
    "silence": {
        "en": "Hello, are you still there? Please tell me your question about the placement drive, or say callback if you would like the placement office to call you back.",
        "hi": "Hello, kya aap sun rahe hain? Kripya placement drive ke baare mein apna sawaal batayein, ya callback boliye agar aap chahte hain ki placement office aapko call kare.",
    },
    "goodbye": {
        "en": "Thank you for calling the MIET placement office. All the best for your drive. Goodbye.",
        "hi": "MIET placement office ko call karne ke liye dhanyavad. Aapke drive ke liye all the best. Alvida.",
    },
    "declined": {
        "en": "No problem, thank you for letting me know. I have noted that you will not attend this drive, and I will not call you again about it. Would you like information about the next drive instead?",
        "hi": "Koi baat nahi, batane ke liye dhanyavad. Maine note kar liya hai ki aap is drive mein nahi aa rahe hain, aur is drive ke liye main aapko dobara call nahi karunga. Kya aap agle drive ke baare mein jaanna chahte hain?",
    },
    "language_hi": {
        "en": "Sure, I will speak in Hindi now. Aap apna sawaal Hindi mein pooch sakte hain.",
        "hi": "Theek hai, ab main Hindi mein baat karunga. Aap apna sawaal Hindi mein pooch sakte hain.",
    },
    "language_en": {
        "en": "Sure, I will speak in English now. Please ask your question.",
        "hi": "Sure, I will speak in English now. Please ask your question.",
    },
}


def reply(key, language="en", **kwargs):
    text = REPLIES[key][language if language in ("en", "hi") else "en"]
    return text.format(**kwargs) if kwargs else text


class CallState:
    """Memory within one call. One object per call_id, kept in memory only."""

    def __init__(self, call_id, drive_id=None, language="en", is_outbound=False):
        self.call_id = call_id
        self.verified = False
        self.student = None
        self.drive_id = drive_id
        self.language = language
        # Outbound (the agent called) vs inbound (the student called in):
        # outbound announces the latest drive and asks about attendance
        # at the end; inbound takes the caller's request. The voicebot
        # sets this from the outbound_jobs table (see voicebot.start).
        self.is_outbound = is_outbound
        self.turn_no = 0
        self.callback_requested = False
        # True once the voicebot has spoken the opening greeting at
        # call start. A caller saying "Hello." after that must NOT be
        # greeted again with the same sentence (real call, 3 Dec 2026:
        # greeting heard twice). The simulator/DTMF paths never set
        # this, so their first "Hello." still gets the greeting.
        self.greeting_spoken = False
        # True while the caller is answering "Would you like a callback?"
        # (the out of scope reply). A yes/no to THAT question must be
        # understood as the answer — not as a new question (real call,
        # 3 Dec 2026: "No." after the offer fell through to out of scope
        # and the same long reply played a third time).
        self.callback_offered = False
        self.declined = False
        # How many times the branch has been asked for in this call.
        # The second ask onwards hints HOW to say it (spell it out),
        # instead of repeating the first sentence verbatim.
        self.branch_asks = 0
        # Partial verification, remembered across turns: on a real phone
        # call people give the roll number first and the branch next (or
        # the other way round). Forgetting the first half made the agent
        # repeat the same question forever (first real call, 2 Dec 2026).
        self.pending_roll = None
        self.pending_branch = None
        # Attendance is asked once, at the end of the call (when the
        # caller says thank you / goodbye) — never at the start.
        self.attendance_asked = False


def check_eligibility(student, drive):
    """True/False + reason. Branch must be listed, CGPA must clear the cut-off."""
    branches = [b.strip() for b in drive["eligibility_branch"].split(",")]
    branch_ok = student["branch"] in branches
    cgpa_ok = float(student["cgpa"]) >= float(drive["eligibility_cgpa"])
    return branch_ok and cgpa_ok, branch_ok, cgpa_ok


def _drive_answer(state, drive, intent):
    """Build a short answer about the current drive, in the call language."""
    lang = state.language
    company = drive["company"]
    if intent == "eligibility":
        # Just yes or no — no branch/CGPA details (Khushi, 3 Dec 2026).
        ok, branch_ok, cgpa_ok = check_eligibility(state.student, drive)
        if lang == "hi":
            if ok:
                return f"Ji {state.student['name']}, aap {company} ke liye eligible hain."
            return f"Maaf kijiye, aap {company} ke liye eligible nahi hain."
        if ok:
            return f"Yes {state.student['name']}, you are eligible for {company}."
        return f"Sorry, you are not eligible for {company}."
    fields = {
        "date": ("date", "slot_time"),
        "venue": ("venue", None),
        "ctc": ("ctc_lpa", None),
        "rounds": ("rounds", None),
        "documents": ("documents", None),
        "dress": (None, None),
        "slot": ("date", "slot_time"),
        "result": (None, None),
        "contact": (None, None),
        "mock": (None, None),
    }
    if intent == "date" or intent == "slot":
        if lang == "hi":
            return f"{company} ka drive {drive['date']} ko hai, {drive['slot_time']}."
        return f"The {company} drive is on {drive['date']}, {drive['slot_time']}."
    if intent == "venue":
        if lang == "hi":
            return f"{company} ka drive {drive['venue']} mein hoga."
        return f"The {company} drive will be at {drive['venue']}."
    if intent == "ctc":
        if lang == "hi":
            return f"{company} ki CTC {drive['ctc_lpa']} LPA hai, role {drive['role']} ke liye."
        return f"The CTC for {company} is {drive['ctc_lpa']} LPA for the {drive['role']} role."
    if intent == "rounds":
        if lang == "hi":
            return f"{company} ke rounds hain: {drive['rounds']}."
        return f"The {company} rounds are: {drive['rounds']}."
    if intent == "documents":
        if lang == "hi":
            return f"{company} ke liye ye documents layein: {drive['documents']}."
        return f"Please bring these documents for {company}: {drive['documents']}."
    return ""


def handle_turn(state, text, students, drives, faq):
    """One user turn -> (reply_text, intent, language). Pure and testable.

    No network calls here. That is why the load test can run 100
    concurrent turns against this function without touching Twilio/Gemini.
    """
    state.turn_no += 1
    if not text or not text.strip():
        return reply("silence", state.language), "silence", state.language

    lang = detect_language(text)
    # Language sticks for the rest of the call once the caller picks Hindi.
    if lang == "hi":
        state.language = "hi"
    low = text.lower()

    # Explicit language switch.
    if "hindi mein" in low or "speak hindi" in low or "hindi me bolo" in low:
        state.language = "hi"
        return reply("language_hi", "hi"), "language_switch", "hi"
    if "speak english" in low or "english mein" in low or "english me bolo" in low:
        state.language = "en"
        return reply("language_en", "en"), "language_switch", "en"

    if "callback" in low or "कॉलबैक" in low:
        state.callback_offered = False
        state.callback_requested = True
        return reply("callback_offer", state.language), "callback", state.language

    # Answering the callback offer ("Would you like a callback?") from
    # the out of scope reply. A yes confirms the callback, a no declines
    # it politely, and any other question clears the offer and gets
    # answered normally. Checked here, before goodbye/decline/intent
    # matching, so "no" never falls through to out of scope again.
    if state.callback_offered and state.verified:
        if _is_yes(text, low):
            state.callback_offered = False
            state.callback_requested = True
            return reply("callback_offer", state.language), "callback", state.language
        if _is_no(text, low):
            state.callback_offered = False
            return reply("callback_declined", state.language), "callback_declined", state.language
        state.callback_offered = False

    # Declining the drive: accept it, log it, never call back about this drive.
    # Checked before the goodbye check so "no, I won't attend, thank you"
    # is a decline, not a goodbye.
    decline_phrases = ("won't attend", "will not attend", "can't attend",
                       "cannot attend", "not attending", "cannot come",
                       "can't come", "won't come", "will not come",
                       "nahi aa", "attend nahi", "not attend",
                       "नहीं आ", "अटेंड नहीं")
    if any(p in low for p in decline_phrases) and state.verified:
        state.declined = True
        return reply("declined", state.language), "declined", state.language

    # A bare "no" to the attendance question is a decline too — a
    # one-word answer must not fall through to out of scope.
    if state.attendance_asked and state.verified:
        if _is_no(text, low):
            state.declined = True
            return reply("declined", state.language), "declined", state.language

    # Answering the attendance question with "yes": confirm and close.
    # Asked at the end of every call about a drive, inbound or outbound.
    if state.attendance_asked and state.verified:
        if (_is_yes(text, low)
                or any(p in low for p in ("will attend", "attend karunga",
                                          "attend karungi", "aaunga", "aaungi"))):
            drive = find_drive(drives, state.drive_id) if state.drive_id else drives[0]
            return reply("attendance_yes", state.language,
                         company=drive["company"], date=drive["date"]), "goodbye", state.language

    # Goodbye: ask about attendance first (once), then say goodbye.
    # The attendance question comes LAST — after the drive announcement
    # (outbound) or the caller's questions, never at the start. Asked
    # on inbound calls too (Khushi, 3 Dec 2026).
    if any(w in low for w in ("goodbye", "bye", "alvida", "dhanyavad", "thank you", "shukriya",
                            "thanks", "thankyou", "thank u",
                            "अलविदा", "धन्यवाद", "शुक्रिया", "थैंक यू")) and state.verified:
        if not state.attendance_asked and not state.declined:
            state.attendance_asked = True
            drive = find_drive(drives, state.drive_id) if state.drive_id else drives[0]
            return reply("ask_attendance", state.language,
                         company=drive["company"], date=drive["date"]), "ask_attendance", state.language
        return reply("goodbye", state.language), "goodbye", state.language

    # Remember which company the caller is asking about.
    company_drive = extract_company(text, drives)
    if company_drive:
        state.drive_id = company_drive["drive_id"]

    # --- Step 1: verification (before ANY personal detail) ---
    # Roll and branch may arrive in separate turns (the normal way people
    # speak on a phone call), so each half is remembered until both are
    # known. Only then is the student looked up.
    if not state.verified:
        roll = extract_roll(text)
        branch = extract_branch(text)
        if roll:
            state.pending_roll = roll
        if branch:
            state.pending_branch = branch
        if state.pending_roll and state.pending_branch:
            student = verify_caller(students, state.pending_roll, state.pending_branch)
            if student:
                state.verified = True
                state.student = student
                state.pending_roll = None
                state.pending_branch = None
                # Announce the latest approaching drive right away on an
                # OUTBOUND call (verify -> tell about the drive -> answer
                # questions -> attendance last). On an INBOUND call the
                # student called with a request — take it instead.
                # Default is the earliest drive; a company named earlier
                # in the call wins.
                drive = find_drive(drives, state.drive_id) if state.drive_id else drives[0]
                state.drive_id = drive["drive_id"]
                if state.is_outbound:
                    return reply("verified", state.language, name=student["name"],
                                 company=drive["company"], role=drive["role"],
                                 date=drive["date"], slot_time=drive["slot_time"],
                                 venue=drive["venue"], ctc=drive["ctc_lpa"]), "verified", state.language
                return reply("verified_inbound", state.language,
                             name=student["name"]), "verified", state.language
            state.pending_roll = None
            state.pending_branch = None
            return reply("verify_fail", state.language), "verify_fail", state.language
        if state.pending_roll:
            state.branch_asks += 1
            if state.branch_asks > 1:
                return reply("verify_need_branch_hint", state.language), "verify_need_branch", state.language
            return reply("verify_need_branch", state.language), "verify_need_branch", state.language
        if state.pending_branch:
            return reply("verify_need_roll", state.language), "verify_need_roll", state.language
        if any(w in low for w in ("namaste", "hello", "hi")) and len(low.strip()) < 12:
            if state.greeting_spoken:
                # Already greeted at pickup — repeat the greeting and
                # the caller hears the same sentence twice. Ask for
                # verification instead (real call, 3 Dec 2026).
                return reply("verify_prompt", state.language), "verify_prompt", state.language
            return reply("greeting", state.language), "greeting", state.language
        return reply("verify_prompt", state.language), "verify_prompt", state.language

    # --- Step 2: verified — answer from the mock data ---
    drive = find_drive(drives, state.drive_id) if state.drive_id else drives[0]
    if drive is None:
        drive = drives[0]

    intent = None
    if any(w in low for w in ("eligib", "yogya", "can i apply", "am i eligible",
                            "एलिजिबल", "योग्य")):
        intent = "eligibility"
    elif any(w in low for w in ("mock", "reschedul", "postpone", "मॉक")):
        intent = "mock"
    elif any(w in low for w in ("document", "bring", "kagaz", "resume", "photo",
                               "डॉक्यूमेंट", "दस्तावेज", "कागज", "कागज़")):
        intent = "documents"
    elif any(w in low for w in ("dress", "wear", "pehna", "formal", "ड्रेस")):
        intent = "dress"
    elif any(w in low for w in ("ctc", "salary", "package", "pagar", "stipend",
                               "सीटीसी", "सैलरी")):
        intent = "ctc"
    elif any(w in low for w in ("round", "selection process", "interview process", "test pattern",
                               "राउंड")):
        intent = "rounds"
    elif any(w in low for w in ("venue", "where", "kahan", "location", "hall", "auditorium",
                               "कहाँ", "कहां", "स्थान")):
        intent = "venue"
    elif any(w in low for w in ("result", "when will result", "result kab", "रिजल्ट")):
        intent = "result"
    elif any(w in low for w in ("contact", "tpo", "placement office", "phone number", "call the office",
                               "प्लेसमेंट")):
        intent = "contact"
    elif any(w in low for w in ("when", "date", "kab", "tarikh", "slot", "timing", "time", "baje",
                               "कब", "तारीख")):
        intent = "date"
    elif "drive" in low or "ड्राइव" in low:
        # "What is the TCS drive?" / "टीसीएस ड्राइव क्या है" —
        # no specific aspect named, so the date is the useful answer.
        intent = "date"

    if intent in ("eligibility", "date", "venue", "ctc", "rounds", "documents"):
        return _drive_answer(state, drive, intent), intent, state.language
    if intent == "slot":
        return _drive_answer(state, drive, "date"), "date", state.language
    if intent:
        # Dress / mock / result / contact come from the FAQ file.
        for item in faq:
            if item["id"] == intent:
                key = "answer_hi" if state.language == "hi" else "answer_en"
                return item[key].format(company=drive["company"], date=drive["date"],
                                        venue=drive["venue"]), intent, state.language

    # FAQ keyword match (covers phrasing the intent list misses).
    for item in faq:
        for kw in item.get("keywords", []):
            if kw.lower() in low:
                if item["id"] == "out_of_scope":
                    # The FAQ out of scope answer offers a callback too,
                    # so the caller's yes/no to it must be understood.
                    state.callback_offered = True
                key = "answer_hi" if state.language == "hi" else "answer_en"
                return item[key].format(company=drive["company"], date=drive["date"],
                                        venue=drive["venue"]), item["id"], state.language

    # Out of scope: decline plainly, offer a callback. Never invent an answer.
    # The offer is remembered, so the caller's yes/no to it is understood.
    state.callback_offered = True
    return reply("out_of_scope", state.language), "out_of_scope", state.language
