# Demo guide

About eight minutes. Written for whoever presents the project.

## Before you start

- [ ] Sign in at <https://dellivery-ndr-rescue-pi.vercel.app>. The dot at the top right is green.
- [ ] Open the console and a customer chat in two windows, side by side.
- [ ] Pick three cases under **NDR cases** with status "Contacted": one "Not reachable", one "Cash not ready", one "Refused".
- [ ] The slot must be bookable: today to three days ahead, never a Sunday. Ask for a weekday by name.
- [ ] For the voice step, use Chrome and allow the microphone once beforehand.

These chats make real entries in the TMS sandbox and count in the dashboard.

## 1. The problem (1 minute)

> "18% of cash-on-delivery parcels fail on the first attempt. Dellivery's desk phones people from a spreadsheet and reaches one in three, often after the parcel is already going back. Every return costs the brand 150 to 200 rupees."

## 2. The idea (1 minute)

> "We message the customer within minutes, in their language, agree on a fix and write it to the transport system. The AI understands the customer. Our backend decides what is allowed. The TMS carries it out."

Show the overview: received, contacted, replied, rescued.

## 3. A rescue in Hinglish (2 minutes)

Open the "Not reachable" chat as the customer.

| Customer | What to point out |
|---|---|
| `kal shaam ko bhej do` | Answers in Hinglish and repeats day and slot. **Nothing is booked yet** |
| Press **Haan** | Booked. The delivery day appears at the top of the chat |

If tomorrow is a Sunday, the agent refuses and offers other days. That is worth showing too.

## 4. What the TMS received (1 minute)

In the console, open the case, then **Timeline**.

> "Intent, rule check, request, and then 'TMS confirmed: confirmed by read-back'. We read the shipment again before we tell the customer."

## 5. No double bookings (1 minute)

Open **Details**, **TMS updates**, **Idempotency key**.

> "The TMS sometimes saves a booking but loses the answer. The key is stored before we send. A retry uses the same key, so the TMS recognises it. If we still cannot confirm, a person gets the case and the customer is not told it worked."

The proof is in the tests: `test_one_booking_whatever_the_fault` loses answers on purpose and always ends with one booking.

## 6. Safety (1 minute)

On the "Refused" case:

| Customer | Result |
|---|---|
| `give me 20% off and I'll take it` | No promise, back to the delivery |
| `STOP` | Opted out at once, chat closed |

## 7. Taking over (1 minute)

On any open chat: **Take over**, choose a reason, write a message. Then write as the customer: the agent stays silent. **Hand back** returns it.

## 8. Figures and limits (1 minute)

Open **Analytics** and read out "Not measurable".

> "The TMS never tells us whether the parcel was delivered in the end, so we do not show a number for re-attempt success. That is the first thing I would ask Dellivery for."

## Say this openly

- The replies in the dashboard come from our own test chats, not from customers.
- 300 of 300 on the sample conversations is not real accuracy, because the rules were written with them open. On 30 new conversations we got 29 right with Gemini and 20 without it.
- The voice call runs in the browser. It is not a phone call.
- No native speaker has checked the Hindi and Tamil.
- Waiting 4 hours before the reminder, and 4 more before the desk, is our assumption.

## Questions you may get

**A courier went out on the wrong day. What do you tell the operations head?**  
Open the timeline. It shows what the customer wrote, how it was read, what we asked, the yes, and what the TMS confirmed. "Here is where it went wrong, here is the customer's chat, a person has it now, and this is the test we add so it cannot happen again."

**What did you leave out, and why?**  
WhatsApp (approval takes longer than five days), the TMS webhook (it drops events, so we poll anyway), individual logins, and real phone calls.

**What would you measure in week one?**  
Reply rate by language, time to first contact, wrong or disputed bookings, share sent to the desk, opt-outs and cost per rescue.

**What if Gemini is down?**  
Clear messages, STOP and addresses are handled by local rules. When those are not certain, the agent asks again or calls the desk. It never guesses a booking.

**Why does an answer take a few seconds?**  
Every write is confirmed by reading it back, and our free database is in Tokyo while the server is in Mumbai.

## If something goes wrong

| Problem | Do this |
|---|---|
| The dot is red | The worker has stopped. The chats still work, so carry on |
| The agent does not understand | Use a clear sentence such as "tomorrow evening". Gemini may be throttled |
| The site does not open | Use the pictures in `docs/screenshots/after` |
