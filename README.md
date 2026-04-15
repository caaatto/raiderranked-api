# RaiderRanked Threshold Updater

Daily cron job that fetches the M+ score distribution from Raider.IO, computes percentile-based rank thresholds per region and per faction, and writes a JSON API file served at `catto.at/api/raiderranked/thresholds.json`.

Each run produces nine cutoff sets: `{us, eu, all} x {all, horde, alliance}`. The synthetic `all` region is a population-weighted merge of US and EU at every percentile.

The [RaiderRanked](https://github.com/caaatto/RaiderRanked) WoW addon reads these thresholds to keep its rank brackets and Top 100 aura in sync with the current season's score distribution. The addon repo runs the same script daily in CI, so this file is the source of truth for both deployments. The addon ships all nine cutoff sets and lets the player pick a region/faction combo at runtime via in-game settings.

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

## Data Sources

Two Raider.IO endpoints feed the run because the rankings endpoint silently ignores the `faction` query param:

- **`mythic-plus/rankings/characters`**: paginated, no faction filter. Used for the `all` faction slot of each region. Exact scores at every bracket boundary.
- **`v1/mythic-plus/season-cutoffs`**: pre-computed quantiles at `p999`, `p990`, `p900`, `p750`, `p600` per faction. Used for `horde` and `alliance` slots. Bracket boundaries with quantile in `[0.6, 0.999]` are linearly interpolated between anchors. `SILVER`, `BRONZE`, `IRON` (below `q=0.6`) have no anchor data and mirror the region's `all`-faction values. `top100Score` for faction views also mirrors the all-faction value.

The synthetic `all` region is computed in-process from the per-region results using a population-weighted average at each percentile.

## Auto-Detection

`update_thresholds.py` resolves both the active expansion and the active main season from Raider.IO's `mythic-plus/static-data` endpoint on every run.

- **Expansion**: probes IDs starting at `EXPANSION_BASELINE` (11 = Midnight) upward and picks the expansion whose latest started main season is most recent for the primary region. When the next expansion ships its first main season, that season's start timestamp will outrank anything in the previous expansion, so the script promotes itself without a code change. Until that first season actually starts, the previous expansion still wins.
- **Season**: among `is_main_season` slugs in the chosen expansion, picks the one whose `[starts, ends)` window contains "now". If multiple windows overlap (post-season vs. pre-patch), the one with the latest start wins.

If static-data is unreachable, the script falls back to the last known good values from `state.json`. `RR_SEASON` and `RR_EXPANSION_ID` are only used for emergency pins; the daily cron deployment leaves both unset.

This means both season rollovers (MN1 -> MN2) and expansion rollovers (Midnight -> next) happen with zero manual intervention: the next scheduled run picks up the new slug, the addon repo's CI patches the Lua constants from the new `seasonStart`, and a fresh build ships to CurseForge.

## Population Sanity Guard

To prevent half-empty Raider.IO snapshots from clobbering a healthy `thresholds.json` (API blip, end-of-season churn), the script refuses to overwrite if the same-slug run returns less than half the previous `totalPlayers` for the primary region's all-faction bucket. The previous total is read from `state.json` and the run exits with code 2 in that case. State is rewritten only on a successful run.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `RR_SEASON` | (auto) | Emergency override. When set, bypasses season auto-detection and pins to this Raider.IO season slug (e.g. `season-mn-2`). |
| `RR_PRIMARY_REGION` | `eu` | Region whose `seasonStart` and `season` slug get embedded in the top-level metadata. Both `us` and `eu` rankings are always fetched regardless. |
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
  "updated": "2026-04-15T20:24:00Z",

  "cutoffs": {
    "us":  { "all": { ... }, "horde": { ... }, "alliance": { ... } },
    "eu":  { "all": { ... }, "horde": { ... }, "alliance": { ... } },
    "all": { "all": { ... }, "horde": { ... }, "alliance": { ... } }
  },

  "region": "eu",
  "totalPlayers": 900400,
  "top100Score": 3774,
  "thresholds": {
    "CHALLENGER":  { "minScore": 3635, "wingScore": 3668 },
    "GRANDMASTER": { "minScore": 3541, "wingScore": 3567 },
    "MASTER":      { "minScore": 3421, "wingScore": 3462 },
    "DIAMOND":     { "minScore": 3218, "wingScore": 3302 },
    "EMERALD":     { "minScore": 3074, "wingScore": 3136 },
    "PLATINUM":    { "minScore": 2809, "wingScore": 2969 },
    "GOLD":        { "minScore": 2562, "wingScore": 2673 },
    "SILVER":      { "minScore": 1325, "wingScore": 2107 },
    "BRONZE":      { "minScore": 363,  "wingScore": 821 },
    "IRON":        { "minScore": 1,    "wingScore": 195 }
  }
}
```

Each `cutoffs.<region>.<faction>` entry has the same shape as the legacy top-level fields:

```json
{
  "totalPlayers": 472835,
  "top100Score": 3774,
  "thresholds": {
    "CHALLENGER":  { "minScore": 3566, "wingScore": 3668 },
    ...
  }
}
```

The legacy flat fields (`region`, `totalPlayers`, `top100Score`, `thresholds`) are an exact mirror of `cutoffs.<RR_PRIMARY_REGION>.all` and stay populated for backwards compatibility with pre-migration consumers.

`seasonStart` is the primary region's start timestamp pulled from static-data, and is what the addon uses to anchor its in-game `SEASON_START` constant.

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
