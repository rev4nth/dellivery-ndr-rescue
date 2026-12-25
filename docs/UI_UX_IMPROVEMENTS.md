# Interface improvements

Pictures: [`screenshots/before`](screenshots/before) and [`screenshots/after`](screenshots/after). Both sets show the same isolated test data.

| Before | After |
|---|---|
| ![Old overview](screenshots/before/desktop-2-overview.png) | ![New overview](screenshots/after/desktop-2-overview.png) |
| ![Old conversation](screenshots/before/desktop-4-conversation.png) | ![New conversation](screenshots/after/desktop-4-conversation.png) |

## Design principles

- **Work first.** Cases that need a person come before charts.
- **One accent.** Petrol green marks what you can act on. Green, amber and red appear only for status, always with an icon or a word.
- **Lines, not boxes.** Panels share edges and align. Shadows are kept for things that float.
- **Honest figures.** Missing data reads "No data yet", "Not entered" or "Not measurable". Sandbox data is labelled on every screen.
- **Plain words.** Buttons name what happens. Errors say what to do next.

Type is IBM Plex Sans with its Hindi companion, Noto Sans Tamil, and IBM Plex Mono for AWBs.

## What changed on each page

| Page | Changes |
|---|---|
| All pages | Collapsible menu, drawer on phones and tablets, breadcrumb, sandbox label, live feed status, notices after actions, confirmations, loading, empty and error states |
| Sign-in | New page. Asks for the operator's name, shows or hides the token, explains a wrong or ended session |
| Overview | The path from received to rescued, desk queue, system health (database, worker, poll, queue, Gemini), activity over time, latest activity |
| NDR cases | Filters stay in the page address and can be shared, brands come from the data, a side panel shows a case without leaving the list, cards on phones |
| Conversations | List, chat and case side by side; one at a time on a phone. A line says what the chat is waiting for. Search by AWB |
| Timeline | Filter by customer, TMS or desk. Shows retries, failed and confirmed writes |
| Takeover | Reason, owner, time in control, internal notes, and a warning before handing back. A second operator cannot take the same chat |
| Analytics | Client targets with how each is counted, periods, Gemini fallback, TMS results, cost split into AI, messages and hosting |
| Brand settings | Example of each tone, warning before an action is switched off, unsaved changes are marked |
| Customer chat | Page text in the customer's language, parcel and delivery day at the top, Yes and No buttons before anything changes, sent marks, a kept draft when sending fails |
| Voice | Labelled "Simulated call in your browser. This is not a phone call." Blocked microphone and silence are explained |

## Checked

- **Widths:** 360, 390, 430, 768, 1024, 1440 and 1920 pixels, seven screens each, no sideways scrolling.
- **Accessibility:** no violations of WCAG 2.2 AA found by axe on any page. Keyboard use, focus in dialogs and the skip link are tested. An automatic check cannot find every problem.
- **Touch:** every control is at least 32 pixels high on phones, and the main actions 40 or more.

## Decided against

- **Actions on many cases at once.** Every change needs the customer's yes, so there is no safe bulk action.
- **Dark mode.** It would double the visual testing for little gain in a pilot.
- **A chart library.** Three small charts did not justify the extra download.
