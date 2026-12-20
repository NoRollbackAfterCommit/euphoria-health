# Euphoria content packs

One JSON file per pack (`<pack>.json`, lower-case name). Format, kinds and properties: `docs/LIBRARY.md`.

How a pack reaches hospitals:

1. Edit or add a pack here; bump its `version` (e.g. `2026.12.2`).
2. `python -m app.library load-packs` validates it (required fields per kind, UCUM-style units as warnings, low <= high,
   unique codes across all packs), diffs it against what is live and stages a release. A pack that fails validation is
   left out and reported; the others still load. The first load of an empty library (seeding) publishes straight away;
   later releases wait for a user with platform approve permission (`POST /api/library/releases/{id}/publish`).
3. This server's public feed (`GET /api/library/feed`, manifest with sha256 per pack) serves these files. Hospital
   servers with `EH_LIBRARY_FEED_URL` pointing at it and `EH_LIBRARY_SYNC=on` pull changed packs daily, check the sha256,
   and stage them for their own clinician's approval. Items a hospital adopted are never changed until a reviewer accepts
   the update.

Rules: never reuse or rename a `code` (retire it by removing the item); only put official codes in `refs` you are sure of
(they are verified against LOINC / ICD / SNOMED / MeSH releases when loaded); keep `review.status` honest.
