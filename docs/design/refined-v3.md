# Heloyu Design V3, refined (proposal, December 2026)

**Status:** a proposed revision for the product owner. The official reference remains [Design V3](../../Doc/Heloyu%20—%20Design%20V3.pdf) (27 pages); this document does not replace it and the PDF is unchanged. Where they disagree, V3 wins until this proposal is accepted.

**Evidence:** before/after screenshots by journey in `~/heloyu-review/ui-refresh/` (open `index.html`). Decision record: [ADR 0008](../decisions/0008-visual-refinement.md). Per-screen findings: [ui-audit.md](ui-audit.md).

## 1. What Heloyu should feel like

Heloyu is a human-centred language exchange: not dating, not a feed, not a directory, not a classroom, not an AI companion. The interface should feel like a good conversation:

- **Warm, not loud.** One accent at a time on calm paper; colour means something (you, your partner, a highlight, AI).
- **Quiet confidence.** Big, plain words for what matters; small print only where it truly is small print.
- **Honest.** Nothing pretends to exist before it does ("Introductions open soon", not an empty feed).
- **Two languages, one product.** Arabic is first-class: the whole layout mirrors, numbers and codes don't.

## 2. Colour

The brand palette is unchanged: Tangerine `#FF6A3D` (you), Deep teal `#0B5D57` (partner), Sun `#FFC93C` (highlight, Campus), Lilac `#B7A8FF` (AI only), Ink `#15161A`, Paper `#FFF7EC`.

**Accent discipline.**

- A screen leads with one accent.
- Other brand colours appear only where they carry their meaning: a partner's teal, Campus sun, AI lilac.
- Large fields of colour are reserved for moments: welcome, a header band, a state.

**Refinement tokens** (additive; every pair below is tested for WCAG AA):

| Token                              | Value        | Use                                                                    |
| ---------------------------------- | ------------ | ---------------------------------------------------------------------- |
| `tangerineTint` / `youSurface`     | `#FFE5DA`    | "You" cards on the hub, error notices in the admin                     |
| `tealTint` / `partnerSurface`      | `#DCEDEA`    | Confirmations, success notices                                         |
| `sunTint` / `highlightSurface`     | `#FFF0C2`    | Campus status, highlights                                              |
| `disabledSurface` / `disabledText` | sand / stone | Disabled buttons keep their shape and stay readable (≈ 6:1), no fading |

The accessible control colours approved in Phase 3.4 (taupe outlines, `tangerineStrong` switches) stay.

## 3. Type

Figtree for Latin, IBM Plex Sans Arabic for Arabic, chosen per run of text (mixed lines render each script in its own face).

- **Body reading text:** 16 on 24 (1.5), up from 22, for calmer paragraphs and WCAG 1.4.12 spacing; Arabic lines stay 1.25× taller.
- **Display (36/40, 800)** for the one sentence a screen is about; **title (28/34)** for form screens; **headline (22/28)** for sheets and cards.
- **Overlines** (12, tracked, uppercase) label groups in Latin only; Arabic never letter-spaces (it would break joining).
- **No text under 12 dp;** readable text 14 dp and up. "Larger text" and the OS font scale both scale every step.

## 4. Space, shape and depth

- 4-point spacing; screens inset 24; groups 16 apart; items 8–12.
- People are bubbles: three round corners and one tight "tail" corner, mirrored in Arabic.
- Cards are 24-radius on paper. Hub cards lift with a soft, warm shadow (`elevation.card`); floating layers (sheets, dialogs) use `overlay`. Everything else is flat.

## 5. Components (what changed)

| Component  | Refinement                                                                                                                                            |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Button     | Press scale (0.97, spring); disabled on sand with readable text; V3 variants unchanged                                                                |
| Chip       | Selected pills show a check (state never by colour alone); press scale                                                                                |
| Code field | New. Six digit cells over one real input (paste, autofill, screen readers); left-to-right in every language                                           |
| Toggle     | Spring thumb with a soft lift                                                                                                                         |
| Segmented  | The chosen segment lifts off the sand track                                                                                                           |
| Sheet      | Backdrop fades, panel springs up; clearer grabber                                                                                                     |
| Skeleton   | New. Placeholder blocks in the shape of what is loading, breathing gently                                                                             |
| Screen     | No reserved space for the offline banner while online                                                                                                 |
| Auth frame | Optional illustration (hidden while typing and on screens under 720 dp), an address line that never breaks a sentence, inline action on short screens |

## 6. Illustration

Six original compositions drawn in code (`apps/mobile/src/ui/illustrations.tsx`):

| Name         | Used on                      |
| ------------ | ---------------------------- |
| Conversation | sign-in                      |
| Mail         | code entry, password reset   |
| Safety       | the empty Blocked list       |
| Waiting      | the hub's introductions card |
| Farewell     | account deletion             |
| Pause        | restricted account           |

Rules:

- Built only from bubbles, bars, dots and simple marks; palette colours.
- No people, faces, flags, logos or baked-in text.
- 3:2 frame.
- Decorative, so hidden from screen readers.
- Mirrored in Arabic only when the composition has a direction, such as a conversation or something leaving.

## 7. Motion

Motion explains a change; it never delays an action.

- **Press:** scale to 0.97 and back (spring, about 120 ms).
- **Enter:** opacity plus 16 dp rise, 320 ms, 70 ms stagger between siblings.
- **Ambient:** only on the welcome screen. Bubbles drift 5 dp over about 4 s, each on its own period.
- **Sheets:** the panel springs up while the backdrop fades.
- **Reduce motion:** everything holds still and appears at once, following the live OS setting.
- **Implementation:** React Native Animated on the native driver (transform and opacity only); see ADR 0008 for why not Reanimated yet.

## 8. Arabic and direction

- The whole layout mirrors, including tails, chevrons, progress and illustrations that carry direction.
- Some things never mirror: digits and codes, e-mail addresses, logos, check marks, media controls.
- User text is isolated (FSI/PDI) and aligned by its own first strong character.

## 9. Screens

| Journey                 | Highlights                                                                                                          |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Welcome and auth        | Drifting greetings that fit any height; code cells; address chip; mail illustration; inline action on small screens |
| Language and onboarding | Selected chips show a check; V3 layouts otherwise unchanged                                                         |
| Campus                  | Code cells and address chip as in auth                                                                              |
| Home                    | Personal hub from existing data; honest "introductions open soon"; sign-out moved to settings                       |
| Profile and settings    | No stripe under the coloured header; sign-out in the settings list                                                  |
| Safety and privacy      | Calm illustrations on deletion and restricted screens; wording unchanged                                            |
| States                  | V3's four states unchanged; skeletons where the layout is known                                                     |
| Admin                   | Quiet current-page marker, soft cards, tabular numbers, row hover and focus, tinted notices                         |

## 10. Not changed, on purpose

- V3's sun "Student?" button on the welcome screen.
- Underlined text links, as V3 draws them.
- The onboarding progress dots.
- The report sheet's flat list: every reason stays one tap away.
- No consent, legal or safety wording changed.
- No navigation added; no feature added.
