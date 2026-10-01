# Pre-registered predictions (commit this file BEFORE the first real run)

Setup: parish San Boldo (59 records, 52 agents), one day, 06:00-21:00, model as in 2025 (gemini-2.5-flash) unless changed here.
Each prediction states what would refute it. Edit the numbers as a group, then `git commit` with a date.

| # | Prediction | Refuted if |
|---|---|---|
| P1 | Independent mode: fewer than 20% of declared meetings are mutual | meeting_mutual_rate >= 0.20 |
| P2 | Independent mode: at least 5 fact conflicts between agents across the parish | fact_conflicts < 5 |
| P3 | Independent mode: among checkable claims (supported + contradicted), at least 10% are contradicted by the register | contradicted / (supported + contradicted) < 0.10 |
| P4 | Coordinated mode: one repair round removes at least 70% of pre-commit violations (2025: gains come in round 1) | violations_after_repair / violations_before_repair > 0.30 |
| P5 | Coordinated mode costs at most 1.6x the tokens per agent-day of independent mode | ratio > 1.6 |
| P6 | Prompt tokens per agent-day grow linearly with the number of parish records, because every prompt carries the whole register of the parish | San Fantin / San Boldo ratio outside 1.1-1.4 (records ratio 74/59 = 1.25) |
| P7 | If implicit caching works, cached tokens exceed 50% of prompt tokens after the first agent | cached_tokens / prompt_tokens < 0.5 |

Consequence of P6 if it holds: the largest parish (1,756 records) would need ~30x the context per agent,
so a whole-city run needs spatially local context (neighbouring parcels only). That is the scaling result to measure after week 8.
