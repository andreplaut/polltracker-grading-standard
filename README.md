# Polltracker Grading Standard (PGS): code and data

This repository holds the code and data behind the paper **"The Polltracker Grading Standard: Documented Grades of Pollsters' Past Accuracy and No Detected Persistence of Firm-Level Accuracy Across Election Cycles"** (December 2026).

Paper: forthcoming (working paper).

## What PGS is

PGS grades U.S. election pollsters on the accuracy of their past polls. For each poll taken within 21 days of a general election, it compares the poll's margin with the final result (certified returns through 2024; for 2026, results of called races, not yet certified), adjusts for how hard the race was to poll (office, cycle, days to the election, sample size), and nets out the error shared by all firms in the same cycle. Each firm's record combines its relative error, its bias net of the cycle-wide error and a herding penalty, with older cycles down-weighted. Short records are shrunk toward a prior estimated from the data (an empirical Bayes model). Firms with enough data get a letter grade (A+ to D); firms with less get a provisional band (A/B, B/C, C/D). A race-cluster bootstrap gives each score an 80% interval.

The method borrows heavily from FiveThirtyEight's pollster ratings (Silver, 2014; Rakich, 2023; Morris, 2024). Every constant is in `CFG0` at the top of `pgs.py`.

## Requirements

- Python 3.12.8 (any recent Python 3 should work)
- numpy 2.5.5

Nothing else is needed. All paths are relative, so **run every script from the repository root**.

**`PYTHONHASHSEED` does not matter.** The bootstrap seeds each firm's random draws with a CRC-32 checksum of its ID (`zlib.crc32`), not with Python's built-in `hash()`, so results do not depend on `PYTHONHASHSEED`: `public.py` gives byte-identical output with `PYTHONHASHSEED=0`, `PYTHONHASHSEED=123` and the variable unset. The commands below set it to 0, which is harmless.

## Reproducing the paper

| Command | Produces | Paper |
|---|---|---|
| `PYTHONHASHSEED=0 python public.py` | Writes `t_public.md` (grades of active firms) and `t_public_ext.md` (grade ranges, EB posterior intervals, data weight, prior-only grade); prints coverage, grade counts and Gold Standard firms | Table 4, Appendix C (Table C1), Sections 5.1 to 5.3 |
| `PYTHONHASHSEED=0 python paper_stats.py` | Dataset counts, equation (1) with race-clustered SEs, estimated prior and K, herding, 2024 and 2026 cycle error | Sections 3 to 5.4, Table 2, Appendix A (Table A1) |
| `PYTHONHASHSEED=0 python sens.py` | One-at-a-time sensitivity of grades to each hand-set constant and to the error unit | Table 5, Section 5.5 |
| `PYTHONHASHSEED=0 python sens_extra.py` | Further sensitivity rows (grade and band cut points, sample-size cap, herding cap and other constants), the herding-penalty firm list, and the checks on 2026 called results | Table 5 (added rows), Table C2, Section 3.1 |
| `PYTHONHASHSEED=0 python oos.py` | Rolling-origin out-of-sample backtest (targets 2018 to 2026), K sweep, persistence of firm accuracy and lean, calibration of the pooled predictions (slope 0.25, mean gap 0.31) | Table 6, Section 5.6 |
| `PYTHONHASHSEED=0 python compare538_pub.py` | Rank agreement with FiveThirtyEight's published 2023 and 2024 ratings; cross-tab, largest disagreements, 538 ratings as out-of-sample predictors | Table 7, Section 5.7 |
| `PYTHONHASHSEED=0 python compare538.py` | Supplementary comparison with the mean advanced plus-minus in 538's 2023 poll-level file | Section 5.7 (supplementary) |
| `PYTHONHASHSEED=0 python fsboot.py` | Global race bootstrap that reruns the whole pipeline (first-stage uncertainty check, 200 replicates; slow) | Section 5.3 |
| `PYTHONHASHSEED=0 python checks.py` | Reported numbers that no table script prints: the split of the 7,313 matched polls (6,790 / 422 / 101); the 22 qualifying 2024 tracking waves removed (rebuilds `s24/polls24.json` in memory and checks it against the committed file); the 3 qualifying NYT/VoteHub duplicates; the check that dropping the *new* term changes no band for the 8 firms first scored in 2024 or later; and the joint-poll check (scores 0.88, 0.93 and 0.73 for Global Strategy Group, National Research and GQR with the six joint polls unattributed; no grade or band changes). Writes no file | Section 3.2, Section 4.5, Appendix B (item 3) |

`pgs.py` (the method) and `match.py` (pollster-name matching, with the manual alias table) are modules used by all of the scripts above.

`public.py` prints pollster IDs in its log; the tables use display names, with a few long names shortened (see `SHORT` in `public.py`).

### Rebuilding the 2024 input

The 2024 polls are already processed in `s24/`. To rebuild them from the raw files in `d24/`:

```
PYTHONHASHSEED=0 python s24/polls24.py   # d24/*.csv -> s24/polls24.json (one row per poll and race)
PYTHONHASHSEED=0 python s24/build24.py   # joins certified results -> s24/raw_polls_2024.csv (same schema as dl538/raw_polls.csv)
PYTHONHASHSEED=0 python s24/ext24.py     # -> s24/ext24.json (candidate shares and per-question margins)
```

These reproduce the committed files byte for byte.

## Repository layout

| Path | Contents |
|---|---|
| `pgs.py`, `match.py` | The PGS method and the pollster-name matcher |
| `public.py`, `paper_stats.py`, `sens.py`, `oos.py`, `compare538_pub.py`, `compare538.py`, `fsboot.py`, `sens_extra.py`, `checks.py` | Scripts that produce the paper's tables and numbers (see above) |
| `t_public.md`, `t_public_ext.md` | Grade tables written by `public.py` |
| `dl538/raw_polls.csv` | FiveThirtyEight/ABC News pollster-ratings poll archive (1998 to 2022), with transparency scores and AAPOR/Roper flags |
| `dl538/r2023.csv` | FiveThirtyEight's 2023 poll-level ratings file (used by `oos.py` and `compare538.py`) |
| `dl538/pollster-ratings.csv`, `dl538/pollster-ratings-combined.csv`, `dl538/README_538.md` | FiveThirtyEight's published 2023 and 2024 pollster ratings and their codebook (used by `compare538_pub.py`) |
| `d24/pres24.csv`, `sen.csv`, `gov.csv`, `house.csv` | FiveThirtyEight 2024 general-election poll files, retrieved from the Internet Archive |
| `d24/pres_res.csv`, `sen_res.csv`, `house_res.tab` | MIT Election Data and Science Lab certified results (`house_res.tab` is comma-delimited despite its extension) |
| `d24/gov_res.json` | 2024 gubernatorial results parsed from Wikipedia |
| `s24/` | Scripts and processed 2024 files (see above) |
| `polls26.json` | 2025 to 2026 general-election matchup polls with 2026 results of called races (not certified) and the Polltracker running average at each poll's release (used for the herding penalty) |
| `data/pollsters.json` | Polltracker pollster register: ID, name, aliases and an exclusion flag |
| `data/polls.json` | Polltracker poll index (poll ID, pollster ID, race ID, field end date, source), used to count each firm's polls since June 1, 2025 and so define "active" firms |
| `ourids.json`, `same.json`, `n538.json` | Pollster ID maps: Polltracker IDs to names, duplicate IDs merged into one firm, 538 pollster names with poll counts |

See `DATA_SOURCES.md` for credits and licenses.

## How the 2026 inputs were produced

`polls26.json`, `data/pollsters.json` and `data/polls.json` come from a snapshot of the Polltracker backend database taken on December 7, 2026. The backend collects polls from The New York Times poll files and from VoteHub (plus a handful of polls from Wikipedia), records each poll's pollster against Polltracker's pollster register, and records 2026 results from civicAPI.

Two scripts, not included here because they need Polltracker's database credentials and its private backend code, built these files:

1. An export script read the database tables (pollsters, polls, races, race results) into JSON.
2. An extraction script loaded that export into the Polltracker backend's own catalog and averaging engine and, for every 2026 general-election matchup between two candidates, wrote one row per poll to `polls26.json`: the two candidates' shares, sample size, population, field dates, sponsor type and source, the called shares of the same two candidates when the race was called with at least 95% reporting (otherwise null), and the Polltracker running average of all *other* firms' polls of the race as of the poll's field end date (`avgM`, with `avgN` polls in it).

For this repository, `data/pollsters.json` and `data/polls.json` were reduced to the fields the scripts read. The exclusion flag in `data/pollsters.json` is a plain true/null value; the reasons are recorded in the paper's section on governance of integrity decisions, not in the data.

The 2026 results in `polls26.json` cannot be regenerated from this repository, but every script that uses them runs from the committed file.

## Notes

- No RealClearPolitics data are used.
- The scripts print pollster IDs, not display names, in their logs.
- License: the code is released under the MIT License (copyright 2026 Andre Plaut; see `LICENSE`). Data files keep the licenses of their sources (see `DATA_SOURCES.md`).
