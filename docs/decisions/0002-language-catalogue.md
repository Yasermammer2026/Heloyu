# ADR 0002: Language catalogue, search and waiting lists

- Status: accepted (Phase 3.3, 2026-12-19)
- Requirements: LAN-01, LAN-02, LAN-03, LAN-04 (catalogue part), ACC-03 (data)

## Context

Onboarding (V3 p. 4, "I want to speak…") lets people pick any language or dialect, searched in any script ("Any language, any script"). The catalogue must:

- be configuration, not code, with no fixed limit on its size (approval condition, 2026-12-18);
- hold dialects under their language;
- keep interface localisation, learning and matching availability, and AI support separate (LAN-02);
- offer waiting lists, with permission, for languages whose matching pool is not open (LAN-03).

## Decision

1. **Identifiers are BCP 47 tags.** Languages use the shortest tag (`en`, `ar`, `zh`). Arabic varieties use their ISO 639-3 codes (`arz` Egyptian, `apc` Levantine, `afb` Gulf, `acm` Iraqi, `ary` Moroccan, `arq` Algerian, `aeb` Tunisian, `ayl` Libyan, `apd` Sudanese) with `parent_id` pointing at `ar`.
   - `ar` stands for Arabic in general and Modern Standard Arabic, as BCP 47 recommends for the macrolanguage, rather than `arb`.
   - Codes are unique regardless of case and checked against a BCP 47 pattern. Scripts are checked against the ISO 15924 pattern.
2. **Tables:**
   - `languages`: code, parent, script, direction, native name, `matching_status` (`open`, `waitlist` or `closed`), `ui_localized`, `ai_supported`, `level_scale`, `listed` and `sort_order`.
   - `language_names`: any number of names per locale with one primary, so aliases ("Farsi", "Masri", "Darija", "الفصحى") find the right entry.
   - Nothing in code or schema enumerates languages. Operations staff will edit them in 3.8. `listed = false` hides an entry without breaking existing references.
3. **Seed.** Migration `0002` carries a frozen initial catalogue: 41 languages plus 9 Arabic varieties, with English, Arabic and native names.
   - English and Arabic are `open` and interface-localised.
   - Every other entry starts on `waitlist` (LAN-04).
   - No language is `ai_supported`, because no AI feature exists yet.
   - This includes the Arabic varieties. That is a starting proposal that operations can change; it is not a product rule.
4. **Search.** Every name has a `search_key`, built by the same function the query goes through (`modules/languages/search.py`):
   - NFKD, combining marks removed, then NFC again, so Hangul stays composed;
   - case folding;
   - Arabic letter folding: ة/ه, ى/ي, Persian ی/ک, tatweel and hamza seats (via decomposition);
   - hyphens and apostrophes ignored.

   The query matches names in any locale with `LIKE '%key%'`, with LIKE's wildcards escaped. Results rank: whole name, then start of name, then start of a word, then anywhere; ties follow the catalogue order. Pages use `limit` and `offset` with `next_offset`.

5. **Waiting lists.** `PUT /v1/me/waitlists/{code}/{format}` is idempotent (201 on joining, 200 on updating).
   - Joining requires `contact_consent: true`, and each entry links to its own `waitlist_contact` consent record.
   - `DELETE` removes the entry and withdraws that consent, keeping the record as evidence.
   - Entries record level, scope and an optional language offered in return (the "pair" in LAN-03).
   - Open languages answer 409 `language_open`; closed ones 409 `waitlist_closed`.
   - Campus scope is refused (409 `campus_needs_membership`) until Campus Connect (3.5) can prove a membership.
   - A lost race on the unique key is retried once.
6. **Access.** The catalogue is public, read-only data (DATA-01 "public catalogue"), limited to 120 reads per minute per address. Waiting lists need an eligible account; each person reads and changes only their own, by construction (`/v1/me/...`). Waitlist writes are limited to 30 per hour per account.

## Alternatives considered

- **A fixed list in the apps,** or the platforms' display-name APIs such as `Intl.DisplayNames`. Rejected: it isn't configurable, has no aliases, and dialect coverage (`arz`, `apc`, `afb`…) is uneven across platforms and Hermes. The server stays the single source of names.
- **PostgreSQL full-text search.** Rejected for this use: language names are one to three words, and the stemming dictionaries don't help with Arabic or with partial typing ("span" → Spanish).
- **`pg_trgm` trigram index.** Deferred. The catalogue is tens of rows, so a sequential scan takes well under a millisecond. If the catalogue grows to the full ISO 639-3 set (about 7,900 entries), a GIN trigram index on `search_key` is the next step. It needs no API change.

## Consequences

- New languages or aliases need data only: a row plus names, with no app release.
- A future change to the normalisation needs a data migration that recomputes `search_key`. The integration test `test_seeded_names_are_complete` fails if stored keys drift from the function.
- Telling people when a list opens (LAN-03) needs operations to open a language and an email job. Both arrive with administration (3.8).
