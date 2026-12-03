"""
Silicon University - Student Support Chatbot (SERVER)

What is new compared to the first version
  1. Spelling correction   - "hostl fees", "plcement" are understood (difflib, built into Python)
  2. Synonyms / phrases    - "time table", "wi fi", "b.tech", "hall ticket" are normalised first
  3. Multi-question answer - "fees and hostel details" answers BOTH topics
  4. Conversation memory   - "fees?" then "what about mba?" -> gives the MBA fee
  5. Course-specific reply - "fee for mba" gives only the MBA fee, not the whole table
  6. "Did you mean...?"    - when it cannot answer, it suggests the closest topics
  7. Unanswered log        - questions it could not answer are saved to unanswered.txt
                             so the admin knows what to add next
  8. Bug fixes             - "is the wifi fine" no longer gives the fee-payment answer;
                             "goodbye" now closes the connection like "bye"

Only the Python standard library is used - nothing to install.
"""
import difflib
import os
import re
import socket
import threading
from datetime import datetime

# NOTE: INTENTS below contain sample/demo answers. Verify all policies, fees, contacts,\n# dates, and facilities with Silicon University before publishing for real student use.\n# ---------------- SETTINGS (change these for your university) ----------------
UNIVERSITY_NAME = "Silicon University"
HOST = "127.0.0.1"      # use "0.0.0.0" to accept connections from other PCs
PORT = 5000
LOG_FILE = "chat_log.txt"
UNANSWERED_FILE = "unanswered.txt"
# -----------------------------------------------------------------------------

log_lock = threading.Lock()

# Rule-based "AI": keyword matching.
#   "word"      -> must match the whole word  (so "hi" does NOT match "which")
#   "word*"     -> matches any word starting with it ("exam*" -> exam, exams, examination)
#   "two words" -> matches the phrase
# Each topic: (name, keywords, reply).
# The bot counts how many keywords of each topic appear and picks the topic with the most.
# On a tie the topic that comes first wins, so specific topics first, general ones last.
INTENTS = [
    # ---------------- admission: money, dates, process ----------------
    ("refund", ["refund*", "cancel*", "withdraw*"],
     "You can cancel your admission before 15 July for a refund of the fee minus a Rs 5,000 processing charge. "
     "After that no refund is given."),

    # "fine" alone removed: it wrongly caught "is the wifi fine". "late fine" is a phrase now.
    ("payment", ["pay", "payment", "paying", "installment*", "emi", "challan", "dues", "late fine", "late fee"],
     "Fees can be paid online on the student portal (UPI / net banking / card), by Demand Draft in favour of the "
     "university, or in two installments per year. A late fine of Rs 100 per day applies after the due date."),

    ("application fee", ["application fee", "application fees", "form fee", "form fees",
                         "registration fee", "registration fees"],
     "The application fee is Rs 1,000 (Rs 500 for SC/ST candidates), payable online."),

    ("deadline", ["deadline*", "last date", "closing", "due date"],
     "Applications open every April and close on 30 June. Counselling starts in the first week of July."),

    ("counselling", ["counselling", "counseling"],
     "Counselling starts in the first week of July. Shortlisted students are called by email/SMS, must bring "
     "original documents and choose a branch based on rank."),

    ("entrance exam", ["entrance*", "jee", "ojee", "entrance exam", "entrance test"],
     "We accept JEE Main, OJEE and the university's own entrance test score for B.Tech. "
     "BCA/MCA/MBA accept the university test or state-level scores."),

    ("seats", ["seat*", "intake", "capacity", "vacanc*"],
     "Approximate seats: CSE 120, ECE 60, EEE 60, Mech 60, Civil 60, BCA 60, MCA 30, MBA 60."),

    ("lateral entry", ["lateral", "diploma", "transfer", "migration"],
     "Diploma holders can join B.Tech directly in the 2nd year through lateral entry, based on diploma marks (min 60%)."),

    ("reservation", ["reservation*", "quota*", "category", "caste*", "obc", "ews"],
     "Reservation follows state government rules. A management quota of 15% is also available."),

    # ---------------- student life: academics ----------------
    ("timetable", ["timetable*", "schedule*", "class timing*", "lecture*", "routine"],
     "Class timetables are published on the student portal under 'Academics > Timetable' at the start of each semester. "
     "Classes run Monday to Saturday, 9:00 AM to 4:30 PM."),

    ("attendance", ["attendance", "shortage", "detained", "detention"],
     "A minimum of 75% attendance is required in every subject to sit for the semester exams. "
     "Students with medical reasons can apply for condonation through their department head."),

    ("results", ["result*", "marks", "grade*", "cgpa", "sgpa", "marksheet*", "revaluation", "recheck*"],
     "Results are published on the student portal within 30 days of the last exam. "
     "For revaluation, apply within 7 days of the result with a fee of Rs 500 per subject."),

    ("exams", ["exam*", "internal*", "midterm*", "mid-term*", "semester exam*", "end sem*", "hall ticket*", "admit card*"],
     "Mid-semester exams are held in the 8th-9th week and end-semester exams in the last two weeks of the semester. "
     "Admit cards are available on the student portal one week before exams."),

    ("backlog", ["backlog*", "supplementary", "arrear*", "re-exam*", "reappear*"],
     "Supplementary exams are held twice a year. Register at the Examination Section with a fee of Rs 700 per paper."),

    ("scholarship", ["scholarship*", "stipend*", "financial aid", "waiver", "concession*", "merit"],
     "Merit scholarships of 25-100% are given for entrance rank / 12th marks above 90%, and for CGPA above 8.5 "
     "to continuing students. Government scholarships are handled by the Scholarship Cell, Admin Block, Room 12."),

    # ---------------- campus services ----------------
    ("library", ["library", "book*", "journal*", "e-resource*", "reading room"],
     "The central library is open 8 AM to 8 PM (Mon-Sat). Students can borrow 3 books for 14 days. "
     "E-journals are available from the campus network or via VPN."),

    ("hostel", ["hostel*", "accommodation", "mess", "warden", "room allotment", "stay"],
     "Separate hostels for boys and girls are available. Fee: Rs 60,000 per year including mess. "
     "Apply through the Hostel Office with your admission receipt."),

    ("transport", ["transport*", "bus", "buses", "route*", "shuttle"],
     "University buses run from major city points to the campus. Bus pass can be taken from the Transport Office "
     "(Rs 8,000 per semester)."),

    ("canteen", ["canteen", "food", "cafeteria", "lunch", "snacks", "cafe"],
     "The main canteen is open 8 AM to 7 PM. There is also a food court near the Student Centre."),

    ("wifi", ["wifi", "internet", "network", "portal login", "password", "lms"],
     "Campus Wi-Fi is free for students. Log in with your registration number and the password from the IT Cell. "
     "For a password reset, visit the IT Cell or visit the IT Cell."),

    ("id card", ["id card", "identity card", "icard"],
     "The student ID card is issued in the first month after admission. For a lost card, apply at the Admin Office "
     "with a Rs 200 duplicate fee."),

    ("documents", ["document*", "papers", "required documents"],
     "Required: 10th & 12th marksheets, transfer certificate, ID proof, passport photos, entrance score card."),

    ("certificates", ["bonafide", "certificate*", "tc", "transcript*", "noc"],
     "Bonafide, transcripts and other certificates can be requested on the student portal under 'Services'. "
     "They are ready within 3 working days."),

    ("eligibility", ["eligib*", "qualif*", "criteria", "percentage", "requirement*", "minimum marks"],
     "B.Tech: 12th with PCM, min 60%. BCA: 12th any stream, min 50%. MCA/MBA: any degree, min 50%."),

    ("placements", ["placement*", "package*", "recruiter*", "job*", "salary", "campus drive*", "company", "companies"],
     "The Training & Placement Cell arranges campus drives from the 6th semester. Average package is about Rs 5 LPA "
     "and the highest is Rs 18 LPA. Top recruiters include TCS, Infosys, Wipro, Accenture and Cognizant."),

    ("internship", ["internship*", "training", "industrial visit*", "project*"],
     "Students do a mandatory 6-8 week internship after the 6th semester. The Placement Cell shares openings on the portal."),

    ("clubs", ["club*", "society", "societies", "fest", "event*", "cultural", "technical", "extracurricular"],
     "We have technical, cultural, literary and social clubs. The annual tech fest is held in February and the cultural "
     "fest in October. Join through the Student Activity Centre."),

    ("sports", ["sport*", "gym", "ground", "cricket", "football", "basketball", "badminton", "swimming"],
     "The campus has a cricket and football ground, indoor courts, a gym and a swimming pool. "
     "Sports facilities are open 6 AM to 8 PM."),

    ("calendar", ["holiday*", "vacation*", "break", "calendar", "academic calendar", "semester start", "reopening"],
     "The academic calendar is on the university website under 'Academics'. Odd semester starts in July and even "
     "semester starts in January. Winter break is two weeks in late December."),

    ("facilities", ["facilit*", "lab", "labs", "amenities"],
     "Campus has a central library, modern labs, Wi-Fi, sports ground, gym and a canteen."),

    # ---------------- general admission info ----------------
    ("fees", ["fee", "fees", "cost", "tuition", "price", "charges"],
     "B.Tech fee is approx Rs 1,20,000 per year. BCA/MCA: Rs 70,000. MBA: Rs 1,00,000. "
     "Hostel is extra (Rs 60,000 per year including mess)."),

    ("courses", ["course*", "program*", "programme*", "branch*", "stream*", "department*", "degree*", "offer*"],
     "We offer B.Tech (CSE, ECE, EEE, Mech, Civil), BCA, MCA, MBA and Ph.D programs across five departments."),

    ("admission", ["apply", "application", "admission*", "process", "join", "register*"],
     "Apply online on the university portal, upload documents, pay the application fee, then attend counselling."),

    ("faculty", ["faculty", "professor*", "teacher*", "hod", "head of department", "mentor*", "advisor*"],
     "Faculty details and email IDs are listed on each department's page on the website. "
     "Every student is assigned a faculty mentor for the whole course."),

    ("grievance", ["complaint*", "grievance*", "ragging", "harassment", "problem", "issue", "feedback"],
     "You can submit grievances on the student portal under 'Grievance Cell'. "
     "For ragging or harassment, contact the university's designated anti-ragging cell."),

    ("medical", ["medical", "doctor", "health", "clinic", "hospital", "ambulance", "counsellor", "counselor"],
     "A health centre with a doctor is open 9 AM to 6 PM on campus, and ambulance service is available 24x7. "
     "A student counsellor is available on weekdays in the Student Centre."),

    ("location", ["where", "location", "address", "directions", "reach", "campus"],
     f"{UNIVERSITY_NAME} is located in Bhubaneswar, about 8 km from the railway station. "
     "University buses run from major city points."),

    ("timings", ["timing*", "time*", "open", "hours", "office"],
     "The administrative offices are open Monday to Saturday, 10 AM to 5 PM."),

    ("contact", ["contact*", "phone", "email", "call", "number"],
     "University Office: info@silicon.ac.in, Admissions: admissions@silicon.ac.in, "
     "Phone: 0674-1234567 (10 AM - 5 PM, Mon-Sat)."),

    ("thanks", ["thanks", "thank", "thankyou", "thx"],
     "You're welcome! Feel free to ask anything else about the university."),

    ("greeting", ["hello", "hi", "hey", "hii", "namaste", "good morning", "good afternoon", "good evening"],
     f"Hello! Welcome to {UNIVERSITY_NAME} Student Support. How can I assist you today?"),

    ("bye", ["bye", "exit", "quit", "goodbye"],
     f"Thank you for contacting {UNIVERSITY_NAME}. Goodbye!"),
]

# Small talk topics are never combined with real answers and never remembered as "last topic".
SMALL_TALK = {"thanks", "greeting", "bye"}

# ---- Course-specific details: "fee for mba" -> only the MBA line ----
COURSES = {"btech": "B.Tech", "bca": "BCA", "mca": "MCA", "mba": "MBA", "phd": "Ph.D"}
COURSE_DETAILS = {
    "fees": {"btech": "The B.Tech fee is approx Rs 1,20,000 per year.",
             "bca": "The BCA fee is approx Rs 70,000 per year.",
             "mca": "The MCA fee is approx Rs 70,000 per year.",
             "mba": "The MBA fee is approx Rs 1,00,000 per year."},
    "seats": {"btech": "B.Tech seats: CSE 120, ECE 60, EEE 60, Mech 60, Civil 60 (360 in total).",
              "bca": "BCA has about 60 seats.",
              "mca": "MCA has about 30 seats.",
              "mba": "MBA has about 60 seats."},
    "eligibility": {"btech": "B.Tech: 12th with Physics, Chemistry and Maths, minimum 60%.",
                    "bca": "BCA: 12th in any stream, minimum 50%.",
                    "mca": "MCA: any bachelor's degree, minimum 50%.",
                    "mba": "MBA: any bachelor's degree, minimum 50%."},
    "entrance exam": {"btech": "For B.Tech we accept JEE Main, OJEE or the university entrance test.",
                      "bca": "For BCA we accept the university entrance test or state-level scores.",
                      "mca": "For MCA we accept the university entrance test or state-level scores.",
                      "mba": "For MBA we accept the university entrance test or state-level scores."},
}

FALLBACK = "Sorry, I could not understand that. Please ask a clear question about the university."
INVALID = "Please type a valid question."

# "help" is an exact COMMAND: it only works when the whole message is one of these.
HELP_COMMANDS = {"help", "menu", "options", "topics", "help me", "what can i ask", "what can you do"}
HELP_REPLY = ("You can ask me about: courses, fees, eligibility, documents, deadline, application fee, entrance exam, "
              "seats, counselling, refund, lateral entry, reservation, scholarship, hostel, placements, timetable, "
              "attendance, exams, results, backlog, library, transport, canteen, wifi, ID card, certificates, "
              "internship, clubs & events, sports, academic calendar, faculty, grievance, medical, location, "
              "timings, contact. You can also ask two things at once, e.g. 'fees and hostel'.")

MAX_SUFFIX = 8    # "exam*" matches "exams", "examination" but not "examxyzqwerty"
MIN_KNOWN = 0.75  # at least 75% of the words in a message must be words the bot knows
SPELL_CUTOFF = 0.8  # how similar a typo must be to a known word to be corrected (0-1)

# ---- Step 1: phrase normalisation (done BEFORE anything else) ----
# Left side: regex of what students type. Right side: what the bot understands.
SYNONYMS = [
    (r"\btime\s*-?\s*tables?\b", "timetable"),
    (r"\bwi\s*-?\s*fi\b", "wifi"),
    (r"\bb\.?\s*tech\b", "btech"),
    (r"\bm\.?\s*b\.?\s*a\b", "mba"),
    (r"\bb\.?\s*c\.?\s*a\b", "bca"),
    (r"\bm\.?\s*c\.?\s*a\b", "mca"),
    (r"\bph\.?\s*d\b", "phd"),
    (r"\bi\s*-\s*card\b", "icard"),
    (r"\bextra\s*-\s*curricular\b", "extracurricular"),
    (r"\bcounsellng\b", "counselling"),
    (r"\bhow much\b", "fee"),            # "how much for hostel" is a money question
]

# Everyday words that may appear in a question but are not topics themselves.
STOPWORDS = set("""
a an the is are was were be been am i me my mine we our us you your yours it its this that these those
what when where which who whom whose why how can could will would shall should may might must do does did
have has had get got give tell show know want need like wish to of for in on at by with from about into
and or but if so not no yes please pls kindly any some there here more also just only very much many most
sir madam mam explain regarding information info details detail wanted looking see check find
come go going take make let lets name new old last first next per year years semester sem day days week
month months time today tomorrow now again still already other another each every all both either
student students university college available required needed possible able long
too than then them they their he she his her him up out off over under after before during between
mention ask asking question questions doubt query queries related procedure
btech tech b mba bca mca cse ece eee mech civil phd cs ai
room rooms girls boys girl boy ladies gents male female men women
amount total structure minimum maximum average highest lowest rank cutoff
policy policies rule rules accepted accept accepting allowed date dates start starts begin begins end ends
held conducted declared announced published release released charge hold
fine good ok okay record facility
""".split())

_VOCAB_EXACT, _VOCAB_PREFIX = set(), set()
for _name, _keywords, _reply in INTENTS:
    for _k in _keywords:
        for _w in _k.split():
            if _w.endswith("*"):
                _VOCAB_PREFIX.add(_w[:-1])
            else:
                _VOCAB_EXACT.add(_w)
# Words the spell-checker may correct TO (only reasonably long words, to avoid silly fixes)
SPELL_WORDS = sorted(w for w in _VOCAB_EXACT | _VOCAB_PREFIX | STOPWORDS if len(w) >= 4)


def matches(keyword, text):
    if keyword.endswith("*"):
        pattern = r"\b" + re.escape(keyword[:-1]) + r"\w{0,%d}\b" % MAX_SUFFIX   # starts-with match
    else:
        pattern = r"\b" + re.escape(keyword) + r"\b"                              # whole-word match
    return re.search(pattern, text) is not None


def is_known(word):
    if word in STOPWORDS or word in _VOCAB_EXACT:
        return True
    return any(word.startswith(p) and len(word) - len(p) <= MAX_SUFFIX for p in _VOCAB_PREFIX)


def normalise(msg):
    """lower-case, apply synonyms, then fix spelling mistakes word by word."""
    msg = msg.lower()
    for pattern, replacement in SYNONYMS:
        msg = re.sub(pattern, replacement, msg)

    def fix(m):
        word = m.group(0)
        if len(word) < 4 or is_known(word):
            return word
        close = difflib.get_close_matches(word, SPELL_WORDS, n=1, cutoff=SPELL_CUTOFF)
        return close[0] if close else word

    return re.sub(r"[a-z]+", fix, msg)


def looks_like_real_question(msg):
    """True only if at least MIN_KNOWN of the words are ones the bot knows."""
    words = re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", msg)
    if not words:
        return False
    known = sum(1 for w in words if is_known(w))
    return known / len(words) >= MIN_KNOWN


def score_intents(msg):
    """Return [(score, position, name, reply), ...] for every topic that matched, best first."""
    found = []
    for pos, (name, keywords, reply) in enumerate(INTENTS):
        score = sum(1 for k in keywords if matches(k, msg))
        if score:
            found.append((score, pos, name, reply))
    found.sort(key=lambda x: (-x[0], x[1]))   # higher score first; earlier topic wins ties
    return found


def mentioned_course(msg):
    for code in COURSES:
        if re.search(r"\b" + code + r"\b", msg):
            return code
    return None


def answer_for(name, reply, course):
    """Use the course-specific line when we have one, otherwise the general reply."""
    if course and course in COURSE_DETAILS.get(name, {}):
        return COURSE_DETAILS[name][course]
    return reply


def suggest_topics(raw_msg):
    """For the fallback: find topic names that look like words in the message."""
    names = [n for n, _, _ in INTENTS if n not in SMALL_TALK]
    hits = []
    for word in re.findall(r"[a-z]{3,}", raw_msg.lower()):
        if word in STOPWORDS:
            continue
        for n in difflib.get_close_matches(word, names, n=2, cutoff=0.75):
            if n not in hits:
                hits.append(n)
    return hits[:3]


def get_reply(msg, session=None):
    """
    Returns (reply_text, end_chat).
    session is a dict kept per client so the bot remembers the last topic.
    """
    if session is None:
        session = {}
    raw = msg
    if re.sub(r"[^a-z ]", "", msg.lower()).strip() in HELP_COMMANDS:    # exact command only
        return HELP_REPLY, False
    if len(re.findall(r"[a-z]", msg.lower())) < 2:      # empty, symbols or digits only
        return INVALID, False

    msg = normalise(msg)
    if not looks_like_real_question(msg):              # random / mixed-up text
        log_unanswered(raw)
        return FALLBACK, False

    found = score_intents(msg)
    course = mentioned_course(msg)

    # ---- Follow-up question: no topic matched, but a course was named ("what about mba?") ----
    if not found and course and session.get("last_topic"):
        name = session["last_topic"]
        reply = dict((n, r) for n, _, r in INTENTS)[name]
        return answer_for(name, reply, course), False

    if not found:
        log_unanswered(raw)
        tips = suggest_topics(raw)
        if tips:
            return FALLBACK + " Did you mean: " + ", ".join(tips) + "?", False
        return FALLBACK + " Type 'help' to see what I can answer.", False

    best_score, _, best_name, best_reply = found[0]

    # ---- Two questions in one message: "fees and hostel details" ----
    answers = [answer_for(best_name, best_reply, course)]
    if re.search(r"\band\b|&|,", msg):
        for score, _, name, reply in found[1:]:
            if name not in SMALL_TALK and best_name not in SMALL_TALK:
                answers.append(answer_for(name, reply, course))
                break   # at most two answers, to keep replies short

    if best_name not in SMALL_TALK:
        session["last_topic"] = best_name
    # each answer goes on its own line -> the client shows them as separate messages
    return "\n".join(answers), best_name == "bye"


# ---------------- TERMINAL COLOURS (only the screen is coloured; the log file stays plain) ----------------
os.system("")    # switches on colour support in the Windows terminal
RESET, BOLD, GREY = "\033[0m", "\033[1m", "\033[90m"
# Checked in this order ("Bot replies" / "says:" first, because the student's own text could
# contain any word; "disconnected" before "connected", because it contains that word).
COLOURS = {                        # message type -> colour
    "bot replies":  "\033[93m",    # yellow (what the bot answered)
    "says:":        "\033[96m",    # cyan   (what the student typed)
    "disconnected": "\033[91m",    # red
    "connected":    "\033[92m",    # green
    "started":      "\033[1;95m",  # bold magenta
    "stopped":      "\033[1;91m",  # bold red
}


def colour_for(text):
    for word, code in COLOURS.items():
        if word in text.lower():
            return code
    return ""


def banner():
    line = "=" * 62
    print(f"{COLOURS['started']}{line}")
    print(f"   {UNIVERSITY_NAME.upper()}  -  STUDENT SUPPORT CHATBOT SERVER")
    print(f"   Listening on {HOST}:{PORT}   |   Press Ctrl+C to stop")
    print(f"{line}{RESET}")
    print(f"{GREY}Colours:{RESET} {COLOURS['connected']}connected{RESET}  {COLOURS['says:']}student{RESET}  "
          f"{COLOURS['bot replies']}bot{RESET}  {COLOURS['disconnected']}disconnected{RESET}\n")


def log(text):
    stamp = f"[{datetime.now():%Y-%m-%d %H:%M:%S}]"
    with log_lock:
        print(f"{GREY}{stamp}{RESET} {colour_for(text)}{text}{RESET}")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{stamp} {text}\n")


def log_unanswered(msg):
    with log_lock:
        with open(UNANSWERED_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")


def send_line(conn, text):
    conn.sendall((text + "\n").encode("utf-8"))


def handle_client(conn, addr):
    log(f"Client connected: {addr}")
    session = {}      # this client's own memory (last topic asked)
    try:
        send_line(conn, f"Connected to {UNIVERSITY_NAME} Student Support. "
                        "Ask your question, or type 'bye' to exit.")
        # Read one line (= one message) at a time, so messages never get mixed up
        with conn.makefile("r", encoding="utf-8", errors="replace") as reader:
            for line in reader:
                msg = line.strip()
                if not msg:
                    continue
                log(f"{addr} says: {msg}")
                reply, end_chat = get_reply(msg, session)
                send_line(conn, reply)
                log(f"Bot replies to {addr}: {reply.replace(chr(10), ' | ')}")
                if end_chat:
                    break
    except (ConnectionResetError, BrokenPipeError):
        pass
    finally:
        conn.close()
        log(f"Client disconnected: {addr}")


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(5)
    banner()
    log(f"{UNIVERSITY_NAME} server started on {HOST}:{PORT}")
    try:
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        log("Server stopped")
    finally:
        server.close()


if __name__ == "__main__":
    main()
