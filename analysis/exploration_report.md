# Wind data exploration

## Actuals

- Rows: 1488
- Range: 2026-01-02T00:00:00Z to 2026-02-01T23:30:00Z
- Expected half-hours in that range: 1488
- Present half-hours: 1488
- Missing half-hours: 0

None.

- Generation MW: min 1,695.0, mean 11,283.6, max 17,805.0

## Forecasts

- Rows: 14383
- Publish range: 2025-12-31T02:30:00Z to 2026-02-01T22:30:00Z
- Target start range: 2026-01-02T00:00:00Z to 2026-02-01T23:00:00Z
- Horizon hours: min 0.50, median 28.58, max 66.50

### Publishes per day

| date | publishes |
| --- | --- |
| 2025-12-31 | 8 |
| 2026-01-01 | 8 |
| 2026-01-02 | 8 |
| 2026-01-03 | 8 |
| 2026-01-04 | 8 |
| 2026-01-05 | 8 |
| 2026-01-06 | 8 |
| 2026-01-07 | 8 |
| 2026-01-08 | 8 |
| 2026-01-09 | 8 |
| 2026-01-10 | 8 |
| 2026-01-11 | 8 |
| 2026-01-12 | 8 |
| 2026-01-13 | 8 |
| 2026-01-14 | 8 |
| 2026-01-15 | 8 |
| 2026-01-16 | 8 |
| 2026-01-17 | 8 |
| 2026-01-18 | 8 |
| 2026-01-19 | 8 |
| 2026-01-20 | 8 |
| 2026-01-21 | 8 |
| 2026-01-22 | 8 |
| 2026-01-23 | 8 |
| 2026-01-24 | 8 |
| 2026-01-25 | 8 |
| 2026-01-26 | 8 |
| 2026-01-27 | 8 |
| 2026-01-28 | 8 |
| 2026-01-29 | 8 |
| 2026-01-30 | 8 |
| 2026-01-31 | 8 |
| 2026-02-01 | 8 |

### Publish time of day (UTC)

| time | count |
| --- | --- |
| 02:30 | 33 |
| 04:30 | 33 |
| 07:30 | 33 |
| 09:30 | 33 |
| 11:30 | 32 |
| 12:25 | 1 |
| 15:30 | 33 |
| 18:30 | 33 |
| 22:30 | 33 |

## On-the-hour forecast error by horizon

Each forecast is joined to the actual at the same start time. Error is forecast minus actual, in MW. Horizon buckets are left-closed.

| horizon_hours | count | mae | bias | rmse | p90_abs_error |
| --- | --- | --- | --- | --- | --- |
| 0-6 | 1488 | 1,654.1 | 1,428.5 | 2,114.0 | 3,421.7 |
| 6-12 | 1488 | 1,723.2 | 1,504.3 | 2,183.2 | 3,531.3 |
| 12-24 | 2976 | 1,880.3 | 1,698.0 | 2,358.9 | 3,803.0 |
| 24-36 | 2976 | 2,004.2 | 1,719.1 | 2,474.1 | 4,068.5 |
| 36-48 | 2945 | 2,233.8 | 1,900.1 | 2,775.9 | 4,410.2 |
| 48+ | 2510 | 2,307.4 | 1,415.0 | 2,922.8 | 4,958.3 |

## Latest publish available at 09:20 UTC

For each day from 2025-12-31 to 2026-02-01, the newest publish at or before 09:20 UTC. The table is the time-of-day of that publish.

| publish_time_utc | days |
| --- | --- |
| 07:30 | 33 |
