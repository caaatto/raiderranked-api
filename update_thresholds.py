#!/usr/bin/env python3
"""
Fetch M+ score distribution from Raider.IO and compute
percentile-based rank thresholds for RaiderRanked.

Runs daily via systemd timer. Writes thresholds.json to the
configured output directory, served at catto.at.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

SEASON = os.getenv("RR_SEASON", "season-mn-1")
REGION = os.getenv("RR_REGION", "eu")
OUTPUT_DIR = Path(os.getenv("RR_OUTPUT_DIR", "/var/www/catto.at/api/raiderranked"))

RIO_BASE = "https://raider.io/api"
REQUEST_DELAY = 0.4  # be nice to rio

# (rank_id, top_percentile, bottom_percentile)
# top is exclusive, bottom inclusive. sorted top to bottom.
BRACKETS = [
    ("CHALLENGER",  0.000, 0.001),
    ("GRANDMASTER", 0.001, 0.003),
    ("MASTER",      0.003, 0.010),
    ("DIAMOND",     0.010, 0.040),
    ("EMERALD",     0.040, 0.080),
    ("PLATINUM",    0.080, 0.200),
    ("GOLD",        0.200, 0.400),
    ("SILVER",      0.400, 0.700),
    ("BRONZE",      0.700, 0.900),
    ("IRON",        0.900, 1.000),
]

TOP_100_POSITION = 99  # 0-indexed: position 99 = 100th player


class RioClient:
    """Thin wrapper around the Raider.IO rankings API with page caching."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "RaiderRanked-Updater/1.0"
        self._cache = {}
        self._page_size = None

    def _get_page(self, page):
        if page in self._cache:
            return self._cache[page]

        time.sleep(REQUEST_DELAY)
        resp = self.session.get(
            f"{RIO_BASE}/mythic-plus/rankings/characters",
            params={
                "season": SEASON,
                "region": REGION,
                "class": "all",
                "role": "all",
                "page": page,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        self._cache[page] = data
        return data

    @staticmethod
    def _unpack(data):
        """Handle the Raider.IO rankings response format."""
        inner = data.get("rankings", data)
        ui = inner.get("ui", {})
        page_size = ui.get("pageSize", 100)
        last_page = ui.get("lastPage", 0)
        total = (last_page + 1) * page_size
        entries = inner.get("rankedCharacters", inner.get("rankings", []))
        return total, entries

    @staticmethod
    def _extract_score(entry):
        """Pull the M+ score out of a ranking entry."""
        for key in ("score", "mythicPlusScore", "mythic_plus_score"):
            val = entry.get(key)
            if isinstance(val, (int, float)):
                return int(val)
        # try nested under character
        char = entry.get("character", {})
        for key in ("score", "mythicPlusScore"):
            val = char.get(key)
            if isinstance(val, (int, float)):
                return int(val)
        return 0

    def get_total(self):
        data = self._get_page(0)
        total, entries = self._unpack(data)
        self._page_size = len(entries) if entries else 20
        return total

    def score_at(self, position):
        """Return the M+ score at the given 0-indexed ranking position."""
        ps = self._page_size or 20
        page = position // ps
        offset = position % ps

        data = self._get_page(page)
        _, entries = self._unpack(data)

        if offset >= len(entries):
            return 0
        return self._extract_score(entries[offset])


def compute(client):
    total = client.get_total()
    if total == 0:
        print("ERROR: 0 players returned, aborting", file=sys.stderr)
        sys.exit(1)

    print(f"Total ranked players: {total:,}")

    # Top 100 threshold: score of the 100th ranked player
    top100_score = max(1, client.score_at(TOP_100_POSITION))
    print(f"  Top 100 score (pos {TOP_100_POSITION + 1}): {top100_score}")

    thresholds = {}
    for rank_id, top_pct, bot_pct in BRACKETS:
        # position of the lowest-scoring player in this bracket
        min_pos = max(0, min(total - 1, int(total * bot_pct) - 1))
        # midpoint position for wingScore
        mid_pos = max(0, min(total - 1, int(total * (top_pct + bot_pct) / 2)))

        min_score = max(1, client.score_at(min_pos))
        wing_score = max(min_score, client.score_at(mid_pos))

        thresholds[rank_id] = {"minScore": min_score, "wingScore": wing_score}
        print(f"  {rank_id:15s}  min={min_score:5d}  wing={wing_score:5d}")

    return total, top100_score, thresholds


def write_json(total, top100_score, thresholds):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_DIR / "thresholds.json"

    payload = {
        "season": SEASON,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "totalPlayers": total,
        "top100Score": top100_score,
        "thresholds": thresholds,
    }

    tmp = out.with_suffix(".tmp")
    with open(tmp, "w") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")
    tmp.rename(out)  # atomic on same fs

    print(f"Written to {out}")


def main():
    print(f"--- RaiderRanked threshold update ---")
    print(f"{datetime.now(timezone.utc).isoformat()}")
    print(f"Season: {SEASON} | Region: {REGION}\n")

    client = RioClient()
    total, top100_score, thresholds = compute(client)
    write_json(total, top100_score, thresholds)
    print("Done.")


if __name__ == "__main__":
    main()
