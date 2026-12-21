# UI/UX audit: Phase 3 screens (December 2026)

Baseline: commit `e989d22`, Phase 3 complete and passing the fresh release gate. "Before" images are the Phase 3 evidence screenshots in `~/heloyu-review/phase-3.*`, plus a small-screen (360 × 640 dp) pass at 130% system text in `~/heloyu-review/ui-refresh/before/small-130/`. "After" images and side-by-side pairs are in `~/heloyu-review/ui-refresh/` (open `index.html`).

The reference is the official Design V3 (27 pages). Phase 3 already follows it closely: palette, type, bubbles, chips, visibility pills, settings tiles, states. This audit is about the distance between "faithful" and "finished": hierarchy, rhythm, motion, illustration, the moments V3 does not draw, and the details that show on a real device.

Status: ✅ improved in this milestone · ➖ deliberately unchanged (V3 is right) · 📝 noted for later.

## Cross-cutting findings

| #   | Finding                                                                                                                                                                                             | Improvement                                                                                                                                                                                                                          | Status              |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------- |
| C1  | Screens V3 does not draw (sign-up, verify, sign-in, forgot, reset, eligibility, Campus code, deletion, restricted, signed-in home) are plain stacks of fields under a title: correct but anonymous. | Shared auth frame gains an optional illustration (hidden while typing) and an address line; code entry, forgot-password, deletion and restricted screens get illustrations. Sign-up keeps its structure (its grouping is unchanged). | ✅ partly           |
| C2  | Primary buttons outside onboarding are small start-aligned pills that float mid-screen; the main action is hard to find with one thumb.                                                             | Form screens already pinned a full-width main action; on short screens with the keyboard open it now moves inline after the fields so the field being typed in stays visible.                                                        | ✅                  |
| C3  | Disabled buttons fade the whole button to 40% opacity: grey-on-paper text at about 2:1, and the control looks broken rather than waiting.                                                           | Disabled uses sand with stone text (6.1:1) and keeps its shape.                                                                                                                                                                      | ✅                  |
| C4  | One-time codes are typed into a single plain field; nothing shows how many digits remain beyond a "0/6" counter.                                                                                    | Six code cells over one real text field (paste, autofill, screen readers and test ids unchanged), on e-mail verification and Campus.                                                                                                 | ✅                  |
| C5  | Long e-mail addresses break mid-word and run into the sentence around them.                                                                                                                         | Addresses sit on their own line in a quiet chip, isolated for bidi (verification and Campus code).                                                                                                                                   | ✅                  |
| C6  | No illustration outside the welcome bubbles and the four V3 states; success, waiting and safety moments are text only.                                                                              | Six original vector illustrations in V3's bubble language; used on the hub, code entry, forgot-password, sign-in, the empty Blocked list, deletion and restricted.                                                                   | ✅                  |
| C7  | Motion is limited to the loading dots; presses give only an opacity change; sheets appear without settling.                                                                                         | Press scale on buttons and chips, drifting welcome bubbles with a staggered arrival, spring-in sheets with a fading backdrop, spring switch. All still under reduce motion. Haptics deferred (native rebuild, ADR 0008).             | ✅ (haptics 📝)     |
| C8  | Accent colours compete on some screens (welcome: tangerine field plus ink, sun, teal, lilac bubbles plus a sun button).                                                                             | Hub and new surfaces lead with one accent on paper using tints. The welcome screen keeps V3's colour field and sun student button.                                                                                                   | ✅ partly (V3 kept) |
| C9  | Section overlines are uppercase and letter-spaced; in Arabic they fall back to plain bold, so the two languages show different hierarchies.                                                         | Overlines already avoid letter-spacing in Arabic; unchanged.                                                                                                                                                                         | ➖                  |
| C10 | Underlined "ghost" links (Show password, Read the Terms, Skip) compete with each other and with body text.                                                                                          | V3 underlines its text links (p. 2 "Talk now instead"); kept.                                                                                                                                                                        | ➖                  |
| C11 | The signed-in home is a placeholder: title, address, four buttons including two sign-out buttons.                                                                                                   | A calm personal hub from existing data only; sign-out moved into settings.                                                                                                                                                           | ✅                  |
| C12 | Loading inside lists and profile sections is a centred spinner even where the layout is known.                                                                                                      | Skeleton primitive added and used on the hub; other lists keep the V3 loading state.                                                                                                                                                 | ✅ partly           |

## Per screen

### 8.1 Welcome and authentication

| Screen         | Problems                                                                                                                                           | Improvement                                                                                                                                              | Status                        |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------- |
| Welcome        | Static bubbles; the sun "Student?" button is as loud as the main action; the private-by-default line wraps under the account link on small phones. | Bubbles drift gently and arrive in a short stagger; main action ink, student path a calm secondary with the cap icon.                                    | ✅                            |
| Sign-up        | Long single column; date-of-birth cells crowd; terms links are two loose underlined lines.                                                         | Order and grouping unchanged (V3). On short screens with the keyboard open the main action moves inline after the fields; the disabled state is legible. | ✅ partly (grouping not done) |
| Verify         | Single field; the address breaks across lines; resend countdown is muted grey.                                                                     | Code cells, mail illustration, address chip. Countdown unchanged.                                                                                        | ✅                            |
| Sign-in        | Error state is two red outlines with "Required." under each, but no summary.                                                                       | Conversation illustration (hidden while typing). Field errors unchanged; an announced summary line was not added.                                        | ✅ partly (summary not done)  |
| Forgot / reset | Same anonymous stack.                                                                                                                              | Forgot gets the mail illustration and address rhythm of verify; reset unchanged apart from shared components.                                            | ✅ partly                     |
| Eligibility    | Plain form.                                                                                                                                        | Shared component refinements only; copy unchanged (consent wording is not touched).                                                                      | ➖                            |

### 8.2 Language selection (V3 p. 4)

| Problems                                                                                                | Improvement                                  | Status      |
| ------------------------------------------------------------------------------------------------------- | -------------------------------------------- | ----------- |
| Long dialect names truncate ("Egyptian Ara…") inside the cards.                                         | Not done in this milestone.                  | ❌ not done |
| The level bubbles have no visible scale labels, only the chosen code at the end of the "I get by" line. | Unchanged (V3). Haptics deferred (ADR 0008). | ➖          |
| "I speak" row sits on the baseline of the chips and reads as a sentence fragment.                       | ➖ V3 draws it this way.                     | ➖          |

### 8.3 Onboarding (V3 pp. 5–7)

| Problems                                                                                    | Improvement                                                                           | Status      |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ----------- |
| Rhythm (p. 6) is a long wall of outlined chips in four groups; the heavy outlines dominate. | Softer unselected chips (surface fill, lighter outline), selected chips show a check. | ✅          |
| Progress is dots only; screen readers get "step 2 of 4" but sighted users have to count.    | ➖ V3's dots stay; the label is already announced.                                    | ➖          |
| Chat prompts (p. 5) appear all at once.                                                     | Not done in this milestone; the prompts appear as before.                             | ❌ not done |

### 8.4 Campus Connect (V3 p. 8)

| Problems                                                               | Improvement                                                                                               | Status |
| ---------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ------ |
| Code screen repeats the e-mail screen's header and breaks the address. | Code cells and address chip as in verify.                                                                 | ✅     |
| "Campus is open" success has no sense of arrival.                      | Unchanged: V3's sun header already carries the Campus bubble, and a second illustration only repeated it. | ➖     |

### 8.5 Home, profile and settings (V3 p. 27)

| Screen   | Problems                                                                                           | Improvement                                                                                           | Status |
| -------- | -------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- | ------ |
| Home     | Placeholder (see C11).                                                                             | Greeting, languages and level, Campus status, profile nudge, honest "introductions open soon", links. | ✅     |
| Profile  | A thin paper stripe shows between the tangerine status bar and the tangerine header when scrolled. | Header and status bar share one surface.                                                              | ✅     |
| Settings | Sign-out lives on the home placeholder only.                                                       | "Sign out" and "Sign out everywhere" join the settings list (same actions, same ids).                 | ✅     |

### 8.6 Safety and privacy

| Problems                                                           | Improvement                                                                                                                    | Status |
| ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ | ------ |
| Deletion and restricted screens are text only; the mood is abrupt. | Calm illustrations (farewell, pause); wording and actions unchanged. The empty Blocked list also gets the safety illustration. | ✅     |
| Report sheet: eleven radio rows at one weight; long and flat.      | ➖ Every reason must stay one tap away; spacing tightened slightly only.                                                       | ➖     |

### 8.7 App states (V3 p. 2)

| Problems                          | Improvement                                    | Status |
| --------------------------------- | ---------------------------------------------- | ------ |
| The four states already match V3. | ➖ Kept; the skeleton is used on the hub only. | ➖     |

## Admin

| Problems                                                                                | Improvement                                                                                      | Status      |
| --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | ----------- |
| Paper background with tangerine active nav item reads as consumer app, not a work tool. | Neutral work surface, ink nav with a quiet active marker, tangerine kept for the brand mark.     | ✅          |
| Overview cards: large numbers but no grouping between moderation and operations.        | Not done: the overview keeps its layout; cards gain the shared card shadow and tabular numerals. | ❌ not done |
| Tables are dense with no row separation on hover or focus.                              | Row rules, hover and focus-within states, tabular numerals.                                      | ✅          |
