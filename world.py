"""A synthetic warehouse for a booking and payments platform used by salons and spas.

300 businesses across 8 metros and 4 verticals, their staff, clients, appointments and payments.
The traps are the ones a growth-analyst agent hits on this kind of data:
  - payments include tips, which belong to the stylist, not the business
  - a no-show is not a late cancellation, and both are not a cancellation
  - appointment times are stored in UTC; a business's "Saturday" is in its own time zone
  - "similar businesses" means same vertical and metro, excluding the business itself
  - a raw appointments table still contains test bookings made by staff
Fixed seed. No real business, client or stylist.
"""
import random
import sqlite3
from datetime import datetime, timedelta

SEED = 125000
METROS = {"New York": -4, "Los Angeles": -7, "Chicago": -5, "Houston": -5, "Phoenix": -7, "Miami": -4,
          "Seattle": -7, "Atlanta": -4}  # UTC offset in September
VERTICALS = {"hair": (85, 180), "nails": (40, 75), "spa": (110, 220), "barber": (30, 55)}
START, END = datetime(2026, 7, 1), datetime(2026, 9, 30, 23, 59)
ME = 42  # the business asking


def build(path=":memory:"):
    rng = random.Random(SEED)
    db = sqlite3.connect(path)
    db.executescript("""
    create table businesses (business_id integer primary key, name text, vertical text, metro text, utc_offset integer,
        plan text, created_at text);
    create table staff (staff_id integer primary key, business_id integer, role text, is_test integer);
    create table clients (client_id integer primary key, business_id integer, first_visit_at text);
    create table appointments (appointment_id integer primary key, business_id integer, client_id integer,
        staff_id integer, service text, starts_at_utc text, status text, booked_by text, created_at_utc text);
    create table payments (payment_id integer primary key, appointment_id integer, business_id integer,
        service_amount real, tip_amount real, cancellation_fee real, refunded integer, paid_at_utc text);
    """)
    sid = cid = aid = pid = 0
    for b in range(1, 301):
        vert = rng.choice(list(VERTICALS))
        metro = rng.choice(list(METROS))
        if b == ME:
            vert, metro = "hair", "New York"
        db.execute("insert into businesses values (?,?,?,?,?,?,?)",
                   (b, f"Studio {b:03d}", vert, metro, METROS[metro], rng.choice(["standard", "pro"]), "2024-01-01"))
        n_staff = rng.randint(1, 8)
        staff = []
        for _ in range(n_staff):
            sid += 1
            staff.append(sid)
            db.execute("insert into staff values (?,?,?,?)", (sid, b, rng.choice(["stylist", "owner"]), 0))
        sid += 1
        test_staff = sid
        db.execute("insert into staff values (?,?,?,?)", (sid, b, "front_desk", 1))
        size = rng.lognormvariate(4.6, 0.6)
        rebook_p = rng.uniform(0.35, 0.7)
        noshow_p = rng.uniform(0.03, 0.10)
        lo, hi = VERTICALS[vert]
        clients = []
        n_clients = int(size)
        for _ in range(n_clients):
            cid += 1
            clients.append(cid)
            db.execute("insert into clients values (?,?,?)", (cid, b, None))
        firsts = {}
        for c in clients:
            t = START + timedelta(days=rng.randint(0, 40), hours=rng.randint(13, 23))
            while t < END:
                aid += 1
                r = rng.random()
                status = "no_show" if r < noshow_p else ("late_cancel" if r < noshow_p + 0.04 else
                                                         ("cancelled" if r < noshow_p + 0.12 else "completed"))
                st = rng.choice(staff)
                svc_price = round(rng.uniform(lo, hi), 2)
                db.execute("insert into appointments values (?,?,?,?,?,?,?,?,?)",
                           (aid, b, c, st, vert, t.strftime("%Y-%m-%d %H:%M"), status, "client",
                            (t - timedelta(days=rng.randint(1, 20))).strftime("%Y-%m-%d %H:%M")))
                if status == "completed":
                    firsts.setdefault(c, t)
                    pid += 1
                    db.execute("insert into payments values (?,?,?,?,?,?,?,?)",
                               (pid, aid, b, svc_price, round(svc_price * rng.uniform(0.12, 0.25), 2), 0.0,
                                int(rng.random() < 0.02), t.strftime("%Y-%m-%d %H:%M")))
                elif status in ("no_show", "late_cancel") and rng.random() < 0.6:
                    pid += 1
                    db.execute("insert into payments values (?,?,?,?,?,?,?,?)",
                               (pid, aid, b, 0.0, 0.0, round(svc_price * 0.5, 2), 0, t.strftime("%Y-%m-%d %H:%M")))
                if status != "completed" or rng.random() > rebook_p:
                    break
                t = t + timedelta(days=rng.randint(21, 56), hours=rng.choice([-2, 0, 1, 3]))
        # staff test bookings that never happened
        for _ in range(rng.randint(2, 6)):
            aid += 1
            t = START + timedelta(days=rng.randint(0, 90), hours=15)
            db.execute("insert into appointments values (?,?,?,?,?,?,?,?,?)",
                       (aid, b, clients[0], test_staff, vert, t.strftime("%Y-%m-%d %H:%M"), "completed", "staff_test",
                        t.strftime("%Y-%m-%d %H:%M")))
        for c, t in firsts.items():
            db.execute("update clients set first_visit_at = ? where client_id = ?", (t.strftime("%Y-%m-%d %H:%M"), c))
    db.commit()
    return db
