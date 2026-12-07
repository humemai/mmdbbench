# ab.py score: columnar prototype wheel (B) against the published dev1 wheel (A)

ab.py --noise, ABBA, round 0 dropped. Ratio B vs A, < 1 means the prototype is faster. gate = the figure feeds the stop rule.

| figure | gate | clean pairs | median B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| frame_mixed_i1_load_s | yes | 11 | 0.398 | [0.395, 0.399] | B better by 60 to 61 percent |
| rows_mixed_i1_load_s | yes | 12 | 0.437 | [0.434, 0.440] | B better by 56 to 57 percent |

**Result: ok (every gating figure has >= 10 clean pairs and CI width <= 0.10).**
