"""Tests for fetch_articles module."""

import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import fetch_articles


class TestMatchesKeywords:
    def test_empty_keywords_matches_everything(self):
        entry = {"title": "Anything", "summary": "whatever"}
        assert fetch_articles.matches_keywords(entry, []) is True

    def test_keyword_in_title_matches(self):
        entry = {"title": "Software Architecture patterns", "summary": ""}
        assert fetch_articles.matches_keywords(entry, ["software architecture"]) is True

    def test_keyword_in_description_matches(self):
        entry = {"title": "Some title", "summary": "About distributed systems"}
        assert fetch_articles.matches_keywords(entry, ["distributed systems"]) is True

    def test_keyword_case_insensitive(self):
        entry = {"title": "TESTING Best Practices", "summary": ""}
        assert fetch_articles.matches_keywords(entry, ["testing"]) is True

    def test_no_match_returns_false(self):
        entry = {"title": "Cooking recipes", "summary": "How to make pasta"}
        assert fetch_articles.matches_keywords(entry, ["software architecture"]) is False

    def test_any_keyword_matches(self):
        entry = {"title": "Testing in Go", "summary": ""}
        keywords = ["software architecture", "testing"]
        assert fetch_articles.matches_keywords(entry, keywords) is True


class TestExtractContent:
    def test_content_field_preferred(self):
        entry = {
            "content": [{"value": "Full content here"}],
            "summary": "Short summary",
        }
        assert fetch_articles.extract_content(entry) == "Full content here"

    def test_summary_fallback(self):
        entry = {"summary": "Summary text"}
        assert fetch_articles.extract_content(entry) == "Summary text"

    def test_description_fallback(self):
        entry = {"description": "Description text"}
        assert fetch_articles.extract_content(entry) == "Description text"

    def test_empty_entry_returns_empty_string(self):
        assert fetch_articles.extract_content({}) == ""


class TestParseEntryDate:
    def test_rfc2822_published_date(self):
        entry = {"published": "Mon, 01 Jan 2026 12:00:00 GMT"}
        result = fetch_articles.parse_entry_date(entry)
        assert result is not None
        assert result.year == 2026
        assert result.month == 1
        assert result.day == 1

    def test_parsed_struct_fallback(self):
        import time
        entry = {
            "published_parsed": time.strptime("2026-03-01", "%Y-%m-%d"),
        }
        result = fetch_articles.parse_entry_date(entry)
        assert result is not None
        assert result.year == 2026
        assert result.month == 3

    def test_no_date_returns_none(self):
        entry = {"title": "No date here"}
        assert fetch_articles.parse_entry_date(entry) is None


class TestDedup:
    def test_load_empty_when_no_file(self, tmp_path):
        with patch.object(fetch_articles, "DEDUP_PATH", tmp_path / "nonexistent.json"):
            result = fetch_articles.load_seen_urls()
            assert result == set()

    def test_save_and_load_round_trip(self, tmp_path):
        dedup_file = tmp_path / ".last_fetch.json"
        with patch.object(fetch_articles, "DEDUP_PATH", dedup_file):
            urls = {"https://example.com/1", "https://example.com/2"}
            fetch_articles.save_seen_urls(urls)
            loaded = fetch_articles.load_seen_urls()
            assert loaded == urls

    def test_reset_removes_file(self, tmp_path):
        dedup_file = tmp_path / ".last_fetch.json"
        dedup_file.write_text("{}")
        with patch.object(fetch_articles, "DEDUP_PATH", dedup_file):
            fetch_articles.reset_dedup_cache()
            assert not dedup_file.exists()


class TestFetchSource:
    def test_filters_old_articles(self):
        cutoff = datetime(2026, 3, 1, tzinfo=timezone.utc)
        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = [
            {
                "title": "Old article",
                "link": "https://example.com/old",
                "published": "Mon, 01 Feb 2026 12:00:00 GMT",
            },
            {
                "title": "New article",
                "link": "https://example.com/new",
                "published": "Mon, 02 Mar 2026 12:00:00 GMT",
            },
        ]

        with patch("feedparser.parse", return_value=mock_feed):
            source = {"name": "Test", "url": "http://example.com/rss", "keywords": []}
            articles, new_urls, error = fetch_articles.fetch_source(source, cutoff, set())

        assert error is None
        assert len(articles) == 1
        assert articles[0]["title"] == "New article"

    def test_deduplicates_seen_urls(self):
        cutoff = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = [
            {
                "title": "Seen article",
                "link": "https://example.com/seen",
                "published": "Mon, 02 Mar 2026 12:00:00 GMT",
            },
        ]

        with patch("feedparser.parse", return_value=mock_feed):
            source = {"name": "Test", "url": "http://example.com/rss", "keywords": []}
            seen = {"https://example.com/seen"}
            articles, new_urls, error = fetch_articles.fetch_source(source, cutoff, seen)

        assert len(articles) == 0

    def test_handles_network_error_gracefully(self):
        cutoff = datetime(2026, 1, 1, tzinfo=timezone.utc)

        with patch("feedparser.parse", side_effect=Exception("Connection timeout")):
            source = {"name": "Broken", "url": "http://bad.example.com/rss", "keywords": []}
            articles, new_urls, error = fetch_articles.fetch_source(source, cutoff, set())

        assert len(articles) == 0
        assert "Failed to fetch Broken" in error

    def test_keyword_filtering_applied(self):
        cutoff = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = [
            {
                "title": "Software Architecture guide",
                "link": "https://example.com/arch",
                "published": "Mon, 02 Mar 2026 12:00:00 GMT",
                "summary": "",
            },
            {
                "title": "Cooking recipes",
                "link": "https://example.com/cooking",
                "published": "Mon, 02 Mar 2026 12:00:00 GMT",
                "summary": "How to bake bread",
            },
        ]

        with patch("feedparser.parse", return_value=mock_feed):
            source = {
                "name": "Test",
                "url": "http://example.com/rss",
                "keywords": ["software architecture"],
            }
            articles, new_urls, error = fetch_articles.fetch_source(source, cutoff, set())

        assert len(articles) == 1
        assert articles[0]["title"] == "Software Architecture guide"
