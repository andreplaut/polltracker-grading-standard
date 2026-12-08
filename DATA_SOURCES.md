# Data sources, credits and licenses

Each data file keeps the license of its source. If you reuse a file, credit its source as below.

| Source | Files | License | Credit |
|---|---|---|---|
| FiveThirtyEight / ABC News pollster ratings | `dl538/raw_polls.csv`, `dl538/r2023.csv`, `dl538/pollster-ratings.csv`, `dl538/pollster-ratings-combined.csv`, `dl538/README_538.md` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | FiveThirtyEight and ABC News, pollster-ratings data, <https://github.com/fivethirtyeight/data/tree/master/pollster-ratings> |
| FiveThirtyEight / ABC News 2024 poll files (retrieved from the Internet Archive) | `d24/pres24.csv`, `d24/sen.csv`, `d24/gov.csv`, `d24/house.csv`; derived: `s24/polls24.json`, `s24/raw_polls_2024.csv`, `s24/ext24.json` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | FiveThirtyEight and ABC News, <https://projects.fivethirtyeight.com/polls/> |
| The New York Times poll data | 2026 polls in `polls26.json` and `data/polls.json` (`src`/`source` = `nyt`) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | The New York Times, <https://www.nytimes.com/interactive/polls/> |
| VoteHub poll data | 2026 polls in `polls26.json` and `data/polls.json` (`src`/`source` = `votehub`) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | VoteHub, <https://votehub.com> |
| Wikipedia | `d24/gov_res.json` (2024 gubernatorial results, from the article "2024 United States gubernatorial elections"); a few 2026 polls in `data/polls.json` (`source` = `wikipedia`) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Wikipedia contributors, <https://en.wikipedia.org/wiki/2024_United_States_gubernatorial_elections> |
| MIT Election Data and Science Lab | `d24/pres_res.csv` (U.S. President 1976–2024, doi:10.7910/DVN/42MVDX), `d24/sen_res.csv` (U.S. Senate 1976–2024, doi:10.7910/DVN/PEJ5QU), `d24/house_res.tab` (U.S. House 1976–2024, doi:10.7910/DVN/IG0UN2) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | MIT Election Data and Science Lab, Harvard Dataverse |
| civicAPI | 2026 called results (`aL`, `aR`) in `polls26.json`, and the full race results in `data/race_results.json` | Use with attribution required | civicAPI, <https://civicapi.org> |
| Polltracker | `data/pollsters.json`, `ourids.json`, `same.json`, `n538.json`, the pollster alias table in `match.py`, the running averages (`avgM`, `avgN`) in `polls26.json` | MIT License, the same as the code (see `LICENSE`) | Polltracker |

## Method credit

PGS draws directly on the pollster-ratings method developed at FiveThirtyEight and 538 (Silver, 2014; Rakich, 2023; Morris, 2024), including the adjustment for race difficulty, the prior for short records, the provisional bands, the transparency index, the herding penalty and the tracking-poll rule.

## What is not used

- **No RealClearPolitics data are used.** Some FiveThirtyEight poll rows list a RealClear outlet as a sponsor or link to a pollster's release hosted on realclearpolitics.com; these are FiveThirtyEight records of other firms' polls.
- No grades or ratings from other raters are included, apart from FiveThirtyEight's published ratings above.

## Redactions

A few source URLs in the data carried access tokens. They were removed; nothing used by the scripts changed:

- `polls26.json`: a `pwapi_token` query parameter removed from one news-article URL (two rows).
- `d24/sen.csv`, `d24/gov.csv`, `d24/house.csv`: Scribd `secret_password` values replaced with `REDACTED`.
