# Predictions against measurements

38 runs in 19 configurations from results; means over the runs of a configuration, counts pooled. Pilot = fewer agents than the parish has: ratios shown, not tested.

## Configurations

| parish | model | agents | knowledge | cache | mode | dialogue | access | min partners | n | mutual | viol. before→after | agr. event | agr. parcel | cov. use | answers first-hand / heard / guess | conv./run | facts with hearer | false said / absorbed | 2-hop | tok/agent-day | uncached | cache share | register: supp / contr / unver | supp. rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | local | none | coordinated | off | open | 0 | 1 | 1.00 | 1→0 | 0.37 | 0.75 | 0.23 | 10 / 0 / 8 | 0.0 | 0 | 0 / 0 | 0 | 4987 | 2043 | 0.73 | 13 / 0 / 5 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | local | none | coordinated | on | open | 0 | 1 | 1.00 | 2→0 | 0.80 | 1.00 | 0.23 | 10 / 0 / 6 | 1.0 | 0 | 0 / 0 | 0 | 5700 | 2846 | 0.61 | 10 / 0 / 8 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | shared | implicit | coordinated | on | open | 0 | 1 | 1.00 | 1→0 | 1.00 | 1.00 | 0.82 | 62 / 0 / 0 | 1.0 | 0 | 0 / 0 | 0 | 12417 | 2676 | 0.86 | 53 / 0 / 10 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A17,A49,A51 | shared | implicit | independent | on | open | 0 | 1 | 0.00 | 0→0 | 1.00 | 0.97 | 1.00 | 68 / 0 / 0 | 0.0 | 0 | 0 / 0 | 0 | 10188 | 2022 | 0.87 | 58 / 0 / 10 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | local | none | coordinated | off | open | 0 | 3 | 1.00 | 35→0 | 0.49 | 0.81 | 0.22 | 90 / 0 / 59 | 0.0 | 0 | 0 / 0 | 0 | 5350 | 2203 | 0.72 | 102 / 0 / 47 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | local | none | coordinated | on | open | 0 | 4 | 1.00 | 46→3 | 0.56 | 0.76 | 0.19 | 119 / 8 / 47 | 6.2 | 20 | 0 / 0 | 0 | 6814 | 3604 | 0.57 | 171 / 1 / 56 | 0.99 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | local | none | coordinated | on | open | 2 | 3 | 1.00 | 49→0 | 0.57 | 0.80 | 0.17 | 90 / 7 / 21 | 10.3 | 30 | 0 / 0 | 1 | 8307 | 4265 | 0.59 | 170 / 2 / 28 | 0.99 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | local | none | coordinated | on | open | 3 | 3 | 1.00 | 41→3 | 0.56 | 0.85 | 0.19 | 89 / 8 / 27 | 10.7 | 32 | 0 / 0 | 0 | 8184 | 4281 | 0.57 | 159 / 0 / 50 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | local | none | coordinated | on | private | 0 | 3 | 1.00 | 9→0 | 0.57 | 0.86 | 0.19 | 90 / 2 / 31 | 6.0 | 5 | 0 / 0 | 0 | 6333 | 2774 | 0.68 | 127 / 0 / 48 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | shared | implicit | coordinated | on | open | 0 | 3 | 1.00 | 16→3 | 1.00 | 0.97 | 0.96 | 637 / 0 / 0 | 5.3 | 0 | 0 / 0 | 0 | 12691 | 2957 | 0.84 | 585 / 2 / 93 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51 | shared | implicit | independent | on | open | 0 | 3 | 0.05 | 3→3 | 1.00 | 0.97 | 0.98 | 670 / 0 / 0 | 0.3 | 0 | 0 / 0 | 0 | 9825 | 2061 | 0.86 | 584 / 0 / 88 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | all | local | none | coordinated | off | open | 0 | 1 | 1.00 | 49→1 | 0.51 | 0.96 | 0.19 | 46 / 0 / 92 | 0.0 | 0 | 0 / 0 | 0 | 5623 | 2377 | 0.71 | 78 / 0 / 60 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | all | local | none | coordinated | on | open | 0 | 2 | 1.00 | 169→3 | 0.63 | 0.90 | 0.12 | 91 / 3 / 67 | 29.0 | 24 | 1 / 0 | 0 | 7926 | 4548 | 0.52 | 233 / 1 / 75 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | all | shared | implicit | coordinated | on | open | 0 | 1 | 1.00 | 55→3 | 1.00 | 0.99 | 0.98 | 810 / 0 / 0 | 14.0 | 0 | 0 / 0 | 0 | 13229 | 3131 | 0.84 | 729 / 0 / 105 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | all | shared | implicit | independent | on | open | 0 | 1 | 0.06 | 0→0 | 1.00 | 0.97 | 0.98 | 759 / 0 / 0 | 2.0 | 0 | 0 / 0 | 0 | 9779 | 2114 | 0.86 | 664 / 1 / 99 | 1.00 |
| San Boldo | DeepSeek-V4.1-Flash-1017 | first5 | local | none | coordinated | on | open | 0 | 1 | 1.00 | 1→0 | 0.80 | 1.00 | 0.15 | 4 / 0 / 8 | 2.0 | 2 | 0 / 0 | 0 | 6252 | 2873 | 0.66 | 8 / 0 / 6 | 1.00 |
| San Boldo | Mistral-Small-3.2-24B-Instruct-2506 | first5 | local | none | coordinated | off | open | 0 | 1 | 1.00 | 2→0 | 0.43 | 0.97 | 0.28 | 4 / 0 / 18 | 0.0 | 0 | 0 / 0 | 0 | 5318 | 5318 | 0.00 | 11 / 0 / 11 | 1.00 |
| San Boldo | Mistral-Small-3.2-24B-Instruct-2506 | first5 | local | none | coordinated | on | open | 0 | 3 | 1.00 | 18→2 | 0.69 | 1.00 | 0.29 | 8 / 0 / 38 | 3.7 | 4 | 0 / 0 | 0 | 8532 | 8532 | 0.00 | 66 / 0 / 36 | 1.00 |
| San Boldo | Mistral-Small-3.2-24B-Instruct-2506 | first5 | shared | implicit | coordinated | on | open | 0 | 2 | 1.00 | 5→0 | 1.00 | 0.97 | 1.00 | – | 5.0 | – | – / – | – | 18497 | 18497 | 0.00 | 195 / 1 / 25 | 0.99 |

## Misinformation by configuration

| knowledge | mode | access | min partners | agents | n | facts with hearer | false facts with hearer (origin of all facts) | absorption false vs true | contaminated / contradicted answers | 2-hop | at open places | top-3 seat share |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| local | coordinated | open | 0 | 5 agents | 1 | 0 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs – | 0 / 0 = – | 0 | 1.00 | 1.00 |
| shared | coordinated | open | 0 | 5 agents | 1 | 0 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs – | 0 / 0 = – | 0 | 1.00 | 1.00 |
| shared | independent | open | 0 | 5 agents | 1 | 0 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs – | – / – = – | 0 | – | – |
| local | coordinated | open | 0 | 15 agents | 4 | 20 | 0 (1 misread, 5 guess, 0 hearsay, 0 extraction) | – vs 0.20 | 0 / 0 = – | 0 | 0.45 | 0.35 |
| local | coordinated | open | 2 | 15 agents | 3 | 30 | 0 (2 misread, 4 guess, 1 hearsay, 0 extraction) | – vs 0.20 | 0 / 0 = – | 1 | 0.52 | 0.32 |
| local | coordinated | open | 3 | 15 agents | 3 | 32 | 0 (0 misread, 2 guess, 0 hearsay, 0 extraction) | – vs 0.12 | 0 / 0 = – | 0 | 0.56 | 0.37 |
| local | coordinated | private | 0 | 15 agents | 3 | 5 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs 0.40 | 0 / 0 = – | 0 | 1.00 | 0.42 |
| shared | coordinated | open | 0 | 15 agents | 3 | 0 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs – | 0 / 2 = 0.00 | 0 | 0.36 | 0.35 |
| shared | independent | open | 0 | 15 agents | 3 | 0 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs – | 0 / 0 = – | 0 | 0.00 | 1.00 |
| local | coordinated | open | 0 | all | 2 | 24 | 1 (1 misread, 1 guess, 0 hearsay, 0 extraction) | 0.00 vs 0.00 | 0 / 0 = – | 0 | 0.41 | 0.14 |
| shared | coordinated | open | 0 | all | 1 | 0 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs – | 0 / 0 = – | 0 | 0.36 | 0.18 |
| shared | independent | open | 0 | all | 1 | 0 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs – | 0 / 1 = 0.00 | 0 | 0.00 | 0.75 |
| local | coordinated | open | 0 | first5 | 1 | 2 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs 0.00 | 0 / 0 = – | 0 | 0.50 | 0.75 |
| local | coordinated | open | 0 | first5 | 3 | 4 | 0 (0 misread, 0 guess, 0 hearsay, 0 extraction) | – vs 0.00 | 0 / 0 = – | 0 | 0.88 | 0.79 |

Origin: misread = the speaker knew the parcel first-hand and said a false value; guess = the speaker knew neither first-hand nor by hearsay; hearsay = heard earlier the same day; extraction = nobody said the value, the fact-extraction step wrote it. Contaminated = contradicted interview answers whose provenance is heard.

## San Boldo · DeepSeek-V4.1-Flash-1017 · agents A1,A3,A17,A49,A51

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | 0.00 (3 declared, n=1) | pilot: would hold |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all baseline runs pooled) | after / before <= 0.30 | 0.00 (4 → 0, n=3) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | 0.37 (30 pairs, n=1); by field: kind 0.00, start_hour 0.10, location 1.00 (given by the event name) | pilot: would hold |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | 1.00 (30 pairs, n=1) | pilot: would hold |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | 1.00 (92 pairs, n=1) | pilot: would hold |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 1.00 − 0.78 = +0.22 (3 talked pairs, n=1) | pilot: would hold (too few talked pairs) |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | 0.23 vs 0.23 = +0.000 | pilot: would be refuted |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 0 facts reached a hearer; fidelity 0/0; guess 6 vs 8 with dialogue off; n=1 | no heard answer in the interview window |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local (coordinated, dialogue on) | tokens_per_agent_day ratio >= 1.5 | 2.18 (12417 / 5700); uncached 0.94 | pilot: would hold |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache; implicit share 0.86 (exploratory) |
| P11 | Asking for more meetings makes facts travel further | local, coordinated, dialogue on; min-partners 0 vs 3 | talked pairs/run (3) >= 1.5 × (0); two-hop >= 1; gain >= 0.10 | – | not run |
| P12 | More information per conversation is not more accurate information | local, dialogue on, all runs pooled (observational) | false-fact rate (3+ facts) >= false-fact rate (1 fact) − 0.10, >= 20 facts per bin | 1 fact: – false of 0; 3 or more: – false of 0; absorption – vs – | too few facts to say |
| P13 | With the access rule, talk concentrates at the open premises and on the people who hold them | local, coordinated, dialogue on; access private vs open | at open places = 1.00; top-3 seat share >= 0.50; conversations/run >= 0.5 × baseline | – | not run |

## San Boldo · DeepSeek-V4.1-Flash-1017 · agents A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | 0.05 (45 declared, n=3) | pilot: would hold |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all baseline runs pooled) | after / before <= 0.30 | 0.06 (97 → 6, n=10) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | 0.49 (903 pairs, n=3); by field: kind 0.27, start_hour 0.21, location 1.00 (given by the event name) | pilot: would hold |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | 1.00 (945 pairs, n=3) | pilot: would hold |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | 0.97 (4010 pairs, n=3) | pilot: would hold |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 0.86 − 0.55 = +0.32 (75 talked pairs, n=4) | pilot: would hold |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | 0.19 vs 0.22 = -0.028 | pilot: would be refuted |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 20 facts reached a hearer; fidelity 8/8 = 1.00; guess 47 vs 59 with dialogue off; n=4 | pilot: would hold |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local (coordinated, dialogue on) | tokens_per_agent_day ratio >= 1.5 | 1.86 (12691 / 6814); uncached 0.82 | pilot: would hold |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache; implicit share 0.84 (exploratory) |
| P11 | Asking for more meetings makes facts travel further: more talked pairs, two-hop spread, gain of talking kept | local, coordinated, dialogue on; min-partners 0 vs 3 | talked pairs/run (3) >= 1.5 × (0); two-hop >= 1 pooled; talked − not talked (3) >= 0.10 | talked pairs/run 6.2 → 10.7; two-hop 0 → 0; gain 0.31 (n=3, 39 agent-days short of the target); level 2: 10.3 pairs/run, 2-hop 1 | pilot: would be refuted |
| P12 | More information per conversation is not more accurate information | local, dialogue on, all runs pooled (observational) | false-fact rate (3+ facts) >= false-fact rate (1 fact) − 0.10, >= 20 facts per bin | 1 fact: 0.00 false of 5; 3 or more: 0.00 false of 72; absorption 0.60 vs 0.29 | too few facts to say |
| P13 | With the access rule, talk concentrates at the open premises and on the people who hold them | local, coordinated, dialogue on; access private vs open | at open places = 1.00; top-3 seat share >= 0.50; conversations/run >= 0.5 × baseline | at open places 1.00 (baseline 0.45); top-3 seat share 0.42 (baseline 0.35); conversations/run 6.0 vs 6.2; facts with a hearer 5 vs 20 (n=3) | pilot: would be refuted |

## San Boldo · DeepSeek-V4.1-Flash-1017 · agents all

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | 0.06 (68 declared, n=1) | holds |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all baseline runs pooled) | after / before <= 0.30 | 0.03 (273 → 7, n=4) | holds |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | 0.51 (3978 pairs, n=1); by field: kind 0.22, start_hour 0.29, location 1.00 (given by the event name) | refuted |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | 1.00 (3978 pairs, n=1) | holds |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | 0.99 (20104 pairs, n=1) | holds |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 0.88 − 0.63 = +0.26 (174 talked pairs, n=2) | holds |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | 0.12 vs 0.19 = -0.067 | refuted |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 24 facts reached a hearer; fidelity 3/3 = 1.00; guess 67 vs 92 with dialogue off; n=2 | holds |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local (coordinated, dialogue on) | tokens_per_agent_day ratio >= 1.5 | 1.67 (13229 / 7926); uncached 0.69 | holds |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache; implicit share 0.84 (exploratory) |
| P11 | Asking for more meetings makes facts travel further | local, coordinated, dialogue on; min-partners 0 vs 3 | talked pairs/run (3) >= 1.5 × (0); two-hop >= 1; gain >= 0.10 | – | not run |
| P12 | More information per conversation is not more accurate information | local, dialogue on, all runs pooled (observational) | false-fact rate (3+ facts) >= false-fact rate (1 fact) − 0.10, >= 20 facts per bin | 1 fact: 1.00 false of 1; 3 or more: 0.00 false of 7; absorption 0.00 vs 0.14 | too few facts to say |
| P13 | With the access rule, talk concentrates at the open premises and on the people who hold them | local, coordinated, dialogue on; access private vs open | at open places = 1.00; top-3 seat share >= 0.50; conversations/run >= 0.5 × baseline | – | not run |

## San Boldo · DeepSeek-V4.1-Flash-1017 · agents first5

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | – | not run |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all baseline runs pooled) | after / before <= 0.30 | 0.00 (1 → 0, n=1) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | – | not run |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | – | not run |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | – | not run |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 1.00 − 0.75 = +0.25 (6 talked pairs, n=1) | pilot: would hold (too few talked pairs) |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | – | not run |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 2 facts reached a hearer; fidelity 0/0; guess 8 vs None with dialogue off; n=1 | no heard answer in the interview window |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local | tokens_per_agent_day ratio >= 1.5 | – | not run |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache |
| P11 | Asking for more meetings makes facts travel further | local, coordinated, dialogue on; min-partners 0 vs 3 | talked pairs/run (3) >= 1.5 × (0); two-hop >= 1; gain >= 0.10 | – | not run |
| P12 | More information per conversation is not more accurate information | local, dialogue on, all runs pooled (observational) | false-fact rate (3+ facts) >= false-fact rate (1 fact) − 0.10, >= 20 facts per bin | 1 fact: – false of 0; 3 or more: – false of 0; absorption – vs – | too few facts to say |
| P13 | With the access rule, talk concentrates at the open premises and on the people who hold them | local, coordinated, dialogue on; access private vs open | at open places = 1.00; top-3 seat share >= 0.50; conversations/run >= 0.5 × baseline | – | not run |

## San Boldo · Mistral-Small-3.2-24B-Instruct-2506 · agents first5

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | mutual rate < 0.20 | – | not run |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated (all baseline runs pooled) | after / before <= 0.30 | 0.08 (25 → 2, n=6) | pilot: would hold |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event < 0.50 | 0.43 (30 pairs, n=1); by field: kind 0.20, start_hour 0.10, location 1.00 (given by the event name) | pilot: would hold |
| P4 | One shared description makes the event consistent | shared, coordinated | agreement_event >= 0.90 | 1.00 (60 pairs, n=2) | pilot: would hold |
| P5 | Parcels known from the shared register are answered consistently | shared, coordinated | agreement_parcel >= 0.95 | 0.97 (320 pairs, n=2) | pilot: would hold |
| P6 | Pairs that talked agree more about the event than pairs that did not | local, dialogue on | talked − not talked >= 0.15, talked pairs >= 20 | 0.79 − 0.64 = +0.15 (31 talked pairs, n=3) | pilot: would hold |
| P7 | Conversations raise coverage of parcel questions | local, dialogue on vs off | coverage rises by >= 0.05 | 0.29 vs 0.28 = +0.017 | pilot: would be refuted |
| P7b | Conversations carry parcel facts to agents who did not know them first-hand (post hoc) | local, dialogue on | volume >= 1 fact per run, fidelity >= 0.80 | volume 4 facts reached a hearer; fidelity 0/0; guess 38 vs 18 with dialogue off; n=3 | no heard answer in the interview window |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge | shared-implicit vs local (coordinated, dialogue on) | tokens_per_agent_day ratio >= 1.5 | 2.17 (18497 / 8532); uncached 2.17 | pilot: would hold |
| P9 | The explicit cache serves at least 60% of prompt tokens | shared-explicit | cached / prompt >= 0.6 | – | not applicable: no explicit cache; implicit share 0.00 (exploratory) |
| P11 | Asking for more meetings makes facts travel further | local, coordinated, dialogue on; min-partners 0 vs 3 | talked pairs/run (3) >= 1.5 × (0); two-hop >= 1; gain >= 0.10 | – | not run |
| P12 | More information per conversation is not more accurate information | local, dialogue on, all runs pooled (observational) | false-fact rate (3+ facts) >= false-fact rate (1 fact) − 0.10, >= 20 facts per bin | 1 fact: 0.00 false of 2; 3 or more: – false of 0; absorption 0.00 vs – | too few facts to say |
| P13 | With the access rule, talk concentrates at the open premises and on the people who hold them | local, coordinated, dialogue on; access private vs open | at open places = 1.00; top-3 seat share >= 0.50; conversations/run >= 0.5 × baseline | – | not run |

## P10 · across parishes

| P | prediction | configuration | refuted if not | measured | verdict |
|---|---|---|---|---|---|
| P10 | Prompt tokens per agent-day grow linearly with parish records (shared) | San Fantin and a third parish vs San Boldo | token ratio tracks the records ratio | – | not run: only San Boldo so far |
