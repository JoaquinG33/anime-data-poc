"""Private, single-user anime catalogue and viewing log."""

from anime_poc import models

# Attributes only this application uses. They are registered here because anime_poc/models.py is frozen
# by the audit of PoC 2.1 (results/poc2_1/frozen_sha256.txt): editing it would invalidate the drawn sample.
models.ATTRIBUTES |= {
    "season_number",  # ordinal qualified by its parent series
    "franchise_title",  # label qualified by the franchise id
}
