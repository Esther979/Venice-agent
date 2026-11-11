# Predictions against measurements

23 runs in 12 configurations from results; means over the runs of a configuration, counts pooled. Pilot = fewer agents than the parish has: ratios shown, not tested.

## Configurations

| parish | model | agents | knowledge | cache | mode | dialogue | n | mutual | viol. before→after | agr. event | agr. parcel | cov. use | answers first-hand / heard / guess | tok/agent-day | uncached | cache share | register: supp / contr / unver | supp. rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | local | none | coordinated | off | 1 | 1.00 | 1→0 | 0.37 | 0.75 | 0.23 | 10 / 0 / 8 | 4987 | 2043 | 0.73 | 13 / 3 / 2 | 0.81 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | local | none | coordinated | on | 1 | 1.00 | 2→0 | 0.80 | 1.00 | 0.23 | 10 / 0 / 6 | 5700 | 2846 | 0.61 | 15 / 1 / 2 | 0.94 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | shared | implicit | coordinated | on | 1 | 1.00 | 1→0 | 1.00 | 1.00 | 0.82 | 62 / 0 / 0 | 12417 | 2676 | 0.86 | 63 / 0 / 0 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | shared | implicit | independent | on | 1 | 0.00 | 0→0 | 1.00 | 0.97 | 1.00 | 68 / 0 / 0 | 10188 | 2022 | 0.87 | 67 / 1 / 0 | 0.99 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | local | none | coordinated | off | 3 | 1.00 | 35→0 | 0.49 | 0.81 | 0.22 | 90 / 0 / 59 | 5350 | 2203 | 0.72 | 39 / 6 / 5 | 0.87 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | local | none | coordinated | on | 3 | 1.00 | 33→3 | 0.57 | 0.77 | 0.19 | 89 / 7 / 31 | 6890 | 3485 | 0.60 | 45 / 4 / 2 | 0.92 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | shared | implicit | coordinated | on | 3 | 1.00 | 16→3 | 1.00 | 0.97 | 0.96 | 637 / 0 / 0 | 12691 | 2957 | 0.84 | 227 / 4 / 0 | 0.98 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | shared | implicit | independent | on | 3 | 0.05 | 3→3 | 1.00 | 0.97 | 0.98 | 670 / 0 / 0 | 9825 | 2061 | 0.86 | 218 / 3 / 0 | 0.99 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | first5 | local | none | coordinated | on | 1 | 1.00 | 1→0 | 0.80 | 1.00 | 0.15 | 4 / 0 / 8 | 6252 | 2873 | 0.66 | 10 / 2 / 2 | 0.83 |
| San Boldo | Mistral-Small-3.2-24B-Instruct-2506 | first5 | local | none | coordinated | off | 1 | 1.00 | 2→0 | 0.43 | 0.97 | 0.28 | 4 / 0 / 18 | 5318 | 5318 | 0.00 | 17 / 1 / 4 | 0.94 |
| San Boldo | Mistral-Small-3.2-24B-Instruct-2506 | first5 | local | none | coordinated | on | 3 | 1.00 | 18→2 | 0.69 | 1.00 | 0.29 | 8 / 0 / 38 | 8532 | 8532 | 0.00 | 88 / 0 / 14 | 1.00 |
| San Boldo | Mistral-Small-3.2-24B-Instruct-2506 | first5 | shared | implicit | coordinated | on | 2 | 1.00 | 5→0 | 1.00 | 0.97 | 1.00 | – | 18497 | 18497 | 0.00 | 215 / 1 / 5 | 1.00 |

## San Boldo · DeepSeek-V4.1-Flash-1017 · agents A1,A3,A17,A49,A51

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | 0.00 (3 declared, n=1) | pilot: would hold |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all runs pooled) | after / before <= 0.30 | 0.00 (4 → 0, n=3) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | 0.37 (30 pairs, n=1); by field: kind 0.00, start_hour 0.10, location 1.00 (given by the event name) | pilot: would hold |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | 1.00 (30 pairs, n=1) | pilot: would hold |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | 1.00 (92 pairs, n=1) | pilot: would hold |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 1.00 − 0.78 = +0.22 (3 talked pairs, n=1) | pilot: would hold (too few talked pairs) |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | 0.23 vs 0.23 = +0.000 | pilot: would be refuted |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 0 facts reached a hearer; fidelity 0/0; guess 6 vs 8 with dialogue off; n=1 | no heard answer in the interview window |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local (coordinated, dialogue on) | tokens_per_agent_day ratio >= 1.5 | 2.18 (12417 / 5700); uncached 0.94 | pilot: would hold |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache; implicit share 0.86 (exploratory) |

## San Boldo · DeepSeek-V4.1-Flash-1017 · agents A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | 0.05 (45 declared, n=3) | pilot: would hold |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all runs pooled) | after / before <= 0.30 | 0.07 (84 → 6, n=9) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | 0.49 (903 pairs, n=3); by field: kind 0.27, start_hour 0.21, location 1.00 (given by the event name) | pilot: would hold |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | 1.00 (945 pairs, n=3) | pilot: would hold |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | 0.97 (4010 pairs, n=3) | pilot: would hold |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 0.84 − 0.55 = +0.28 (60 talked pairs, n=3) | pilot: would hold |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | 0.19 vs 0.22 = -0.033 | pilot: would be refuted |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 17 facts reached a hearer; fidelity 7/7 = 1.00; guess 31 vs 59 with dialogue off; n=3 | pilot: would hold |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local (coordinated, dialogue on) | tokens_per_agent_day ratio >= 1.5 | 1.84 (12691 / 6890); uncached 0.85 | pilot: would hold |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache; implicit share 0.84 (exploratory) |

## San Boldo · DeepSeek-V4.1-Flash-1017 · agents first5

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | – | not run |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all runs pooled) | after / before <= 0.30 | 0.00 (1 → 0, n=1) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | – | not run |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | – | not run |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | – | not run |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 1.00 − 0.75 = +0.25 (6 talked pairs, n=1) | pilot: would hold (too few talked pairs) |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | – | not run |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 2 facts reached a hearer; fidelity 0/0; guess 8 vs None with dialogue off; n=1 | no heard answer in the interview window |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local | tokens_per_agent_day ratio >= 1.5 | – | not run |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache |

## San Boldo · Mistral-Small-3.2-24B-Instruct-2506 · agents first5

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | – | not run |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all runs pooled) | after / before <= 0.30 | 0.08 (25 → 2, n=6) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | 0.43 (30 pairs, n=1); by field: kind 0.20, start_hour 0.10, location 1.00 (given by the event name) | pilot: would hold |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | 1.00 (60 pairs, n=2) | pilot: would hold |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | 0.97 (320 pairs, n=2) | pilot: would hold |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 0.79 − 0.64 = +0.15 (31 talked pairs, n=3) | pilot: would hold |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | 0.29 vs 0.28 = +0.017 | pilot: would be refuted |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 4 facts reached a hearer; fidelity 0/0; guess 38 vs 18 with dialogue off; n=3 | no heard answer in the interview window |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local (coordinated, dialogue on) | tokens_per_agent_day ratio >= 1.5 | 2.17 (18497 / 8532); uncached 2.17 | pilot: would hold |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache; implicit share 0.00 (exploratory) |

## P10 · across parishes

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P10 | Prompt tokens per agent-day grow linearly with parish records (shared) | San Fantin and a third parish vs San Boldo | token ratio tracks the records ratio | – | not run: only San Boldo so far |
