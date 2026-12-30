"""Licence registry. Facts verified on 2026-12-30; see docs/LICENSING.md."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class License:
    license_id: str
    name: str
    url: str
    attribution_required: bool
    share_alike: bool
    attribution_text: str = ""


LICENSES = {
    lic.license_id: lic
    for lic in (
        License(
            "madb-terms-2024",
            "MADB terms of use (compatible with CC BY 4.0)",
            "https://mediaarts-db.artmuseums.go.jp/terms",
            True,
            False,
            "独立行政法人国立美術館国立アートリサーチセンター「メディア芸術データベース」"
            "（https://mediaarts-db.artmuseums.go.jp/）を加工して作成",
        ),
        License(
            "cc-by-sa-4.0-tvmaze",
            "CC BY-SA 4.0 (TVmaze public API)",
            "https://creativecommons.org/licenses/by-sa/4.0/",
            True,
            True,
            "Data from TVmaze (https://www.tvmaze.com), CC BY-SA 4.0, modified",
        ),
        License(
            "cc0-1.0",
            "CC0 1.0 (Wikidata structured data)",
            "https://creativecommons.org/publicdomain/zero/1.0/",
            False,
            False,
            "Wikidata (https://www.wikidata.org)",
        ),
        License(
            "annict-api-terms-2026",
            "Annict API terms of use (no bulk redistribution, images not licensed)",
            "https://annict.com/terms/api",
            False,
            False,
            "Annict (https://annict.com)",
        ),
    )
}
