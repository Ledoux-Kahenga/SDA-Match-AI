"""
Tests pour le module utilitaire (utils.py).
"""

import pytest
from pathlib import Path

from sda_match.utils import (
    extract_hymn_number,
    extract_hymn_title,
    progress_bar,
)


class TestExtractHymnNumber:
    def test_standard(self):
        assert extract_hymn_number(Path("045 - Amazing Grace.mp3")) == "045"

    def test_no_separator(self):
        assert extract_hymn_number(Path("123AmazingGrace.mp3")) == "123"

    def test_no_number(self):
        assert extract_hymn_number(Path("Amazing Grace.mp3")) is None

    def test_underscore_separator(self):
        assert extract_hymn_number(Path("007_Song.wav")) == "007"


class TestExtractHymnTitle:
    def test_standard(self):
        assert extract_hymn_title(Path("045 - Amazing Grace.mp3")) == "Amazing Grace"

    def test_no_number(self):
        assert extract_hymn_title(Path("Amazing Grace.mp3")) == "Amazing Grace"

    def test_only_number(self):
        result = extract_hymn_title(Path("045.mp3"))
        assert result  # non vide


class TestProgressBar:
    def test_zero(self):
        bar = progress_bar(0, 100)
        assert "0/100" in bar

    def test_half(self):
        bar = progress_bar(50, 100)
        assert "50%" in bar

    def test_full(self):
        bar = progress_bar(100, 100)
        assert "100%" in bar
