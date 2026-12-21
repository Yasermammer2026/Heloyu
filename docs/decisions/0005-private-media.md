# ADR 0005: Private profile photos

- Status: accepted (Phase 3.6, 2026-12-20)
- Requirements: ACC-04 (optional photo), ACC-10 (private until matched), SAF-06, DATA-01, ARC-06
- Design: V3 p. 5 (photo question, moved to profile), p. 27 (profile header)

## Context

A profile photo is optional and private: nobody but its owner may see it in Phase 3, and in later phases only people
the visibility policy allows ([ADR 0004](0004-profile-visibility.md)). Uploads are untrusted input from a phone
camera: they can be huge, carry GPS coordinates and device details in EXIF, lie about their type, or be decompression
bombs. Storage must work locally at no cost and move to a hosted S3-compatible service later without code changes.

## Options considered

| Option                                                        | For                                                                             | Against                                                                                     |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| Pre-signed S3 upload straight from the phone                  | No bytes through the API                                                        | The original (with EXIF) lands in the bucket before any check; needs a second clean-up pass |
| **Upload through the API, cleaned with Pillow, stored in S3** | One place validates and strips; only cleaned images exist; same code for any S3 | Bytes pass through the API (bounded at 5 MB, rate limited)                                  |
| Store images in PostgreSQL                                    | No extra service                                                                | Bloats backups and the database; poor fit for later delivery                                |
| Public bucket or signed public URLs                           | Simple display                                                                  | A leaked URL is a leaked photo; contradicts "private until matched"                         |

## Decision

1. **The API receives the upload** (`PUT /v1/me/photo`, multipart, 5 MB cap checked from `Content-Length` and again
   while reading; 20 uploads an hour) and **never stores the original**.
2. **Pillow decodes it for real**: only JPEG, PNG and WebP; more than 40 megapixels (or Pillow's decompression-bomb
   check) is refused; orientation is applied from EXIF, then the image is re-encoded to WebP (longest side 1080,
   quality 82) **without any metadata**, so GPS, camera and time stamps are gone. Refusals have distinct codes
   (`too_large`, `unsupported_type`, `too_many_pixels`, `unreadable`, `empty`).
3. **Private S3-compatible storage** behind a small `Storage` protocol (boto3, path-style addressing, timeouts):
   SeaweedFS locally (dev volume; the test stack keeps it in memory), any S3 service in production. Keys are random
   (`photos/<user>/<uuid>.webp`) and never shown to clients.
4. **`media_objects` records each object** (owner, kind, key, type, size, dimensions, deletion time). A partial unique
   index allows one current profile photo per person. Replacing or removing a photo retires the row and deletes the
   old object; a failed database write deletes the new object.
5. **Served only through the API to the people the policy allows**: in Phase 3 that is the owner
   (`GET /v1/me/photo`, `Cache-Control: private, no-store`, `nosniff`). The app fetches it with the person's token and
   shows it from memory; there is no public URL.
6. **The phone uses the system photo picker** (`expo-image-picker`, square crop): Android's picker needs no storage
   permission, and no camera access is requested.

## Consequences

- Phase 4 adds a route that serves a match's photo through the visibility policy; the storage and cleaning stay.
- Account export and deletion (3.7) must include and delete `media_objects` and their stored objects.
- Integration tests run against a real SeaweedFS in the test stack; a guard refuses any bucket not ending in `-test`
  on any port but the test one.
- Production needs a hosted S3-compatible bucket and credentials (a cost and provider decision, DEC-04); none is
  activated in Phase 3.
