# Discovery note: NDR rescue pilot

Sources: client brief, kick-off call, 2,000 NDR events, 300 sample conversations and the TMS sandbox. Estimates and assumptions are marked.

## The problem

About 18% of cash-on-delivery (COD) orders fail on the first attempt. The desk reaches about 35% of those customers, usually after the courier has already marked the parcel for return. Each return costs the brand ₹150 to ₹200, and brands are leaving over it. The delay does as much damage as the failure.

## Users

| User | Needs |
|---|---|
| Customer | A quick fix in their own language, without a call |
| NDR desk, 40 people in Gurugram, led by Fatima | See every conversation, take over any of them, and handle only the cases that need a person |
| Ritu, Head of Last-Mile Operations | How many parcels were rescued, and the cost of each |
| Karan, TMS engineer | No overload and no double bookings |
| Courier | The right slot and address on the next run |
| Legal and finance | No personal data at AI vendors, STOP respected, cost under ₹10 or explained |

## Today's process

1. The courier marks a failed attempt in the TMS.
2. The desk copies cases to a spreadsheet and calls customers one by one.
3. Most customers do not answer. Some conversations turn abusive.
4. If a fix is agreed, someone updates the TMS by hand. Often the return has already started.

## What the data shows

| Failure reason | Share of 2,000 | Way to rescue it |
|---|---|---|
| Not reachable | 38% | New slot |
| Address issue | 23% | House number, landmark, checked pincode |
| Asked for later | 14% | New slot |
| Refused | 13% | Listen, offer another try, do not argue |
| Cash not ready | 12% | Switch to prepaid |

- Three in four failures are about contact, timing or cash, or need only an address. Refusals are the minority, so most cases can be rescued.
- 31% of events have no preferred language, so the agent must detect it from the reply.
- The samples are 31% English, 29% Hinglish, 23% Hindi and 16% Tamil.

## Success metrics

| Metric | Today | Pilot target | How it is measured |
|---|---|---|---|
| RTO rate | 31% | Below 24% | Returns booked in the TMS, of all NDR cases |
| Re-attempt success | Not given | Above 70% | **Needs delivery results, which the TMS API does not provide** |
| Median time to resolve | Not given | Under 2 hours | First message to TMS-confirmed outcome |
| First contact | Often after the return is marked | Within 30 minutes | Failed attempt to first message |
| Cost per rescue | Not given | ₹10 or less | Model use and message fees, divided by rescued cases |

"Rescued" means that the TMS confirmed a new slot, a corrected address or a switch to prepaid. It does not yet mean delivered.

## Scope

**In the pilot**

- Poll the NDR feed and message every customer on a web chat in English, Hindi, Hinglish or Tamil.
- New slot, corrected address, prepaid link, confirmed return and opt-out, each confirmed by the customer where it changes the order, and each written to the TMS once.
- One reminder, then the desk.
- Console with filters, conversations, takeover, timeline and metrics.

**Not in the pilot, and why**

- WhatsApp Business: approval takes longer than five days. The web chat proves the flow, and the channel can be swapped later.
- TMS webhook: Karan said it drops events, so polling is needed anyway.
- Refunds, discounts and complaints: the agent may not promise them, so these go to the desk.
- Choosing which brands or customers deserve a rescue: every case gets the same treatment.
- Login per operator: one shared token is enough for a pilot, but not for a rollout.

## Risks

| Risk | What we do |
|---|---|
| A lost TMS response leads to a double booking | Store the idempotency key first, retry with the same key, and read the shipment back |
| The agent books the wrong slot | Repeat the day and slot and wait for a yes. The backend checks every date |
| Personal data reaches the AI vendor | Remove phone numbers and addresses before the call. Parse addresses locally |
| A false promise costs a brand money | Fixed reply texts and a filter on promises |
| The AI service is slow or down | Local rules handle the main flows alone |
| 30 requests a minute limits scale | About 40 pages are needed to read 2,000 open cases. A larger rollout needs a higher limit or a feed of changes |
| Customers ignore an unknown sender | Unproven in a sandbox. This is the first thing to measure |

## Questions for Dellivery

1. Can we get delivery results, so that re-attempt success can be measured?
2. How long should we wait before the reminder and before the desk takes over? We assumed 4 hours each.
3. When does each delivery slot end? We assumed 12:00, 16:00 and 20:00 for same-day bookings.
4. Which brands join the pilot, and which similar brands can we compare them with?

## Week 1 of a real rollout

Start with a few brands and measure reply rate by language, time to first contact, wrong or disputed bookings, share of cases sent to the desk, opt-outs, and cost per rescue. A single double booking stops the rollout until it is explained.
