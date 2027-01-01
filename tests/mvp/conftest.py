"""Synthetic fixtures. Never read a real library or a validation sample."""

import shutil

import pytest

from anime_poc.models import SEASON, WORK, Attribute, SourceRecord
from anime_poc.store import SourceStore
from anime_project import audit, projection, source

AT = "2026-12-30T12:00:00+00:00"


def fact(name, value, field, qualifier=None, lang=None):
    return Attribute(name, value, lang, qualifier, field, False, "cc0-1.0")


def work(sid, title, *, date="2022-10-05", total=None, fmt="tv", parent=None, ordinal=None, extra=()):
    attrs = [fact("format", fmt, "P31")]
    if title:
        attrs.append(fact("title_intl", title, "label@en", lang="en"))
    if date:
        precision = {4: "year", 7: "month", 10: "day"}[len(date)]
        attrs.append(fact("start_date", date, "P580", precision))
    if total:
        attrs.append(fact("episode_count", str(total), "P1113"))
    if parent:
        attrs.append(fact("relation", parent, "P179", "part_of_series"))
    if ordinal is not None:
        attrs.append(fact("season_number", str(ordinal), "P179/P1545", parent))
    return SourceRecord(
        "wikidata",
        sid,
        SEASON if parent else WORK,
        fmt,
        f"https://www.wikidata.org/wiki/{sid}",
        "synthetic",
        AT,
        [*attrs, *extra],
    )


def sample_records():
    rows = [
        work(
            "Q1",
            "Orbits",
            total=21,
            extra=[
                fact("title_ja", "架空の軌道", "label@ja", lang="ja"),
                fact("title_alt", "Órbitas", "label@es", lang="es"),
                fact("title_alt", "Blue Orbit", "alias@en", lang="en"),
                fact("season_count", "2", "P2437"),
                fact("genre", "Aventura", "P136", "Q50", "es"),
                fact("studio", "Estudio ficticio", "P272", "Q60", "es"),
                fact("relation", "Q4", "P156", "followed_by"),
                fact("relation", "Q100", "P8345", "franchise"),
                fact("franchise_title", "Las órbitas", "P8345/label@es", "Q100", "es"),
            ],
        ),
        work("Q2", "Orbits I", total=12, parent="Q1", ordinal=1),
        work("Q3", "Orbits II", total=9, date="2024-01", parent="Q1", ordinal=2),
        work(
            "Q4",
            "New Light",
            date="2025",
            extra=[
                fact("relation", "Q1", "P155", "follows"),
                fact("relation", "Q100", "P8345", "franchise"),
                fact("franchise_title", "Las órbitas", "P8345/label@es", "Q100", "es"),
            ],
        ),
        work("Q5", "Orbits", fmt="movie", date="2001-01-01"),
        work("Q6", "Undated", date=None),
        work("Q7", "A <script>alert(1)</script>", fmt="ova", total=3),
    ]
    return {r.source_id: r for r in rows}


@pytest.fixture
def records():
    return sample_records()


@pytest.fixture(scope="session")
def template_release(tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic")
    data = source.product_records(sample_records())
    SourceStore(root / "a" / "sources", "wikidata").replace_all(data.values())
    projection.build_index(data, root / "a" / "catalog.sqlite", AT)
    (root / "current").write_text("a", encoding="ascii")
    return root


@pytest.fixture
def small_release(records, tmp_path, monkeypatch, template_release):
    # Tiny isolated releases exercise the same publication path. Test the real minima separately.
    monkeypatch.setattr(audit, "MINIMUMS", {})
    monkeypatch.setattr(source, "collect", lambda root, log: records)
    shutil.copytree(template_release, tmp_path, dirs_exist_ok=True)
    return tmp_path
