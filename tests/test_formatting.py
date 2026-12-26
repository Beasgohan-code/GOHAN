import config
from autoanime.utils.formatting import (
    parse_episode_title, progress_bar, sanitize_filename, truncate,
)


def test_progress_bar_default():
    assert progress_bar(0) == "▱" * 14
    assert progress_bar(100) == "▰" * 14
    bar = progress_bar(50)
    assert bar.count("▰") == 7 and bar.count("▱") == 7


def test_progress_bar_env_template(monkeypatch):
    monkeypatch.setattr(config, "PROGRESS_BAR", "█,░")
    assert progress_bar(50, width=10) == "█████░░░░░"
    monkeypatch.setattr(config, "PROGRESS_BAR", "{bar} ●○")
    bar = progress_bar(25, width=8)
    assert bar == "●●○○○○○○"


def test_parse_episode_title():
    p = parse_episode_title("[SubsPlease] Solo Leveling - 05 (1080p) [ABC].mkv")
    assert p["show"] == "Solo Leveling"
    assert p["episode"] == "5"


def test_sanitize_and_truncate():
    assert "/" not in sanitize_filename("a/b:c*d")
    assert truncate("one two three four", 10).endswith("…") or len(truncate("one two three four", 10)) <= 10
