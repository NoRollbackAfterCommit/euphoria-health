"""Clinical library: official terminologies and Euphoria content packs, versioned, diffed, reviewed (docs/LIBRARY.md).

    pipeline.py   load -> stage -> validate -> diff -> release -> publish
    verify.py     pack item refs checked against official sources (local releases, then online lookups)
    adopt.py      copy library items into a hospital's own catalogue tables; updates and accept
    packs.py      pack files on disk and the public feed manifest
    adapters/     one per source: feed, loinc, who_icd, mesh, snomed, csv

CLI: `python -m app.library sync [--source KEY] | load-packs [--if-empty] | verify [--online]`.
"""
