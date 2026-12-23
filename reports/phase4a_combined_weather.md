# Phase 4A: one request for all cities vs separate requests
- Run at 2026-12-23 20:12 IST.

## A. Live forecast for target 2026-12-24: 1 request (2.8 s) vs 10 requests
| City | Hours | Identical values | Window hours (of 21) = latest forecast |
|---|---:|---|---:|
| Jaipur | 72 | yes | 3 |
| Delhi | 72 | yes | 2 |
| Mumbai | 72 | yes | 3 |
| Kolkata | 72 | yes | 2 |
| Chennai | 72 | yes | 2 |
| Bengaluru | 72 | yes | 2 |
| Hyderabad | 72 | yes | 2 |
| Lucknow | 72 | yes | 2 |
| Patna | 72 | yes | 2 |
| Ahmedabad | 72 | yes | 2 |

## B. `_previous_day1` 2026-11-23 → 2026-12-22: 1 request for all cities vs the stored training files
| City | Hours compared | Identical |
|---|---:|---:|
| Jaipur | 720 | 720 |
| Delhi | 720 | 720 |
| Mumbai | 720 | 720 |
| Kolkata | 720 | 720 |
| Chennai | 720 | 720 |
| Bengaluru | 720 | 720 |
| Hyderabad | 720 | 720 |
| Lucknow | 720 | 720 |
| Patna | 720 | 720 |
| Ahmedabad | 720 | 720 |
