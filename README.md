# RaiderRanked Threshold Updater

Daily cron job that fetches M+ score distribution from Raider.IO, computes percentile-based rank thresholds, and writes a JSON API file served at `catto.at/api/raiderranked/thresholds.json`.

The [RaiderRanked](https://github.com/caaatto/RaiderRanked) WoW addon reads these thresholds to keep its rank brackets up to date with the current season's score distribution.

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
RR_SEASON=season-tww-2 RR_REGION=eu python3 update_thresholds.py
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `RR_SEASON` | `season-tww-2` | Raider.IO season slug |
| `RR_REGION` | `world` | Region (`us`, `eu`, `world`) |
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
  "season": "season-tww-2",
  "updated": "2026-03-30T00:00:00Z",
  "totalPlayers": 1445700,
  "thresholds": {
    "CHALLENGER":  { "minScore": 3252, "wingScore": 3252 },
    "GRANDMASTER": { "minScore": 3152, "wingScore": 3202 },
    "MASTER":      { "minScore": 3032, "wingScore": 3092 },
    "DIAMOND":     { "minScore": 2810, "wingScore": 2921 },
    "EMERALD":     { "minScore": 2701, "wingScore": 2755 },
    "PLATINUM":    { "minScore": 2548, "wingScore": 2624 },
    "GOLD":        { "minScore": 2071, "wingScore": 2309 },
    "SILVER":      { "minScore": 890,  "wingScore": 1480 },
    "BRONZE":      { "minScore": 303,  "wingScore": 596 },
    "IRON":        { "minScore": 1,    "wingScore": 152 }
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
