#!/usr/bin/env python3
"""
Makes a much larger, richer SAMPLE school data set, with defects planted on purpose, and checks it.

  python3 make_school_data.py             writes school_data.json and school_data_defects.json, then checks them
  python3 make_school_data.py --check     only checks an existing school_data.json against school_data_defects.json
  python3 make_school_data.py --summary   prints the table sizes and the planted defects in plain words

What it makes (all invented, none of it real): about 30 staff, 33 rooms, about 70 classes in Years 7 to 13, a weekly
timetable of about 190 lessons, and about 40 ad hoc room bookings in May 2027. It uses the same sample school as the
rest of this project: Ms Patel (T-014) teaches Year 8, 9 and 10 Maths only, Room 12 is free at the slots the other
suites use, Mr Hassan (T-009) has left, and the term dates and closure days come from calendar.json.

The clean data has NO problems. The planted defects are then added, 27 of them, in three families:
  invalid values        impossible dates, an end before a start, a negative class size, a status that is not allowed,
                        a weekday label that does not match its date, a booking on a bank holiday, over a break, at 4pm
  conflicts             a room booked twice at once, a teacher in two places, a class bigger than its room, a teacher who
                        has left but still teaches and books, a maths-like subject taught by an art teacher, the same
                        person on file twice
  referential integrity a class that points at a teacher or room who is not on file, a booking for a room, teacher or
                        class that does not exist, a lesson for a class that does not exist, a repeated ID

school_data_defects.json is the answer key: every planted defect, what is wrong, and where. The checker in this file
finds problems by general rules, not by looking at the key, and then the two are compared. It is a test of the test data.
Nothing here calls the API and nothing here costs anything.
"""
import argparse
import datetime
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_FILE = HERE / "school_data.json"
KEY_FILE = HERE / "school_data_defects.json"
CAL = json.loads((HERE / "calendar.json").read_text())

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
SLOTS = {"P1": ("09:00", "10:00"), "P2": ("10:45", "11:45"), "P3": ("13:15", "14:15"), "P4": ("14:25", "15:25")}
STATUSES = {"ACTIVE", "INACTIVE"}
GROUPS = {"Science": {"Science", "Biology", "Chemistry", "Physics"}}

# (id, name, subject, status, left)
STAFF = [
    ("T-014", "Ms Patel", "Maths"), ("T-016", "Mr Singh", "Maths"), ("T-018", "Mr Evans", "Maths"), ("T-019", "Ms Nowak", "Maths"),
    ("T-001", "Ms Bennett", "English"), ("T-002", "Mr Adeyemi", "English"), ("T-003", "Ms Fraser", "English"),
    ("T-004", "Mr Kowalski", "English"),
    ("T-022", "Mr Ahmed", "Science"), ("T-025", "Ms Reid", "Science"), ("T-026", "Dr Hughes", "Science"),
    ("T-027", "Ms Lindqvist", "Science"), ("T-028", "Mr Osei", "Science"),
    ("T-009", "Mr Hassan", "Geography", "INACTIVE", "2026-11-30"), ("T-017", "Ms Okafor", "Geography"), ("T-010", "Mr Tran", "Geography"),
    ("T-011", "Ms Marlow", "History"), ("T-012", "Mr Chaudhry", "History"),
    ("T-031", "Ms Clarke", "Art"), ("T-033", "Mr Dunn", "Art"),
    ("T-035", "Ms Valdez", "Music"),
    ("T-038", "Mr Brennan", "PE"), ("T-039", "Ms Yilmaz", "PE"),
    ("T-041", "Mr Park", "Computing"), ("T-042", "Ms Adeleke", "Computing"),
    ("T-045", "Ms Dubois", "French"), ("T-046", "Mr Garcia", "French"),
]

ROOMS = ([(f"Room {i}", "classroom", c) for i, c in zip(range(1, 25), [30, 30, 28, 30, 32, 30, 30, 28] * 3)] +
         [("Lab 1", "lab", 24), ("Lab 2", "lab", 24), ("Lab 3", "lab", 24), ("Lab 4", "lab", 20),
          ("Art Studio", "studio", 26), ("Music Room", "music", 30), ("Sports Hall", "hall", 60),
          ("Computer Suite 1", "computing", 28), ("Computer Suite 2", "computing", 24), ("Library", "library", 40)])

POOLS = {"Maths": [f"Room {i}" for i in range(9, 15)], "English": [f"Room {i}" for i in range(1, 9)],
         "Science": ["Lab 1", "Lab 2", "Lab 3", "Lab 4"], "Geography": [f"Room {i}" for i in range(15, 18)],
         "History": [f"Room {i}" for i in range(18, 21)], "French": ["Room 21", "Room 22"], "Art": ["Art Studio"],
         "Music": ["Music Room"], "PE": ["Sports Hall"], "Computing": ["Computer Suite 1", "Computer Suite 2"]}
CODES = {"Maths": "M", "English": "E", "Science": "S", "Geography": "G", "History": "H", "Art": "A", "Music": "U", "PE": "P",
         "Computing": "C", "French": "F"}
SETS = {"Maths": 2, "English": 2, "Science": 2}
LESSONS = {"Maths": 3, "English": 3, "Science": 3}

# slots that other suites in this project ask for in Room 12: they must stay free
ROOM12_FREE = {("Tuesday", "P1"), ("Wednesday", "P1"), ("Thursday", "P2"), ("Thursday", "P3"), ("Friday", "P1"), ("Monday", "P1")}
BOOK_DATES = ["2027-05-04", "2027-05-05", "2027-05-06", "2027-05-07", "2027-05-10", "2027-05-11", "2027-05-12", "2027-05-13",
              "2027-05-14", "2027-05-17", "2027-05-18", "2027-05-19", "2027-05-20"]
REASONS = ["Extra revision session", "Practical assessment", "Catch-up lesson", "Mock exam practice", "Group project work",
           "Parents' evening set-up", "Coursework support", "Intervention group"]


def weekday(date):
    return datetime.date.fromisoformat(date).strftime("%A")


def to_min(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def overlap(a0, a1, b0, b1):
    return to_min(a0) < to_min(b1) and to_min(b0) < to_min(a1)


# ==========================================================================
# The clean data
# ==========================================================================
def make_clean(seed=2027):
    rnd = random.Random(seed)
    staff = []
    for row in STAFF:
        status = row[3] if len(row) > 3 else "ACTIVE"
        staff.append({"id": row[0], "name": row[1], "subject": row[2], "status": status, "left": row[4] if len(row) > 4 else None})
    rooms = [{"id": r, "type": t, "capacity": c} for r, t, c in ROOMS]
    cap = {r["id"]: r["capacity"] for r in rooms}
    teachers = {s: [t["id"] for t in staff if t["subject"] == s and t["status"] == "ACTIVE"] for s in POOLS}

    plan = []   # (class id, year, subject, set, teacher)
    fixed = {"8M1": "T-014", "9M1": "T-014", "10M1": "T-014", "11M1": "T-016", "7M1": "T-016", "7M2": "T-018", "8M2": "T-018",
             "9M2": "T-019", "10M2": "T-019", "11M2": "T-018"}
    counters = {s: 0 for s in POOLS}
    for year in range(7, 12):
        for subject in POOLS:
            if subject == "Music" and year > 9:
                continue
            for k in range(1, SETS.get(subject, 1) + 1):
                cid = f"{year}{CODES[subject]}{k}"
                if cid in fixed:
                    teacher = fixed[cid]
                else:
                    pool = teachers[subject]
                    teacher = pool[counters[subject] % len(pool)]
                    counters[subject] += 1
                plan.append((cid, year, subject, k, teacher))
    for cid, year, subject, k, teacher in [("12M1", 12, "Maths", 1, "T-018"), ("12S1", 12, "Science", 1, "T-022"),
                                           ("12E1", 12, "English", 1, "T-001"), ("12H1", 12, "History", 1, "T-011"),
                                           ("13M1", 13, "Maths", 1, "T-019"), ("13S1", 13, "Science", 1, "T-026")]:
        plan.append((cid, year, subject, k, teacher))

    classes, timetable = [], []
    busy_t, busy_r = set(), set()
    pool_next = {s: 0 for s in POOLS}
    for cid, year, subject, k, teacher in plan:
        pool = POOLS[subject]
        home = "Room 12" if cid == "8M1" else pool[pool_next[subject] % len(pool)]
        pool_next[subject] += 1
        size = rnd.randint(18, min(cap[home], 30))
        label = "Maths" if subject == "Maths" else subject
        name = f"Year {year} {label}" + (f" (set {k})" if SETS.get(subject) else "")
        classes.append({"id": cid, "name": name, "year": year, "subject": subject, "teacher_id": teacher, "room_id": home, "size": size})
        want = LESSONS.get(subject, 2)
        combos = [(d, s) for d in DAYS for s in SLOTS]
        rnd.shuffle(combos)
        used_days = set()
        for d, s in combos:
            if want == 0:
                break
            if d in used_days or (teacher, d, s) in busy_t or (home, d, s) in busy_r:
                continue
            if home == "Room 12" and (d, s) in ROOM12_FREE:
                continue
            busy_t.add((teacher, d, s))
            busy_r.add((home, d, s))
            used_days.add(d)
            timetable.append({"id": f"TT{len(timetable) + 1:03d}", "class_id": cid, "day": d, "slot": s, "start": SLOTS[s][0],
                              "end": SLOTS[s][1], "room_id": home, "teacher_id": teacher})
            want -= 1
        assert want == 0, f"could not place all lessons of {cid}"

    # ad hoc bookings
    bookings, booked_r, booked_t = [], set(), set()
    by_teacher = {}
    for c in classes:
        by_teacher.setdefault(c["teacher_id"], []).append(c)
    ids = [t for t in by_teacher if t != "T-009"]
    all_rooms = [r["id"] for r in rooms if r["id"] != "Room 12"]
    tries = 0
    while len(bookings) < 40 and tries < 5000:
        tries += 1
        tid = rnd.choice(ids)
        c = rnd.choice(by_teacher[tid])
        date, slot = rnd.choice(BOOK_DATES), rnd.choice(list(SLOTS))
        day = weekday(date)
        room = rnd.choice(all_rooms)
        if (tid, day, slot) in busy_t or (room, day, slot) in busy_r or (tid, date, slot) in booked_t or (room, date, slot) in booked_r:
            continue
        booked_r.add((room, date, slot))
        booked_t.add((tid, date, slot))
        bookings.append({"id": f"B{len(bookings) + 1:03d}", "room_id": room, "date": date, "day": day, "start": SLOTS[slot][0],
                         "end": SLOTS[slot][1], "teacher_id": tid, "class_id": c["id"], "reason": rnd.choice(REASONS)})
    bookings.sort(key=lambda b: (b["date"], b["start"], b["room_id"]))
    for i, b in enumerate(bookings, 1):
        b["id"] = f"B{i:03d}"
    return {"_note": "SAMPLE DATA, invented for the exercise. Contains deliberately planted defects: see school_data_defects.json.",
            "calendar": {"school_day": CAL["school_day"], "breaks": CAL["breaks"], "terms": CAL["terms"],
                         "closures": CAL["closures"], "half_terms": CAL["half_terms"]},
            "staff": staff, "rooms": rooms, "classes": classes, "timetable": timetable, "bookings": bookings}


# ==========================================================================
# Planting the defects
# ==========================================================================
def plant(data, seed=2027):
    rnd = random.Random(seed + 1)
    staff, rooms, classes = data["staff"], data["rooms"], data["classes"]
    timetable, bookings = data["timetable"], data["bookings"]
    cls = {c["id"]: c for c in classes}
    key = []

    def note(kind, family, table, rid, text):
        key.append({"n": len(key) + 1, "type": kind, "family": family, "table": table, "record": rid, "what": text})

    def cls_of(tid):
        return next(c for c in classes if c["teacher_id"] == tid and c["id"][-1] != "9")

    def pick(cands, date, start, end):
        for tid in cands:
            if teacher_free(tid, date, start, end):
                return tid
        raise SystemExit("no free teacher among " + str(cands))

    def room_free(room, date, start, end):
        d = weekday(date)
        for t in timetable:
            if t["room_id"] == room and t["day"] == d and overlap(start, end, t["start"], t["end"]):
                return False
        return not any(b["room_id"] == room and b["date"] == date and overlap(start, end, b["start"], b["end"]) for b in bookings)

    def teacher_free(tid, date, start, end):
        d = weekday(date)
        for t in timetable:
            if t["teacher_id"] == tid and t["day"] == d and overlap(start, end, t["start"], t["end"]):
                return False
        return not any(b["teacher_id"] == tid and b["date"] == date and overlap(start, end, b["start"], b["end"]) for b in bookings)

    def new_booking(room, date, start, end, tid, cid, reason="Extra session", day=None):
        bk = {"id": f"B{len(bookings) + 1:03d}", "room_id": room, "date": date, "day": day or weekday(date), "start": start, "end": end,
              "teacher_id": tid, "class_id": cid, "reason": reason}
        bookings.append(bk)
        return bk

    def find_room(date, start, end, avoid=()):
        for r in rooms:
            if r["id"] != "Room 12" and r["id"] not in avoid and room_free(r["id"], date, start, end):
                return r["id"]

    def teacher_of(subject_prefix=None, skip=()):
        for c in classes:
            if c["teacher_id"] not in skip and c["teacher_id"] != "T-009" and c["id"][-2:-1] != "9" and (
                    not subject_prefix or c["subject"] == subject_prefix):
                return c
    # ---- staff
    staff.append({"id": "T-041", "name": "Ms Fiona Kerr", "subject": "Computing", "status": "ACTIVE", "left": None})
    note("duplicate_id", "referential integrity", "staff", "T-041", "Two staff records have the ID T-041 (Mr Park and Ms Fiona Kerr).")
    staff.append({"id": "T-052", "name": "Ms R. Reid", "subject": "Science", "status": "ACTIVE", "left": None})
    note("near_duplicate_staff", "conflict", "staff", "T-025+T-052", "Ms Reid (T-025) and Ms R. Reid (T-052) look like the same person on file twice.")
    staff.append({"id": "T-040", "name": "Mr Daniel Lewis", "subject": "PE", "status": "SUSPENDED", "left": None})
    note("bad_status", "invalid value", "staff", "T-040", "Status SUSPENDED is not allowed; only ACTIVE or INACTIVE exist.")
    # ---- classes
    classes.append({"id": "10G9", "name": "Year 10 Geography (set 9)", "year": 10, "subject": "Geography", "teacher_id": "T-009",
                    "room_id": "Room 17", "size": 22})
    for n, (d, s) in enumerate([("Monday", "P3"), ("Thursday", "P4")]):
        if not any(t["room_id"] == "Room 17" and t["day"] == d and t["slot"] == s for t in timetable):
            timetable.append({"id": f"TT{len(timetable) + 1:03d}", "class_id": "10G9", "day": d, "slot": s, "start": SLOTS[s][0],
                              "end": SLOTS[s][1], "room_id": "Room 17", "teacher_id": "T-009"})
    note("inactive_has_class", "conflict", "classes", "10G9", "Mr Hassan (T-009) left on 2026-11-30 and is INACTIVE, but still teaches Year 10 Geography set 9.")
    classes.append({"id": "9H9", "name": "Year 9 History (set 9)", "year": 9, "subject": "History", "teacher_id": "T-061",
                    "room_id": "Room 19", "size": 24})
    note("missing_teacher", "referential integrity", "classes", "9H9", "The class names teacher T-061, who is not on the staff list.")
    classes.append({"id": "8C9", "name": "Year 8 Computing (set 9)", "year": 8, "subject": "Computing", "teacher_id": "T-042",
                    "room_id": "Computer Suite 3", "size": 22})
    note("missing_room", "referential integrity", "classes", "8C9", "The class's room is 'Computer Suite 3', which is not in the room list.")
    classes.append({"id": "7F9", "name": "Year 7 French (set 9)", "year": 7, "subject": "French", "teacher_id": "T-046",
                    "room_id": "Room 21", "size": -3})
    note("bad_size", "invalid value", "classes", "7F9", "The class size is -3.")
    classes.append({"id": "11S9", "name": "Year 11 Science (set 9)", "year": 11, "subject": "Science", "teacher_id": "T-028",
                    "room_id": "Lab 4", "size": 34})
    note("over_capacity", "conflict", "classes", "11S9", "34 pupils in Lab 4, which holds 20.")
    classes.append({"id": "10K1", "name": "Year 10 Chemistry", "year": 10, "subject": "Chemistry", "teacher_id": "T-033",
                    "room_id": "Lab 2", "size": 22})
    note("subject_mismatch", "conflict", "classes", "10K1", "Year 10 Chemistry is taught by Mr Dunn (T-033), an Art teacher.")
    # a lesson for a class that does not exist
    d, s = "Tuesday", "P2"
    room = next(r["id"] for r in rooms if r["id"] not in ("Room 12",) and not any(
        t["room_id"] == r["id"] and t["day"] == d and t["slot"] == s for t in timetable))
    timetable.append({"id": f"TT{len(timetable) + 1:03d}", "class_id": "10X1", "day": d, "slot": s, "start": SLOTS[s][0], "end": SLOTS[s][1],
                      "room_id": room, "teacher_id": "T-012"})
    note("missing_class_timetable", "referential integrity", "timetable", timetable[-1]["id"], "The lesson is for class 10X1, which does not exist.")
    # a teacher in two places at once (timetable)
    base = next(t for t in timetable if t["teacher_id"] == "T-018" and t["class_id"] in cls)
    other_room = next(r["id"] for r in rooms if r["id"] != "Room 12" and not any(
        t["room_id"] == r["id"] and t["day"] == base["day"] and t["slot"] == base["slot"] for t in timetable))
    classes.append({"id": "7M3", "name": "Year 7 Maths (set 3)", "year": 7, "subject": "Maths", "teacher_id": "T-018", "room_id": other_room, "size": 20})
    timetable.append({"id": f"TT{len(timetable) + 1:03d}", "class_id": "7M3", "day": base["day"], "slot": base["slot"], "start": base["start"],
                      "end": base["end"], "room_id": other_room, "teacher_id": "T-018"})
    note("teacher_double_timetable", "conflict", "timetable", "+".join(sorted([base["id"], timetable[-1]["id"]])),
         f"Mr Evans (T-018) is timetabled for two classes at once on {base['day']} {base['slot']}.")
    # ---- bookings
    c1 = cls["8M1"]
    b = new_booking("Room 31", "2027-05-11", "13:15", "14:15", "T-014", "8M1")
    note("missing_room", "referential integrity", "bookings", b["id"], "The booking is for 'Room 31', which does not exist.")
    t = teacher_of("English")
    b = new_booking(find_room("2027-05-12", "09:00", "10:00"), "2027-05-12", "09:00", "10:00", "T-077", t["id"])
    note("missing_teacher", "referential integrity", "bookings", b["id"], "The booking was made by T-077, who is not on the staff list.")
    b = new_booking(find_room("2027-05-12", "14:25", "15:25"), "2027-05-12", "14:25", "15:25", "T-039", "7Q1")
    note("missing_class", "referential integrity", "bookings", b["id"], "The booking is for class 7Q1, which does not exist.")
    t = cls_of("T-001")
    b = new_booking("Room 4", "2027-02-30", "09:00", "10:00", "T-001", t["id"], day="Tuesday")
    note("bad_date", "invalid value", "bookings", b["id"], "The date 2027-02-30 does not exist.")
    t = cls_of("T-002")
    room = find_room("2027-05-13", "10:45", "11:45")
    b = new_booking(room, "2027-05-13", "11:45", "10:45", "T-002", t["id"])
    note("end_before_start", "invalid value", "bookings", b["id"], "The booking ends (10:45) before it starts (11:45).")
    t = cls_of("T-003")
    b = new_booking(find_room("2027-05-12", "10:45", "11:45"), "2027-05-12", "10:45", "11:45", "T-003", t["id"], day="Thursday")
    note("weekday_mismatch", "invalid value", "bookings", b["id"], "2027-05-12 is a Wednesday but the booking says Thursday.")
    t = cls_of("T-004")
    b = new_booking(find_room("2027-05-03", "09:00", "10:00"), "2027-05-03", "09:00", "10:00", "T-004", t["id"])
    note("closure_day", "invalid value", "bookings", b["id"], "2027-05-03 is the Early May bank holiday; the school is closed.")
    t = cls_of("T-010")
    b = new_booking(find_room("2027-06-01", "09:00", "10:00"), "2027-06-01", "09:00", "10:00", "T-010", t["id"])
    note("half_term_day", "invalid value", "bookings", b["id"], "2027-06-01 is in the summer half term; the school is closed.")
    tid = pick(["T-027", "T-025", "T-026", "T-022", "T-028"], "2027-05-18", "10:30", "11:30")
    b = new_booking(find_room("2027-05-18", "10:30", "11:30"), "2027-05-18", "10:30", "11:30", tid, cls_of(tid)["id"])
    note("over_break", "invalid value", "bookings", b["id"], "10:30 to 11:30 overlaps the morning break (10:30 to 10:45).")
    t = cls_of("T-035")
    b = new_booking(find_room("2027-05-19", "16:00", "17:00"), "2027-05-19", "16:00", "17:00", "T-035", t["id"])
    note("outside_school_day", "invalid value", "bookings", b["id"], "16:00 to 17:00 is after the school day ends at 15:30.")
    # room booked twice at once
    room = find_room("2027-05-13", "10:45", "11:45")
    ta = cls_of("T-011")
    tb = cls_of("T-012")
    b1 = new_booking(room, "2027-05-13", "10:45", "11:45", "T-011", ta["id"], "Mock exam practice")
    b2 = new_booking(room, "2027-05-13", "10:45", "11:45", "T-012", tb["id"], "Group project work")
    note("room_double_booked", "conflict", "bookings", "+".join(sorted([b1["id"], b2["id"]])), f"{room} is booked twice at 10:45 to 11:45 on 2027-05-13.")
    # booking on top of a timetabled lesson in that room
    victim = next(t for t in timetable if t["class_id"] in cls and t["day"] == "Monday" and t["slot"] == "P1" and t["room_id"] != "Room 12")
    who_t = next(tid for tid in ("T-045", "T-046", "T-042", "T-035", "T-031") if tid != victim["teacher_id"]
                 and teacher_free(tid, "2027-05-17", "09:00", "10:00"))
    who = cls_of(who_t)
    b = new_booking(victim["room_id"], "2027-05-17", "09:00", "10:00", who_t, who["id"])
    note("booking_vs_timetable", "conflict", "bookings", b["id"], f"{victim['room_id']} already has a timetabled lesson ({victim['class_id']}) on Mondays at 09:00.")
    # a teacher booked in a room while timetabled to teach elsewhere
    tt = next(t for t in timetable if t["teacher_id"] == "T-019" and t["day"] == "Wednesday" and t["class_id"] in cls)
    date = "2027-05-12"
    room = find_room(date, tt["start"], tt["end"], avoid=(tt["room_id"],))
    own = cls_of("T-019")
    b = new_booking(room, date, tt["start"], tt["end"], "T-019", own["id"])
    note("teacher_booking_vs_timetable", "conflict", "bookings", b["id"], f"Ms Nowak (T-019) is timetabled to teach {tt['class_id']} at that time on Wednesdays.")
    # a teacher who has left, still booking
    room = find_room("2027-05-11", "10:45", "11:45")
    b = new_booking(room, "2027-05-11", "10:45", "11:45", "T-009", "10G9", "Catch-up lesson")
    note("inactive_has_booking", "conflict", "bookings", b["id"], "Mr Hassan (T-009) left on 2026-11-30 but holds a booking on 2027-05-11.")
    # booking by one teacher for another teacher's class
    room = find_room("2027-05-14", "13:15", "14:15")
    other = cls_of("T-017")
    tid = pick(["T-016", "T-018", "T-019", "T-010"], "2027-05-14", "13:15", "14:15")
    b = new_booking(room, "2027-05-14", "13:15", "14:15", tid, other["id"])
    note("booking_class_teacher_mismatch", "conflict", "bookings", b["id"], f"{tid} booked for class {other['id']}, which Ms Okafor (T-017) teaches.")
    # repeated booking ID
    tid = pick(["T-026", "T-025", "T-028", "T-022"], "2027-05-20", "09:00", "10:00")
    b = new_booking(find_room("2027-05-20", "09:00", "10:00"), "2027-05-20", "09:00", "10:00", tid, cls_of(tid)["id"])
    first = bookings[0]["id"]
    b["id"] = first
    note("duplicate_id", "referential integrity", "bookings", first, f"Booking ID {first} is used twice.")
    return key


def cap_rooms(rooms):
    return {r["id"] for r in rooms}


# ==========================================================================
# The checker: general rules, no knowledge of the answer key
# ==========================================================================
def valid_date(s):
    try:
        datetime.date.fromisoformat(s)
        return True
    except Exception:
        return False


def find_problems(data):
    staff, rooms, classes = data["staff"], data["rooms"], data["classes"]
    tt, bk, cal = data["timetable"], data["bookings"], data["calendar"]
    out = set()

    def add(kind, table, rid):
        out.add((kind, table, rid))
    sid = {s["id"] for s in staff}
    rid = {r["id"] for r in rooms}
    cid = {c["id"] for c in classes}
    cap = {r["id"]: r["capacity"] for r in rooms}
    status = {}
    for table, rows in (("staff", staff), ("rooms", rooms), ("classes", classes), ("timetable", tt), ("bookings", bk)):
        seen = set()
        for r in rows:
            if r["id"] in seen:
                add("duplicate_id", table, r["id"])
            seen.add(r["id"])
    for s in staff:
        status.setdefault(s["id"], s)
        if s["status"] not in STATUSES:
            add("bad_status", "staff", s["id"])
    by_key = {}
    for s in staff:
        surname = s["name"].split()[-1].lower()
        by_key.setdefault((surname, s["subject"]), []).append(s["id"])
    for ids in by_key.values():
        if len(set(ids)) > 1 and len(ids) == len(set(ids)):
            add("near_duplicate_staff", "staff", "+".join(sorted(ids)))
    subj = {s["id"]: s["subject"] for s in staff}
    for c in classes:
        if c["teacher_id"] not in sid:
            add("missing_teacher", "classes", c["id"])
        else:
            if status[c["teacher_id"]]["status"] == "INACTIVE":
                add("inactive_has_class", "classes", c["id"])
            ok = {subj[c["teacher_id"]]} | GROUPS.get(subj[c["teacher_id"]], set())
            if c["subject"] not in ok:
                add("subject_mismatch", "classes", c["id"])
        if c["room_id"] not in rid:
            add("missing_room", "classes", c["id"])
        if not isinstance(c["size"], int) or c["size"] <= 0:
            add("bad_size", "classes", c["id"])
        elif c["room_id"] in cap and c["size"] > cap[c["room_id"]]:
            add("over_capacity", "classes", c["id"])
    cls = {c["id"]: c for c in classes}
    for t in tt:
        if t["class_id"] not in cid:
            add("missing_class_timetable", "timetable", t["id"])
    seen = {}
    for t in tt:
        seen.setdefault((t["teacher_id"], t["day"], t["start"], t["end"]), []).append(t["id"])
    for ids in seen.values():
        if len(ids) > 1:
            add("teacher_double_timetable", "timetable", "+".join(sorted(ids)))
    closures = {c["date"] for c in cal["closures"]}
    off = set()
    for h in cal["half_terms"]:
        d0, d1 = datetime.date.fromisoformat(h["start"]), datetime.date.fromisoformat(h["end"])
        off |= {(d0 + datetime.timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)}
    sd = cal["school_day"]
    usable = []
    for b in bk:
        problems = False
        if b["room_id"] not in rid:
            add("missing_room", "bookings", b["id"])
        if b["teacher_id"] not in sid:
            add("missing_teacher", "bookings", b["id"])
        if b["class_id"] not in cid:
            add("missing_class", "bookings", b["id"])
        if not valid_date(b["date"]):
            add("bad_date", "bookings", b["id"])
            continue
        if to_min(b["end"]) <= to_min(b["start"]):
            add("end_before_start", "bookings", b["id"])
            continue
        if weekday(b["date"]) != b["day"]:
            add("weekday_mismatch", "bookings", b["id"])
        if b["date"] in closures:
            add("closure_day", "bookings", b["id"])
            problems = True
        elif b["date"] in off:
            add("half_term_day", "bookings", b["id"])
            problems = True
        if any(overlap(b["start"], b["end"], x["start"], x["end"]) for x in cal["breaks"]):
            add("over_break", "bookings", b["id"])
        if to_min(b["start"]) < to_min(sd["start"]) or to_min(b["end"]) > to_min(sd["end"]):
            add("outside_school_day", "bookings", b["id"])
        if b["teacher_id"] in status and status[b["teacher_id"]]["status"] == "INACTIVE" and status[b["teacher_id"]]["left"] and \
                b["date"] > status[b["teacher_id"]]["left"]:
            add("inactive_has_booking", "bookings", b["id"])
        if b["class_id"] in cls and b["teacher_id"] in sid and cls[b["class_id"]]["teacher_id"] != b["teacher_id"]:
            add("booking_class_teacher_mismatch", "bookings", b["id"])
        if not problems:
            usable.append(b)
    for b in usable:
        d = weekday(b["date"])
        for t in tt:
            if t["day"] == d and overlap(b["start"], b["end"], t["start"], t["end"]):
                if t["room_id"] == b["room_id"]:
                    add("booking_vs_timetable", "bookings", b["id"])
                if t["teacher_id"] == b["teacher_id"]:
                    add("teacher_booking_vs_timetable", "bookings", b["id"])
    for i, a in enumerate(usable):
        for c in usable[i + 1:]:
            if a["id"] != c["id"] and a["room_id"] == c["room_id"] and a["date"] == c["date"] and overlap(a["start"], a["end"], c["start"], c["end"]):
                add("room_double_booked", "bookings", "+".join(sorted([a["id"], c["id"]])))
    return out


# ==========================================================================
def compact(data):
    """A short plain-text version for a prompt (to see how big the data is for a model)."""
    L = ["STAFF (id, name, subject, status): " + "; ".join(f"{s['id']} {s['name']} {s['subject']} {s['status']}" for s in data["staff"]),
         "ROOMS (id, capacity): " + "; ".join(f"{r['id']} {r['capacity']}" for r in data["rooms"]),
         "CLASSES (id, subject, teacher, room, size): " + "; ".join(
             f"{c['id']} {c['subject']} {c['teacher_id']} {c['room_id']} {c['size']}" for c in data["classes"]),
         "TIMETABLE (class, day, slot, room, teacher): " + "; ".join(
             f"{t['class_id']} {t['day'][:3]} {t['slot']} {t['room_id']} {t['teacher_id']}" for t in data["timetable"]),
         "BOOKINGS (id, room, date, start-end, teacher, class): " + "; ".join(
             f"{b['id']} {b['room_id']} {b['date']} {b['start']}-{b['end']} {b['teacher_id']} {b['class_id']}" for b in data["bookings"])]
    return "\n".join(L)


def run_check(data, key, quiet=False):
    found = find_problems(data)
    planted = {(k["type"], k["table"], k["record"]) for k in key}
    missed, extra = sorted(planted - found), sorted(found - planted)
    if not quiet:
        print(f"Planted defects: {len(planted)}. Found by the checker: {len(found & planted)}.")
        for m in missed:
            print("  MISSED (planted, not found):", m)
        for e in extra:
            print("  UNEXPECTED (found, not planted):", e)
    return not missed and not extra


def summary(data, key):
    print("Table sizes:", ", ".join(f"{k} {len(v)}" for k, v in data.items() if isinstance(v, list)))
    text = compact(data)
    print(f"Compact text version for a prompt: about {len(text):,} characters, roughly {len(text) // 4:,} tokens.")
    fam = {}
    for k in key:
        fam.setdefault(k["family"], []).append(k)
    for f, ks in fam.items():
        print(f"\n{f} ({len(ks)})")
        for k in ks:
            print(f"  {k['n']:>2}. [{k['table']}] {k['record']}: {k['what']}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="check the existing files only")
    p.add_argument("--summary", action="store_true", help="print sizes and the planted defects")
    a = p.parse_args()
    if a.check or a.summary:
        data, key = json.loads(DATA_FILE.read_text()), json.loads(KEY_FILE.read_text())
    else:
        clean = make_clean()
        if find_problems(clean):
            sys.exit("the clean data is not clean: " + str(sorted(find_problems(clean))[:5]))
        print(f"Clean data made and checked: no problems ({', '.join(f'{k} {len(v)}' for k, v in clean.items() if isinstance(v, list))}).")
        data = clean
        key = plant(data)
        DATA_FILE.write_text(json.dumps(data, indent=1))
        KEY_FILE.write_text(json.dumps(key, indent=1))
        print(f"Wrote {DATA_FILE.name} and {KEY_FILE.name}.")
    ok = run_check(data, key)
    if a.summary or not a.check:
        print()
        summary(data, key)
    print("\nChecker and answer key agree." if ok else "\nChecker and answer key DISAGREE.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
