# Growth analyst evals

```
python3 agent_eval.py          # stdlib only: scores the 48 cached SQL answers
python3 agent_eval.py --ask    # optional: asks the agent again (Claude Code CLI)
```

An AI growth analyst inside a salon booking platform answers the owner's questions with SQL. How much
of its accuracy comes from the model, and how much from what the data team writes down?

A synthetic warehouse: 300 salons, spas, nail and barber shops in 8 metros, 58,650 appointments, 50,381
payments. The traps are the ones this kind of data really has: payments carry tips that belong to the
stylist; no-shows, late cancellations and early cancellations are different things; times are stored in
UTC; staff create test bookings; "similar businesses" has a definition. Fixed seed; no real business.

A real agent (Claude Haiku through the Claude Code CLI) answered 8 owner questions for one salon, twice
each, under three versions of its context. Each answer is scored the way agent teams score them: did the
SQL carry the right filters (tips, refunds, test bookings, local time, peer set), and is the number right.

| context the agent reads | right number | right filters | ran |
|---|---|---|---|
| schema only | 10/16 (63%) | 24/28 | 16/16 |
| + column docs (what each field means) | 13/16 (81%) | 26/28 | 16/16 |
| + metric definitions (revenue, no-show rate, average ticket, peer set) | **16/16** | **28/28** | 16/16 |

The agent handled time zones and kept tips out of revenue even from the schema alone. Every miss was a
definition:

- **Average ticket.** Schema only, it added tips: $157 against a true $132, 19% high. With column docs it
  dropped tips but averaged in the rows that are only a no-show fee: $130. Only the metric definition got
  $132.41. Docs describe columns; the number needs a rule.
- **Similar businesses.** Without a definition, one answer kept the salon itself in its own benchmark and
  another added tips.
- **No-show rate.** Without a definition, early cancellations went into the denominator.

## The part I got wrong

My first scoring made better context look harmful: tips and Saturday counts dropped from 2/2 to 0/2 once
the agent read the docs. The agent was right; my scorer lowercased each query before running it, which
turned `strftime('%Y-%m')` into `'%y-%m'`, a two-digit year, so every query that grouped by month
returned nothing. The context-aware queries were the ones using that pattern. The scorer now runs exactly
what the agent wrote and lowercases only for the filter checks.

## Files

| | |
|---|---|
| `world.py` | businesses, staff, clients, appointments, payments, test bookings |
| `agent_eval.py` | 8 owner questions with golden SQL, three context versions, scoring |
| `sql/` | the 48 queries the agent wrote, cached |

Syed Ahmed Basharat Ali · sabasharat.ali@gmail.com · basharat.net
