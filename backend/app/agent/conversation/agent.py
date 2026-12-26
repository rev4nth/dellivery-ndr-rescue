"""Conversation policy: what to ask, what needs a yes, and which TMS action may run.

The model never reaches this module's side effects. It only supplies a CustomerIntent.
"""

from collections.abc import Awaitable, Callable
from datetime import date, datetime
from typing import Any

from app.agent.conversation.guard import safe_reply
from app.agent.conversation.state import Memory, Outcome, ShipmentFacts, State
from app.agent.conversation.texts import day_name, help_text, say, sign_off, slot_name
from app.agent.intent import CustomerIntent, IntentName
from app.core.clock import now_ist
from app.integrations.tms import TmsRejected, TmsUnavailable
from app.rules.address import missing_address_parts, pincode_format_ok, resolve_city
from app.rules.delivery import allowed_dates, check_date
from app.services.writeback import WriteResult

I = IntentName  # noqa: E741
MAX_MISSES = 3

Execute = Callable[[str, dict[str, Any]], Awaitable[WriteResult]]
CheckPincode = Callable[[str], Awaitable[dict[str, Any]]]


class Agent:
    def __init__(
        self,
        facts: ShipmentFacts,
        memory: Memory,
        language: str,
        execute: Execute,
        check_pincode: CheckPincode,
        now: datetime | None = None,
    ) -> None:
        self.facts = facts
        self.memory = memory
        self.language = language
        self.execute = execute
        self.check_pincode = check_pincode
        self.now = now or now_ist()

    # -- entry point -------------------------------------------------------------------

    async def respond(self, intent: CustomerIntent) -> Outcome:
        memory, name = self.memory, intent.name
        if name is I.OPT_OUT:
            return await self._opt_out()
        if name is I.ABUSE:
            memory.pending, memory.awaiting = [], ""
            # An insult after a finished case must not replace the outcome that was reached.
            result = "" if memory.done else "closed_politely"
            return Outcome([self._say("close_politely")], State.CLOSED, result)
        if name is I.HUMAN:
            return self._escalate("customer_asked_for_person", self._say("handoff"))
        if "rto" in memory.done:
            return self._after_rto(intent)

        if name not in {I.UNCLEAR, I.OFF_TOPIC}:
            memory.misses = 0
        if name is I.CONFIRM or self._repeats_pending(intent):
            return await self._confirmed()
        if name is I.DENY:
            return await self._denied()
        if name is I.DISCOUNT_OR_REFUND:
            memory.topic, memory.pending, memory.awaiting = "", [], ""
            if "reattempt" in memory.done:
                return Outcome([self._say("no_promise_booked")], State.RESOLVED)
            return Outcome([self._say("no_promise")], State.COLLECTING_DETAILS)
        if name is I.REFUSAL:
            return self._ask_rto(intent.refusal_reason)
        if name in {I.RESCHEDULE, I.ADDRESS_UPDATE, I.PREPAID}:
            return await self._collect(intent)
        if name is I.PAYMENT_QUESTION:
            return self._explain_payment()
        if name is I.EXTRA_REQUEST:
            nudge, state = self._current_question()
            if "reattempt" in memory.done and not memory.pending:
                nudge = self._say("still_booked")
            return Outcome([f"{self._say('no_extras')} {nudge}"], state)
        return self._small_talk(intent)

    def _explain_payment(self) -> Outcome:
        """Say how it works and ask for a yes. Nothing changes before that."""
        memory, facts = self.memory, self.facts
        if "prepaid" in memory.done and facts.payment_link:
            text = self._say("done_prepaid", amount=facts.amount, link=facts.payment_link)
            return Outcome([text], State.RESOLVED)
        if blocked := self._not_allowed(["prepaid"]):
            return blocked
        memory.topic, memory.awaiting = "prepaid", ""
        memory.pending = [{"type": "prepaid", "payload": {"mode": "prepaid"}}]
        return Outcome([self._say("how_payment", amount=facts.amount)], State.AWAITING_CONFIRMATION)

    def _repeats_pending(self, intent: CustomerIntent) -> bool:
        """ "Yes, send it back" answers our question. So does insisting on a refusal (kickoff:
        "if they insist, we mark RTO"). Any new detail makes it a change, not an answer."""
        steps = {step["type"]: step["payload"] for step in self.memory.pending}
        if "rto" in steps:
            return intent.name is I.REFUSAL
        if not steps or not intent.affirmed or intent.address or intent.ambiguous_when:
            return False
        if intent.name is I.RESCHEDULE and not (intent.date or intent.slot):
            return True  # "haan bhej do": a yes with a verb, nothing new in it
        slot = steps.get("reattempt", {})
        if intent.date and intent.date.isoformat() != slot.get("date"):
            return False
        if intent.slot and intent.slot != slot.get("slot"):
            return False
        kind = {
            I.RESCHEDULE: "reattempt",
            I.PREPAID: "prepaid",
            I.ADDRESS_UPDATE: "address_update",
        }.get(intent.name)
        return kind in steps

    # -- immediate actions ---------------------------------------------------------------

    async def _opt_out(self) -> Outcome:
        result = await self.execute("opt_out", {})
        self.memory.pending, self.memory.awaiting = [], ""
        # Local suppression is immediate even if the TMS could not confirm.
        outcome = Outcome([self._say("done_opt_out")], State.OPTED_OUT, "opted_out")
        if not result.ok:
            outcome.escalate = "opt_out_not_confirmed_in_tms"
        return outcome

    def _escalate(self, reason: str, reply: str) -> Outcome:
        return Outcome([reply], State.ESCALATED, escalate=reason)

    def _after_rto(self, intent: CustomerIntent) -> Outcome:
        name, brand = intent.name, self.facts.brand
        if name in {I.RESCHEDULE, I.ADDRESS_UPDATE, I.PREPAID}:
            # The parcel is already on its way back; only the desk can reverse that.
            return self._escalate("wants_parcel_after_rto", self._say("handoff"))
        if name is I.DISCOUNT_OR_REFUND:
            reply = self._say("no_promise_returning", brand=brand)
        elif name is I.CONFIRM:
            reply = self._say("after_done")
        else:
            reply = self._say("returning", brand=brand)
            if name is I.OFF_TOPIC:
                reply = f"{self._say('redirect', brand=brand)} {reply}"
            elif name is I.QUESTION:
                free = safe_reply(intent.reply, self.language, self.facts.amount)
                reply = f"{free} {reply}".strip()
        return Outcome([reply], State.RTO_CONFIRMED)

    # -- collecting ----------------------------------------------------------------------

    async def _collect(self, intent: CustomerIntent) -> Outcome:
        memory = self.memory
        changed_when = bool(intent.date or intent.slot)
        if intent.date:
            memory.date = intent.date.isoformat()
        if intent.slot:
            memory.slot = intent.slot

        wanted = [step["type"] for step in memory.pending if step["type"] != "rto"]
        topic = {I.ADDRESS_UPDATE: "address_update", I.PREPAID: "prepaid"}.get(
            intent.name, "reattempt"
        )
        if topic == "reattempt" and memory.topic == "address_update" and intent.address:
            topic = "address_update"
        if topic not in wanted:
            wanted.append(topic)
        # An unfinished address stays open while the customer adds a slot.
        if memory.topic == "address_update" and "address_update" not in wanted:
            if memory.address and "address_update" not in memory.done:
                wanted.insert(0, "address_update")
        if changed_when and "reattempt" not in wanted:
            wanted.append("reattempt")

        if blocked := self._not_allowed(wanted):
            return blocked
        memory.pending, memory.awaiting = [], ""
        steps: list[dict[str, Any]] = []
        if "address_update" in wanted:
            memory.topic = "address_update"
            if problem := await self._address_problem(intent.address):
                return problem
            steps.append(self._address_step())
        if "prepaid" in wanted:
            memory.topic = "prepaid"
            steps.append({"type": "prepaid", "payload": {"mode": "prepaid"}})
        if "reattempt" in wanted:
            memory.topic = "reattempt"
            if problem := self._slot_problem(intent.ambiguous_when):
                if steps and not changed_when:
                    pass  # confirm what is complete; the slot is asked for afterwards
                else:
                    problem.events.append(("validation", {"action": "reattempt", "ok": False}))
                    memory.topic = steps[0]["type"] if steps else "reattempt"
                    return problem
            else:
                steps.append(self._slot_step())
        return self._ask_confirmation(steps)

    def _not_allowed(self, wanted: list[str]) -> Outcome | None:
        """The brand switched this action off. Cash still works without prepaid; the desk
        handles the rest."""
        rules, memory = self.facts.rules, self.memory
        blocked = [action for action in wanted if not rules.allows(action)]
        if not blocked:
            return None
        memory.pending, memory.awaiting, memory.topic = [], "", ""
        events = [("validation", {"action": blocked[0], "ok": False})]
        if blocked == ["prepaid"] and rules.allows("reattempt"):
            memory.awaiting = "date"
            text = self._say("prepaid_off", amount=self.facts.amount)
            question = self._say("ask_day_slot", options=self._options())
            return Outcome([f"{text} {question}"], State.COLLECTING_DETAILS, events=events)
        outcome = self._escalate("not_allowed_for_brand", self._say("handoff"))
        outcome.events = events
        return outcome

    async def _address_problem(self, fields: dict[str, str]) -> Outcome | None:
        memory = self.memory
        memory.address.update({key: value for key, value in fields.items() if value})
        pincode = memory.address.get("pincode", "")
        if pincode and not pincode_format_ok(pincode):
            memory.address.pop("pincode")
            return self._ask("pincode", "pin_invalid", pin=pincode)
        if pincode and pincode != memory.pincode_ok:
            try:
                check = await self.check_pincode(pincode)
            except (TmsUnavailable, TmsRejected):
                return self._escalate("pincode_check_unavailable", self._say("tms_unknown"))
            if not check.get("valid") or not check.get("serviceable"):
                memory.address.pop("pincode")
                key = "pin_unserviceable" if check.get("valid") else "pin_invalid"
                return self._ask("pincode", key, pin=pincode)
            memory.pincode_ok = pincode
        missing = missing_address_parts(memory.address)
        if not missing:
            return None
        if len(missing) == 3:
            return self._ask("line1", "ask_address")
        return self._ask(missing[0], f"ask_{missing[0]}")

    def _address_step(self) -> dict[str, Any]:
        address = self.memory.address
        payload = {
            "line1": address["line1"],
            "landmark": address["landmark"],
            "city": resolve_city(address["pincode"], address.get("city"), self.facts.city),
            "pincode": address["pincode"],
        }
        return {"type": "address_update", "payload": payload}

    def _slot_problem(self, ambiguous: bool = False) -> Outcome | None:
        memory, options = self.memory, self._options()
        if memory.date:
            day = date.fromisoformat(memory.date)
            if problem := check_date(day, memory.slot or None, self.now):
                memory.date = ""
                if problem == "slot_over":
                    memory.slot = ""
                return self._ask("date", f"bad_{problem}", day=self._day(day), options=options)
        if memory.date and memory.slot:
            return None
        if memory.date and not ambiguous:
            return self._ask("slot", "ask_slot", day=self._day(date.fromisoformat(memory.date)))
        if memory.slot and not ambiguous:
            slot = slot_name(memory.slot, self.language)
            return self._ask("date", "ask_day", slot=slot, options=options)
        return self._ask("date", "ask_day_slot", options=options)

    def _slot_step(self) -> dict[str, Any]:
        payload = {
            "date": self.memory.date,
            "slot": self.memory.slot,
            "note": "Confirmed by customer on chat",
        }
        return {"type": "reattempt", "payload": payload}

    # -- confirmation ----------------------------------------------------------------------

    def _ask_rto(self, reason: str) -> Outcome:
        if blocked := self._not_allowed(["rto"]):
            return blocked
        memory = self.memory
        memory.topic, memory.refusal_reason, memory.awaiting = "rto", reason, ""
        text = {
            "not_ordered": "Customer says they did not order this",
            "not_wanted": "Customer no longer wants this order",
        }[reason]
        memory.pending = [{"type": "rto", "payload": {"reason": text}}]
        key = "confirm_rto_not_ordered" if reason == "not_ordered" else "confirm_rto"
        return Outcome([self._say(key, brand=self.facts.brand)], State.AWAITING_CONFIRMATION)

    def _ask_confirmation(self, steps: list[dict[str, Any]]) -> Outcome:
        self.memory.pending = steps
        parts = []
        for step in steps:
            values = dict(step["payload"])
            if step["type"] == "reattempt":
                values = self._when_values(values)
            parts.append(self._say(f"what_{step['type']}", amount=self.facts.amount, **values))
        reply = self._say("confirm_one", what="; ".join(parts))
        events = [("validation", {"action": step["type"], "ok": True}) for step in steps]
        return Outcome([reply], State.AWAITING_CONFIRMATION, events=events)

    async def _confirmed(self) -> Outcome:
        memory = self.memory
        if memory.pending:
            return await self._run_pending()
        if memory.awaiting or not memory.done:
            # A plain "yes" to an open question: move the conversation forward.
            cash_problem = self.facts.reason == "COD_NOT_READY" and not memory.topic
            if cash_problem and not memory.awaiting and self.facts.rules.allows("prepaid"):
                return self._ask_confirmation([{"type": "prepaid", "payload": {"mode": "prepaid"}}])
            if self.facts.reason == "CUSTOMER_REFUSED" and not memory.topic:
                # The opener asked "receive it or send it back?", so "yes" settles nothing.
                return Outcome([self._help()], State.COLLECTING_DETAILS)
            if self.facts.reason == "ADDRESS_ISSUE" and "address_update" not in memory.done:
                return self._ask("line1", "ask_address")
            return self._ask("date", "ask_day_slot", options=self._options())
        return Outcome([self._say("after_done")], State.RESOLVED)

    async def _denied(self) -> Outcome:
        memory = self.memory
        if memory.pending:
            types = [step["type"] for step in memory.pending]
            memory.pending, memory.awaiting = [], ""
            if "reattempt" in types:
                memory.date = memory.slot = ""
            if "address_update" in types:
                memory.topic = "address_update"
            simple = types in (["rto"], ["prepaid"])
            reply = self._help() if simple else self._say("ask_change")
            return Outcome([reply], State.COLLECTING_DETAILS)
        if memory.done:
            memory.awaiting = ""
            return Outcome([self._say("after_done")], State.RESOLVED)
        if not memory.topic:
            # "No" to "shall we deliver again?" may mean a refusal, so confirm it explicitly.
            if self.facts.reason in {"CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED"}:
                return self._ask_rto("not_wanted")
        memory.awaiting = ""
        return Outcome([self._help()], State.COLLECTING_DETAILS)

    async def _run_pending(self) -> Outcome:
        memory, replies = self.memory, []
        # Settings may have changed since the question was asked.
        if blocked := self._not_allowed([step["type"] for step in memory.pending]):
            return blocked
        steps, memory.pending = memory.pending, []
        for index, step in enumerate(steps):
            kind = step["type"]
            if kind == "reattempt":
                # Time has passed since the question; the date must still be bookable.
                if problem := self._slot_problem():
                    problem.replies = replies + problem.replies
                    return problem
            result = await self.execute(kind, step["payload"])
            if not result.ok:
                return self._write_failed(kind, result, replies, steps[index:])
            memory.done.append(kind)
            replies.append(self._done_text(kind, step["payload"], result))
        kinds = [step["type"] for step in steps]
        memory.awaiting = ""
        if kinds == ["rto"]:
            return Outcome(replies, State.RTO_CONFIRMED, "rto")
        memory.topic = ""
        if "reattempt" not in memory.done and self.facts.rules.allows("reattempt"):
            replies.append(self._say("offer_slot", options=self._options()))
            memory.awaiting = "date"
        elif closing := sign_off(self.facts.rules.tone, self.language):
            replies.append(closing)
        return Outcome(["\n\n".join(replies)], State.RESOLVED, kinds[-1])

    def _done_text(self, kind: str, payload: dict[str, Any], result: WriteResult) -> str:
        if kind == "reattempt":
            return self._say("done_reattempt", **self._when_values(payload))
        if kind == "prepaid":
            link = (result.shipment or {}).get("payment_link", "")
            return self._say("done_prepaid", amount=self.facts.amount, link=link)
        return self._say(f"done_{kind}", brand=self.facts.brand)

    def _write_failed(
        self, kind: str, result: WriteResult, replies: list[str], left: list[dict[str, Any]]
    ) -> Outcome:
        memory = self.memory
        if result.code == "OPTED_OUT":
            return Outcome([], State.OPTED_OUT, "opted_out")
        if kind == "reattempt" and result.code in {"SUNDAY", "BAD_DATE", "BAD_SLOT"}:
            memory.date = ""
            ask = self._ask("date", "ask_day_slot", options=self._options())
            ask.replies = replies + ask.replies
            return ask
        if kind == "address_update" and result.code in {"BAD_PINCODE", "NOT_SERVICEABLE"}:
            pin = memory.address.pop("pincode", "")
            memory.pincode_ok, memory.topic = "", "address_update"
            ask = self._ask("pincode", "pin_unserviceable", pin=pin)
            ask.replies = replies + ask.replies
            return ask
        # Keep the request so another "yes" retries it with the same idempotency key.
        memory.pending = left
        text = "\n\n".join([*replies, self._say("tms_unknown")])
        return self._escalate(f"tms_{kind}_{result.status}", text)

    # -- everything else -------------------------------------------------------------------

    def _small_talk(self, intent: CustomerIntent) -> Outcome:
        memory = self.memory
        if intent.name is I.UNCLEAR:
            memory.misses += 1
            if memory.misses >= MAX_MISSES:
                memory.misses = 0
                return self._escalate("not_understood", self._say("handoff"))
        free = safe_reply(intent.reply, self.language, self.facts.amount)
        if intent.name is I.UNCLEAR or not free:
            keys = {I.OFF_TOPIC: "redirect", I.QUESTION: "question_for_team"}
            key = keys.get(intent.name, "unclear")
            free = self._say(key, brand=self.facts.brand)
        nudge, state = self._current_question()
        return Outcome([f"{free} {nudge}"], state)

    def _current_question(self) -> tuple[str, State]:
        memory = self.memory
        if memory.pending:
            if memory.pending[0]["type"] == "rto":
                return self._ask_rto(memory.refusal_reason).replies[0], State.AWAITING_CONFIRMATION
            asked = self._ask_confirmation(memory.pending)
            return asked.replies[0], State.AWAITING_CONFIRMATION
        if memory.awaiting in {"line1", "landmark", "pincode"}:
            return self._say(f"ask_{memory.awaiting}"), State.COLLECTING_DETAILS
        if memory.awaiting in {"date", "slot"}:
            return self._say("ask_day_slot", options=self._options()), State.COLLECTING_DETAILS
        if memory.done:
            return self._say("after_done"), State.RESOLVED
        if self.facts.reason == "ADDRESS_ISSUE":
            return self._say("ask_address"), State.COLLECTING_DETAILS
        if self.facts.reason in {"COD_NOT_READY", "CUSTOMER_REFUSED"}:
            return self._help(), State.COLLECTING_DETAILS
        return self._say("ask_day_slot", options=self._options()), State.COLLECTING_DETAILS

    # -- helpers ---------------------------------------------------------------------------

    def _ask(self, awaiting: str, key: str, **values: object) -> Outcome:
        self.memory.awaiting = awaiting
        return Outcome([self._say(key, **values)], State.COLLECTING_DETAILS)

    def _say(self, key: str, **values: object) -> str:
        return say(key, self.language, **values)

    def _help(self) -> str:
        return help_text(self.facts.rules.actions, self.language)

    def current_question(self) -> str:
        return self._current_question()[0]

    def _day(self, day: date) -> str:
        return day_name(day, self.language)

    def _options(self) -> str:
        return ", ".join(self._day(day) for day in allowed_dates(self.now))

    def _when_values(self, payload: dict[str, Any]) -> dict[str, str]:
        day = self._day(date.fromisoformat(payload["date"]))
        return {"day": day, "slot": slot_name(payload["slot"], self.language)}
