#!/usr/bin/env python3
"""Fetch latest articles from configured RSS sources and output as JSON."""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import feedparser
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.yaml"
DEDUP_PATH = PROJECT_ROOT / ".last_fetch.json"

USER_AGENT = (
    "ResearchRadar/1.0 "
    "(+https://github.com/research-radar; compatible)"
)


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_seen_urls():
    if not DEDUP_PATH.exists():
        return set()
    with open(DEDUP_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return set(data.get("urls", []))


def save_seen_urls(urls):
    with open(DEDUP_PATH, "w", encoding="utf-8") as f:
        json.dump({"urls": sorted(urls)}, f, indent=2)


def reset_dedup_cache():
    if DEDUP_PATH.exists():
        os.remove(DEDUP_PATH)
        print("Dedup cache cleared.", file=sys.stderr)
    else:
        print("No dedup cache to clear.", file=sys.stderr)


def parse_entry_date(entry):
    """Parse published date from an RSS entry, handling multiple formats."""
    for field in ("published", "updated", "created"):
        raw = entry.get(field)
        if not raw:
            continue
        try:
            return parsedate_to_datetime(raw)
        except (TypeError, ValueError, IndexError):
            pass

    for field in ("published_parsed", "updated_parsed", "created_parsed"):
        parsed = entry.get(field)
        if parsed:
            try:
                return datetime(*parsed[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                pass

    return None


def extract_content(entry):
    """Extract the best available text content from an RSS entry."""
    if entry.get("content"):
        return entry["content"][0].get("value", "")
    if entry.get("summary"):
        return entry["summary"]
    if entry.get("description"):
        return entry["description"]
    return ""


def matches_keywords(entry, keywords):
    """Check if entry matches any keyword. Empty keywords means match all."""
    if not keywords:
        return True
    title = (entry.get("title") or "").lower()
    description = extract_content(entry).lower()
    text = f"{title} {description}"
    return any(kw.lower() in text for kw in keywords)


def fetch_source(source, cutoff_date, seen_urls):
    """Fetch and filter articles from a single RSS source.

    Returns a tuple of (articles, new_urls, error_message).
    """
    name = source["name"]
    url = source["url"]
    keywords = source.get("keywords", [])

    try:
        feed = feedparser.parse(
            url,
            request_headers={"User-Agent": USER_AGENT},
        )

        if feed.bozo and not feed.entries:
            return [], set(), f"Failed to fetch {name}: {feed.bozo_exception}"

        articles = []
        new_urls = set()

        for entry in feed.entries:
            entry_url = entry.get("link", "")
            if not entry_url:
                continue

            if entry_url in seen_urls:
                continue

            pub_date = parse_entry_date(entry)
            if pub_date is not None:
                if pub_date.tzinfo is None:
                    pub_date = pub_date.replace(tzinfo=timezone.utc)
                if pub_date < cutoff_date:
                    continue

            if not matches_keywords(entry, keywords):
                continue

            published_str = ""
            if pub_date is not None:
                published_str = pub_date.strftime("%Y-%m-%d")

            articles.append({
                "source": name,
                "title": entry.get("title", "(no title)"),
                "url": entry_url,
                "published": published_str,
                "content": extract_content(entry),
            })
            new_urls.add(entry_url)

        return articles, new_urls, None

    except Exception as exc:
        return [], set(), f"Failed to fetch {name}: {exc}"


def main():
    parser = argparse.ArgumentParser(description="Fetch RSS articles")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear the dedup cache before fetching",
    )
    args = parser.parse_args()

    if args.reset:
        reset_dedup_cache()

    config = load_config()
    sources = config.get("sources", [])
    window_days = config.get("search_window_days", 7)

    cutoff_date = datetime.now(tz=timezone.utc) - timedelta(days=window_days)
    seen_urls = load_seen_urls()

    all_articles = []
    all_new_urls = set()
    errors = []

    for source in sources:
        print(f"Fetching: {source['name']}...", file=sys.stderr)
        articles, new_urls, error = fetch_source(source, cutoff_date, seen_urls)

        if error:
            print(f"  ERROR: {error}", file=sys.stderr)
            errors.append(error)
        else:
            print(f"  Found {len(articles)} new article(s).", file=sys.stderr)

        all_articles.extend(articles)
        all_new_urls.update(new_urls)

    seen_urls.update(all_new_urls)
    save_seen_urls(seen_urls)

    # Resolve output path from config
    output_config = config.get("output", {})
    output_dir = output_config.get("dir", "output")
    output_format = output_config.get("format", "ideas-{date}.md")

    # Resolve relative paths against project root
    output_dir_path = Path(output_dir)
    if not output_dir_path.is_absolute():
        output_dir_path = PROJECT_ROOT / output_dir_path

    today = datetime.now().strftime("%Y-%m-%d")
    output_file = str(output_dir_path / output_format.replace("{date}", today))

    result = {
        "fetched_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
        "output_path": output_file,
        "articles": all_articles,
        "errors": errors,
    }

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
