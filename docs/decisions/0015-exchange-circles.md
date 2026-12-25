# ADR 0015 — Exchange circles

This changes decision 1 of [ADR 0011](0011-circles.md). Yasser approved exchange first, opening at three and growing to five, a bilingual question and an optional delayed backup. The details below are proposed.

Use exactly two targets. Everyone speaks the other language and each side has at least one advanced speaker of the other side's target (native, C1 or C2). Dialects stay separate. Apply the level spread within each side. Check safety and comfort across every pair. Prefer balanced groups and invite the missing side first. A departure or profile edit never removes another member.

Offer exchanges before looking for same-language groups. Each backup member must have waited CIRCLE_BACKUP_DAYS (default seven) or have no other spoken language open for matching. Declining preserves queue age. Keep waiting also disables backups until the owner allows them again.

Use the existing request and room locks. Recheck the language pair and eligibility at final acceptance. The API exposes language codes and group counts without naming a helper. Migration 0019 labels existing circles as same-language and adds a second language only for exchanges. A downgrade discards the additional language and preference.
