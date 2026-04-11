# RaiderRanked Threshold Updater

Daily cron job that fetches the M+ score distribution from Raider.IO, computes percentile-based rank thresholds and the Top 100 cutoff score, and writes a JSON API file served at `catto.at/api/raiderranked/thresholds.json`.

The [RaiderRanked](https://github.com/caaatto/RaiderRanked) WoW addon reads these thresholds to keep its rank brackets and Top 100 aura in sync with the current season's score distribution. The addon repo runs the same script daily in CI, so this file is the source of truth for both deployments.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# default: auto-detects the active main season and writes to /var/www/catto.at/api/raiderranked/
python3 update_thresholds.py

# override output dir for local testing
RR_OUTPUT_DIR=./output python3 update_thresholds.py

# emergency override: pin to a specific season slug
RR_SEASON=season-mn-2 python3 update_thresholds.py
```

## Auto-Detection

`update_thresholds.py` resolves both the active expansion and the active main season from Raider.IO's `mythic-plus/static-data` endpoint on every run.

- **Expansion**: probes IDs starting at `EXPANSION_BASELINE` (11 = Midnight) upward and picks the expansion whose latest started main season is most recent for the configured region. When the next expansion ships its first main season, that season's start timestamp will outrank anything in the previous expansion, so the script promotes itself without a code change. Until that first season actually starts, the previous expansion still wins.
- **Season**: among `is_main_season` slugs in the chosen expansion, picks the one whose `[starts, ends)` window contains "now". If multiple windows overlap (post-season vs. pre-patch), the one with the latest start wins.

If static-data is unreachable, the script falls back to the last known good values from `state.json`. `RR_SEASON` and `RR_EXPANSION_ID` are only used for emergency pins; the daily cron deployment leaves both unset.

This means both season rollovers (MN1 -> MN2) and expansion rollovers (Midnight -> next) happen with zero manual intervention: the next scheduled run picks up the new slug, the addon repo's CI patches the Lua constants from the new `seasonStart`, and a fresh build ships to CurseForge.

## Population Sanity Guard

To prevent half-empty Raider.IO snapshots from clobbering a healthy `thresholds.json` (API blip, end-of-season churn), the script refuses to overwrite if the same-slug run returns less than half the previous `totalPlayers`. The previous total is read from `state.json` and the run exits with code 2 in that case. State is rewritten only on a successful run.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `RR_SEASON` | (auto) | Emergency override. When set, bypasses season auto-detection and pins to this Raider.IO season slug (e.g. `season-mn-2`). |
| `RR_REGION` | `eu` | Region (`us`, `eu`, `world`). Drives both the `starts/ends` window used for auto-detect and the rankings query. |
| `RR_EXPANSION_ID` | (auto) | Emergency override. When set, bypasses expansion auto-detection and pins to a specific Raider.IO expansion ID. `10` = TWW, `11` = Midnight. |
| `RR_OUTPUT_DIR` | `/var/www/catto.at/api/raiderranked` | Where to write `thresholds.json`. |
| `RR_STATE_PATH` | (next to `thresholds.json`) | Override path for `state.json`. Useful in CI where `RR_OUTPUT_DIR` is ephemeral but state needs a stable, committed path. |

## Deployment

```bash
sudo cp deploy/raiderranked-update.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now raiderranked-update.timer
```

See `deploy/nginx.conf` for the nginx snippet to serve the JSON.

## API Response

```
GET https://catto.at/api/raiderranked/thresholds.json
```

```json
{
  "season": "season-mn-1",
  "seasonName": "MN Season 1",
  "seasonStart": "2026-03-25T04:00:00Z",
  "expansionId": 11,
  "region": "eu",
  "updated": "2026-04-11T01:34:45Z",
  "totalPlayers": 626600,
  "top100Score": 3472,
  "thresholds": {
    "CHALLENGER":  { "minScore": 3349, "wingScore": 3401 },
    "GRANDMASTER": { "minScore": 3260, "wingScore": 3298 },
    "MASTER":      { "minScore": 3138, "wingScore": 3189 },
    "DIAMOND":     { "minScore": 2973, "wingScore": 3028 },
    "EMERALD":     { "minScore": 2790, "wingScore": 2863 },
    "PLATINUM":    { "minScore": 2626, "wingScore": 2683 },
    "GOLD":        { "minScore": 2219, "wingScore": 2463 },
    "SILVER":      { "minScore": 988,  "wingScore": 1683 },
    "BRONZE":      { "minScore": 322,  "wingScore": 589 },
    "IRON":        { "minScore": 1,    "wingScore": 170 }
  }
}
```

`seasonStart` is the region-specific start timestamp pulled from static-data, and is what the addon uses to anchor its in-game `SEASON_START` constant.

## Rank Brackets

| Rank | Percentile |
|---|---|
| Challenger | Top 0.1% |
| Grandmaster | 99.7 - 99.9% |
| Master | 99 - 99.7% |
| Diamond | 96 - 99% |
| Emerald | 92 - 96% |
| Platinum | 80 - 92% |
| Gold | 60 - 80% |
| Silver | 30 - 60% |
| Bronze | 10 - 30% |
| Iron | 0 - 10% |
