# ADR 0015 — Exchange circles

This changes decision 1 of [ADR 0011](0011-circles.md). Yasser approved exchange first, opening at three and growing to five, a bilingual question and an immediate fallback and two active circles. The details below are proposed.

Use exactly two targets. Everyone speaks the other language and each side has at least one advanced speaker of the other side's target (native, C1 or C2). Dialects stay separate. Apply the level spread within each side. Check safety and comfort across every pair. Prefer balanced groups and invite the missing side first. A departure or profile edit never removes another member.

Offer exchanges before looking for same-language groups. Each backup member must have waited CIRCLE_BACKUP_DAYS (default zero) or have no other spoken language open for matching. Declining preserves queue age. Keep waiting also disables backups until the owner allows them again.

Use the existing request and room locks. Recheck the language pair and eligibility at final acceptance. The API exposes language codes and group counts without naming a helper. Migration 0019 labels existing circles as same-language and adds a second language only for exchanges. A downgrade discards the additional language and preference.

CIRCLE_LIMIT defaults to two. Every additional circle needs a fresh request. Give people without a circle priority, then try exchange seats and groups before backups for the same page. Someone in a same-language circle can only take an exchange unless none of their other languages is open. Proposed safeguards keep declined or expired groups apart during the introduction cooldown and defer backups for the declining or nonresponding person for CIRCLE_BACKUP_COOLDOWN_HOURS (default 24). Exchanges remain available. A changed learning language preserves existing rooms but may prevent refilling seats when the group no longer fits.
