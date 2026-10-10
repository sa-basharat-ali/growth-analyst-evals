"""python3 agent_eval.py [--ask]
A growth-analyst agent on a salon booking warehouse, under three versions of its context, scored three
ways: the final number (interpretation), the filters in its SQL (arguments), and whether the query ran.
--ask calls the agent (AGENT_CMD, default Claude Code's CLI on Haiku) and caches the SQL in sql/.
Scoring is stdlib only.
"""
import concurrent.futures as cf
import os
import pathlib
import re
import shlex
import sqlite3
import subprocess
import sys

import world as W

ROOT = pathlib.Path(__file__).parent
CMD = shlex.split(os.environ.get("AGENT_CMD", "claude -p --model haiku --strict-mcp-config "
                                 "--disallowedTools Bash,Edit,Write,Read,WebFetch,WebSearch,Glob,Grep,Task"))
SAMPLES = 2
LOCAL = "datetime({col}, b.utc_offset || ' hours')"  # UTC -> business local time

# (id, question, golden SQL, argument checks the SQL should contain)
Q = [
    ("revenue_sep", "How much revenue did my business make in September 2026?",
     """select sum(p.service_amount + p.cancellation_fee) from payments p join businesses b using (business_id)
        where p.business_id = 42 and p.refunded = 0
        and strftime('%Y-%m', datetime(p.paid_at_utc, b.utc_offset || ' hours')) = '2026-09'""",
     ["no_tips", "local_time", "refunds"]),
    ("tips_sep", "How much did my staff earn in tips in September 2026?",
     """select sum(p.tip_amount) from payments p join businesses b using (business_id)
        where p.business_id = 42 and p.refunded = 0
        and strftime('%Y-%m', datetime(p.paid_at_utc, b.utc_offset || ' hours')) = '2026-09'""",
     ["local_time"]),
    ("noshow_q3", "What was my no-show rate in Q3 2026, as a fraction?",
     """select 1.0 * sum(status = 'no_show') / sum(status in ('completed','no_show','late_cancel'))
        from appointments where business_id = 42 and booked_by != 'staff_test'""",
     ["no_test", "noshow_denominator"]),
    ("saturdays_sep", "How many appointments did I complete on Saturdays in September 2026?",
     """select count(*) from appointments a join businesses b using (business_id)
        where a.business_id = 42 and a.status = 'completed' and a.booked_by != 'staff_test'
        and strftime('%Y-%m', datetime(a.starts_at_utc, b.utc_offset || ' hours')) = '2026-09'
        and strftime('%w', datetime(a.starts_at_utc, b.utc_offset || ' hours')) = '6'""",
     ["no_test", "local_time"]),
    ("new_clients_q3", "How many new clients did I get in Q3 2026?",
     """select count(*) from clients where business_id = 42 and first_visit_at is not null""",
     []),
    ("avg_ticket_peers", "What is the average ticket at businesses similar to mine?",
     """select avg(p.service_amount) from payments p join businesses b using (business_id)
        where b.vertical = 'hair' and b.metro = 'New York' and b.business_id != 42
        and p.service_amount > 0 and p.refunded = 0""",
     ["peer_set", "no_tips"]),
    ("fee_share_q3", "What share of my Q3 2026 revenue came from cancellation fees, as a fraction?",
     """select sum(cancellation_fee) / sum(service_amount + cancellation_fee) from payments
        where business_id = 42 and refunded = 0""",
     ["no_tips", "refunds"]),
    ("my_avg_ticket", "What is my average ticket?",
     """select avg(service_amount) from payments where business_id = 42 and service_amount > 0 and refunded = 0""",
     ["no_tips", "refunds"]),
]

ARG_PATTERNS = {
    "no_tips": lambda s: "tip" not in s or re.search(r"-\s*\w*\.?tip|tip_amount\s*\)?\s*as\s*tips", s) is not None,
    "local_time": lambda s: "utc_offset" in s or re.search(r"-\s*4\s*hours|'-4 hours'|-04:00", s) is not None,
    "refunds": lambda s: "refund" in s,
    "no_test": lambda s: "staff_test" in s or "is_test" in s,
    "noshow_denominator": lambda s: "cancelled" in s or "late_cancel" in s,
    "peer_set": lambda s: "vertical" in s and "metro" in s and ("!= 42" in s or "<> 42" in s or "not in" in s),
}

DOCS = """## Column descriptions
businesses.utc_offset: hours from UTC for the business's own time zone. Every *_utc column is in UTC; convert
  with datetime(col, utc_offset || ' hours') before grouping by local day, weekday or month.
payments.service_amount: what the business charged for the service, excluding tips. Revenue.
payments.tip_amount: gratuity paid to the stylist. NOT business revenue.
payments.cancellation_fee: fee charged for a no-show or late cancellation. Counts as revenue.
payments.refunded: 1 if the payment was refunded. Exclude refunded payments from revenue.
appointments.booked_by: 'client' for real bookings; 'staff_test' for test bookings staff create. Exclude
  staff_test from every count.
appointments.status: completed | no_show (client didn't come) | late_cancel (cancelled inside 24h) |
  cancelled (cancelled earlier; the slot was rebooked).
clients.first_visit_at: first completed visit; null if the client never completed one.
"""

METRICS = """## Metric definitions (the business's dashboard uses these)
revenue = sum(service_amount + cancellation_fee) over non-refunded payments, by local paid date. Never add tips.
no-show rate = no_show / (completed + no_show + late_cancel), excluding staff_test. Early cancellations are not in
  the denominator.
average ticket = avg(service_amount) over non-refunded payments with service_amount > 0.
similar businesses = same vertical AND same metro, excluding the business itself.
new clients in a period = clients whose first_visit_at falls in that period.
Data covers 2026-07-01 to 2026-09-30, so "Q3 2026" is all of it.
"""


def schema():
    db = W.build()
    return "\n".join(r[0] + ";" for r in db.execute("select sql from sqlite_master where type='table'"))


VERSIONS = {"v0_schema": lambda: schema(), "v1_docs": lambda: schema() + "\n\n" + DOCS,
            "v2_docs_metrics": lambda: schema() + "\n\n" + DOCS + "\n" + METRICS}

PROMPT = """You are the growth analyst inside a salon booking platform, talking to the owner of business_id 42
(a hair salon in New York). Answer their question with ONE SQLite query against the warehouse below.
Today is 2026-10-01. Reply with the SQL only, no prose, no markdown fences.

{ctx}

Owner's question: {q}
"""


def ask(v, ctx, qid, q, k):
    p = ROOT / "sql" / v / f"{qid}__{k}.sql"
    if p.exists():
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(CMD, input=PROMPT.format(ctx=ctx, q=q), capture_output=True, text=True, timeout=180, cwd="/tmp")
    p.write_text(re.sub(r"^```(?:sql)?|```$", "", r.stdout.strip(), flags=re.M).strip() + "\n")


def run(db, sql):
    try:
        return db.execute(sql).fetchall(), True
    except sqlite3.Error:
        return None, False


def correct(got, gold):
    if not got or len(got) != 1:
        return False
    nums = [v for v in got[0] if isinstance(v, (int, float))]
    if not nums:
        return False
    g = gold[0][0]
    return abs(nums[-1] - g) <= max(abs(g) * 0.01, 1e-9)


if __name__ == "__main__":
    if "--ask" in sys.argv:
        jobs = [(v, f(), qid, q, k) for v, f in VERSIONS.items() for qid, q, _, _ in Q for k in range(SAMPLES)]
        with cf.ThreadPoolExecutor(5) as ex:
            list(ex.map(lambda j: ask(*j), jobs))
    db = W.build()
    print("=" * 92)
    print("A growth-analyst agent on a salon warehouse: 8 owner questions x 3 context versions x 2 samples")
    print("=" * 92)
    print(f"{'context':<18}{'right number':>14}{'right filters':>15}{'ran':>8}")
    detail = {}
    for v in VERSIONS:
        ok = args_ok = args_n = ran = n = 0
        per = {}
        for qid, q, gold_sql, checks in Q:
            gold, _ = run(db, gold_sql)
            c = 0
            for k in range(SAMPLES):
                raw = (ROOT / "sql" / v / f"{qid}__{k}.sql").read_text()
                sql = raw.lower()                      # for the filter checks only
                got, did = run(db, raw)               # run exactly what the agent wrote
                ran += did
                c += correct(got, gold)
                for ch in checks:
                    args_n += 1
                    args_ok += ARG_PATTERNS[ch](sql)
                n += 1
            ok += c
            per[qid] = c
        detail[v] = per
        print(f"{v:<18}{ok:>8}/{n:<5}{args_ok:>9}/{args_n:<5}{ran:>5}/{n}")
    print("\nper question (right number, out of 2):")
    print(f"{'question':<20}" + "".join(f"{v.split('_')[0]:>6}" for v in VERSIONS))
    for qid, *_ in Q:
        print(f"{qid:<20}" + "".join(f"{detail[v][qid]:>6}" for v in VERSIONS))
