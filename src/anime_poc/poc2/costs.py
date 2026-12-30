"""E8: weekly human hours and yearly cost. Measured volumes and assumptions are kept apart.

Nothing here is a quotation. The value of the model is showing which assumption moves the result.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

WEEKS = 52
ACCEPTABLE_HOURS, RETHINK_HOURS = 10, 40  # plan, decision table


@dataclass(frozen=True, slots=True)
class Volumes:
    """Counted or measured in this PoC."""

    tv_seasons_per_year: float
    other_works_per_year: float
    catalogue_records: int
    replaced_values_per_year: float  # share of the records where a stored value is replaced or lost
    ambiguous_structure: float  # share of the seasons without one clear place in their series
    backlog_links: int  # links waiting for review after the first PoC


@dataclass(frozen=True, slots=True)
class Assumptions:
    """Not measured. A specialist's timed review would replace the first three."""

    minutes_per_review: float
    minutes_per_new_season: float  # checking a new season even when nothing looks wrong
    other_works_covered: float  # share of films, OVA, ONA and specials that the product will hold
    changes_needing_review: float
    image_minutes_per_work: float  # asking for, recording and renewing the permission of one work
    works_with_image: float  # share of the new works that get a licensed image
    technical_hours_per_week: float
    euros_per_hour: float
    infrastructure_euros_per_month: float


SCENARIOS = {
    "favourable": Assumptions(2, 3, 0.4, 0.25, 5, 0.5, 1, 15, 15),
    "central": Assumptions(5, 6, 0.6, 0.5, 20, 0.6, 2, 25, 40),
    "adverse": Assumptions(10, 15, 1.0, 1.0, 60, 0.8, 5, 40, 150),
}


def weekly_hours(v: Volumes, a: Assumptions) -> dict[str, float]:
    works = v.tv_seasons_per_year + v.other_works_per_year * a.other_works_covered
    minutes = {
        "new_works": works * a.minutes_per_new_season,
        "ambiguous_structure": works * v.ambiguous_structure * a.minutes_per_review,
        "changed_values": v.catalogue_records * v.replaced_values_per_year * a.changes_needing_review
        * a.minutes_per_review,
        "image_permissions": works * a.works_with_image * a.image_minutes_per_work,
    }
    hours = {name: m / 60 / WEEKS for name, m in minutes.items()}
    hours["technical"] = a.technical_hours_per_week
    return hours


def estimate(v: Volumes, a: Assumptions) -> dict[str, float]:
    hours = weekly_hours(v, a)
    total = sum(hours.values())
    backlog = v.backlog_links * a.minutes_per_review / 60
    infrastructure = a.infrastructure_euros_per_month * 12
    return {**{f"hours_week_{k}": round(x, 2) for k, x in hours.items()}, "hours_week_total": round(total, 1),
            "hours_week_without_images": round(total - hours["image_permissions"], 1),
            "backlog_hours_once": round(backlog), "labour_euros_year": round(total * WEEKS * a.euros_per_hour),
            "infrastructure_euros_year": round(infrastructure),
            "total_euros_year": round(total * WEEKS * a.euros_per_hour + infrastructure)}


def verdict(hours: float) -> str:
    return "acceptable" if hours <= ACCEPTABLE_HOURS else "conditional" if hours <= RETHINK_HOURS else "rethink"


def sensitivity(v: Volumes) -> list[dict]:
    """Central scenario, moving one assumption at a time to its favourable and adverse value."""
    base, out = SCENARIOS["central"], []
    for name in Assumptions.__slots__:
        low, high = (estimate(v, replace(base, **{name: getattr(SCENARIOS[s], name)})) for s in ("favourable", "adverse"))
        out.append({"assumption": name, "hours_week_favourable": low["hours_week_total"],
                    "hours_week_adverse": high["hours_week_total"], "euros_year_favourable": low["total_euros_year"],
                    "euros_year_adverse": high["total_euros_year"]})
    return sorted(out, key=lambda r: r["hours_week_favourable"] - r["hours_week_adverse"])
