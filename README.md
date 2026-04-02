# RaiderRanked Threshold Updater

Daily cron job that fetches M+ score distribution from Raider.IO, computes percentile-based rank thresholds and the Top 100 cutoff score, and writes a JSON API file served at `catto.at/api/raiderranked/thresholds.json`.

The [RaiderRanked](https://github.com/caaatto/RaiderRanked) WoW addon reads these thresholds to keep its rank brackets and Top 100 aura up to date with the current season's score distribution.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# default: writes to /var/www/catto.at/api/raiderranked/
python3 update_thresholds.py

# override output dir for local testing
RR_OUTPUT_DIR=./output python3 update_thresholds.py

# override season/region
RR_SEASON=season-mn-1 RR_REGION=eu python3 update_thresholds.py
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `RR_SEASON` | `season-mn-1` | Raider.IO season slug |
| `RR_REGION` | `eu` | Region (`us`, `eu`, `world`) |
| `RR_OUTPUT_DIR` | `/var/www/catto.at/api/raiderranked` | Where to write `thresholds.json` |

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
  "updated": "2026-04-02T01:34:45Z",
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
