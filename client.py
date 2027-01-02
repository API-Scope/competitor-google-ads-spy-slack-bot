#!/usr/bin/env python3
"""Zero-Maintenance Competitor Google Ads Spy & Evergreen Slack Alert Bot.

Usage:
    export APIFY_TOKEN="apify_api_..."
    export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."  # optional
    python client.py --domains hubspot.com,notion.so --country US --only-new --min-days 0
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from typing import Any

STANDBY_URL = "https://api.apify.com/v2/acts/api_scope~google-ads-transparency-scraper-api/run-sync-get-dataset-items"


def fetch_competitor_ads(token: str, domains: list[str], country: str, ad_format: str, max_results: int, only_new: bool, state_key: str) -> list[dict[str, Any]]:
    payload = {
        "domains": domains,
        "country": country.upper(),
        "ad_format": ad_format.upper(),
        "max_results": max_results,
        "mode": "live_search",
        "only_new": only_new,
        "state_key": state_key,
    }
    req = urllib.request.Request(
        STANDBY_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data if isinstance(data, list) else (data.get("items") or [])


def post_slack(webhook_url: str, ads: list[dict[str, Any]]) -> None:
    blocks: list[dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": f"New Google Ads Detected ({len(ads)})"}}
    ]
    for ad in ads[:12]:
        days = ad.get("daysActive") or 0
        badge = "EVERGREEN 365d+" if days >= 365 else f"{days}d active"
        line = f"*{ad.get('domain', '?')}* · `{ad.get('format', '?')}` · *{badge}*"
        snippet = (ad.get("snippet") or "").strip()[:180]
        if snippet:
            line += f"\n>{snippet}"
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": line}})
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps({"blocks": blocks}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def main() -> None:
    ap = argparse.ArgumentParser(description="Monitor competitor Google Ads creatives & alert Slack.")
    ap.add_argument("--domains", required=True, help="Comma-separated competitor domains (up to 15)")
    ap.add_argument("--country", default="US")
    ap.add_argument("--format", default="ALL", choices=["ALL", "TEXT", "IMAGE", "VIDEO"])
    ap.add_argument("--max", type=int, default=20)
    ap.add_argument("--min-days", type=int, default=0, help="Filter evergreen winners (e.g. 90 or 365)")
    ap.add_argument("--only-new", action="store_true")
    ap.add_argument("--state-key", default="competitor_ads_slack")
    args = ap.parse_args()

    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set APIFY_TOKEN first (free trial: https://apify.com/api_scope/google-ads-transparency-scraper-api)")

    ads = fetch_competitor_ads(
        token=token,
        domains=[d.strip() for d in args.domains.split(",") if d.strip()],
        country=args.country,
        ad_format=args.format,
        max_results=args.max,
        only_new=args.only_new,
        state_key=args.state_key,
    )
    ads = [a for a in ads if int(a.get("daysActive") or 0) >= args.min_days]
    print(json.dumps(ads, indent=2, ensure_ascii=False))

    webhook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    if webhook and ads:
        post_slack(webhook, ads)
        print(f"Sent {min(12, len(ads))} creatives to Slack webhook.")


if __name__ == "__main__":
    main()
