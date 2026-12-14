# Category-boundary audit · 36 runs

Parcels whose first-hand answers contradict the truth table. first-hand = the agent had the register line in its prompt. A high, repeated share with one value is a category boundary, not misinformation.

| parcel | field | truth | register text | first-hand wrong / answered | heard wrong / answered | guess wrong / answered | wrong values | verdict |
|---|---|---|---|---|---|---|---|---|
| BLD-0005 | use | warehouse | Magazen da Salumi | 89/278 | 2/10 | 3/4 | {'bottega': 91, 'other': 3} | category boundary candidate: `bottega` (0.32 of first-hand answers), propose composite row |
| BLD-0020 | use | house | Casa con orto | 19/237 | 0/0 | 0/116 | {'house_and_bottega': 19} | category boundary candidate: `house_and_bottega` (0.08 of first-hand answers), propose composite row |
| BLD-0027 | use | bottega | Bottegha vuota | 0/232 | 0/0 | 0/0 | {'shop': 4, 'workshop': 1} | below threshold |
| BLD-0037 | use | house_and_bottega | Casa, e Bottegha da Tentor | 0/216 | 0/7 | 0/95 | {'shop': 4} | below threshold |
