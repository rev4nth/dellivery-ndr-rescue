"""In-memory TMS that mirrors behaviour observed on the sandbox on 25 Dec 2026."""

import json
from copy import deepcopy
from datetime import date

import httpx

from app.integrations.tms import TmsClient, TmsClientConfig


def make_ndr(index: int = 0, **overrides) -> dict:
    ndr = {
        "ndr_id": f"NDRT{index:05d}",
        "awb": f"DLVT{index:06d}",
        "brand": "Plum",
        "reason_code": "CUSTOMER_NOT_REACHABLE",
        "courier_remark": "Phone switched off, no answer at door",
        "attempt_no": 1,
        "attempted_at": "2026-12-21T22:13:45.686Z",
        "payment_mode": "COD",
        "cod_amount": 749,
        "customer": {"name": "Sneha Yadav", "phone": "9215336851", "preferred_language": "en"},
        "address": {"line1": "332, Gandhi Nagar", "city": "Mumbai", "pincode": "400013"},
        "items": [{"sku": "SKU1", "name": "Kurta", "qty": 1}],
    }
    ndr.update(overrides)
    return ndr


class FakeTms:
    def __init__(self, ndrs: list[dict] | None = None) -> None:
        self.ndrs = ndrs or [make_ndr()]
        self.shipments = {
            n["awb"]: {
                "awb": n["awb"],
                "status": "NDR",
                "payment_mode": "COD",
                "address": deepcopy(n["address"]),
                "next_attempt": None,
                "opted_out": False,
                "timeline": [],
            }
            for n in self.ndrs
        }
        self.replays: dict[str, dict] = {}
        self.requests: list[tuple[str, str]] = []
        self.write_keys: list[str] = []
        self.faults: list[str] = []  # consumed by writes: "500", "lost", "429", "lost_timeout"
        self.read_faults: list[str] = []

    def client(self, shared: bool = False) -> TmsClient:
        async def no_sleep(_: float) -> None:
            return None

        config = TmsClientConfig(
            "https://tms.test", "secret-key", max_requests_per_minute=10_000, shared=shared
        )
        return TmsClient(config, transport=httpx.MockTransport(self.handle), sleep=no_sleep)

    def events(self, awb: str) -> list[str]:
        return [event for event, _ in self.shipments[awb]["timeline"]]

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append((request.method, path))
        if request.headers.get("Authorization") != "Bearer secret-key":
            return _error(401, "UNAUTHORIZED")
        if request.method == "GET":
            return self._read(path, request)
        fault = self.faults.pop(0) if self.faults else ""
        if fault == "500":
            return _error(500, "INTERNAL")
        if fault == "429":
            return httpx.Response(429, headers={"Retry-After": "1"}, json={"error": {}})
        response = self._write(path, request)
        if fault == "lost":
            return _error(500, "INTERNAL")
        if fault == "lost_timeout":
            raise httpx.ReadTimeout("lost", request=request)
        return response

    def _read(self, path: str, request: httpx.Request) -> httpx.Response:
        if self.read_faults:
            self.read_faults.pop(0)
            return _error(500, "INTERNAL")
        if path == "/v1/ndr":
            awb = request.url.params.get("awb")
            if awb:
                rows = [n for n in self.ndrs if n["awb"] == awb]
                return httpx.Response(200, json={"data": rows, "next_page": None})
            page = int(request.url.params["page"])
            size = int(request.url.params["per_page"])
            rows = self.ndrs[(page - 1) * size : page * size]
            more = page * size < len(self.ndrs)
            return httpx.Response(200, json={"data": rows, "next_page": page + 1 if more else None})
        if path.startswith("/v1/pincodes/"):
            pin = path.rsplit("/", 1)[1]
            served = len(pin) == 6 and pin not in {"999999", "411001"}
            body = {"pincode": pin, "valid": len(pin) == 6, "serviceable": served}
            return httpx.Response(200, json=body)
        shipment = self.shipments.get(path.rsplit("/", 1)[1])
        return httpx.Response(200, json=shipment) if shipment else _error(404, "NOT_FOUND")

    def _write(self, path: str, request: httpx.Request) -> httpx.Response:
        _, _, _, awb, operation = path.split("/")
        key = request.headers["Idempotency-Key"]
        self.write_keys.append(key)
        if key in self.replays:
            return httpx.Response(200, json=self.replays[key])
        body = json.loads(request.content or b"{}")
        shipment = self.shipments[awb]
        if shipment["opted_out"] and operation != "opt-out":
            return _error(409, "OPTED_OUT")
        if operation == "reattempt":
            if date.fromisoformat(body["date"]).weekday() == 6:
                return _error(422, "SUNDAY")
            shipment["status"] = "REATTEMPT_SCHEDULED"
            shipment["next_attempt"] = {"date": body["date"], "slot": body["slot"]}
            shipment["timeline"].append(("REATTEMPT_SCHEDULED", body["date"]))
        elif operation == "address":
            if len(body["pincode"]) != 6:
                return _error(422, "BAD_PINCODE")
            shipment["address"] = body
            shipment["timeline"].append(("ADDRESS_UPDATED", ""))
        elif operation == "payment-mode":
            shipment["payment_mode"] = "PREPAID_PENDING"
            shipment["payment_link"] = f"https://pay.dellivery.example/{awb}"
            shipment["timeline"].append(("PAYMENT_LINK_SENT", ""))
        elif operation == "rto":
            shipment["status"] = "RTO_CONFIRMED"
            shipment["next_attempt"] = None
            shipment["timeline"].append(("RTO_CONFIRMED", body["reason"]))
        elif operation == "opt-out":
            shipment["opted_out"] = True
            shipment["timeline"].append(("CUSTOMER_OPTED_OUT", ""))
        self.replays[key] = deepcopy(shipment)
        return httpx.Response(200, json=self.replays[key])


def _error(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": code}})
