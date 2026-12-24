"""The Streamlit theme: its fonts exist and ship with the package."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")


def test_font_urls_point_at_files_in_the_package():
    urls = re.findall(r'^url = "app/static/([^"]+)"', CONFIG, re.MULTILINE)
    assert urls
    for url in urls:
        assert (ROOT / "expense_tracker" / "static" / url).is_file(), url


def test_static_serving_is_on():
    assert re.search(r"^enableStaticServing = true", CONFIG, re.MULTILINE)


def test_light_and_dark_themes_are_both_defined():
    assert "[theme.light]" in CONFIG
    assert "[theme.dark]" in CONFIG


def test_font_licenses_ship_with_the_fonts():
    fonts = ROOT / "expense_tracker" / "static" / "fonts"
    assert list(fonts.glob("OFL-*.txt"))


def test_dockerfile_copies_the_config():
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY .streamlit/config.toml" in docker
    assert "COPY .streamlit/ " not in docker


def test_secrets_stay_out_of_git_and_the_image():
    root = (ROOT / ".gitignore").read_text(encoding="utf-8")
    docker = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    assert ".streamlit/secrets.toml" in root
    for name in (".git", ".venv", "data/", "raw/", "reports/"):
        assert name in docker.splitlines(), name
