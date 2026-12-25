"""Nothing that identifies a customer may reach the model or the logs."""

import json
import logging
import string
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.agent.nlu.redact import redact
from app.core.config import Settings
from app.core.database import build_engine
from app.integrations.tms import TmsUnavailable
from tests.support.fake_tms import FakeTms

EVENTS = [
    json.loads(line)
    for line in (Path(__file__).parents[3] / "reference/ndr_events.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
]


@pytest.mark.parametrize(
    ("message", "secrets"),
    [
        ("send to B-404 Prestige Towers Whitefield", ["404", "Prestige", "Towers", "Whitefield"]),
        ("deliver at Prestige Shantiniketan", ["Prestige", "Shantiniketan"]),
        ("I am Ramesh Kumar, call my wife Sunita", ["Ramesh", "Kumar", "Sunita"]),
        ("ab hum Andheri mein rehte hain", ["Andheri"]),
        ("my number is nine eight seven six five four", ["nine eight"]),
        ("mail me at ramesh.k@example.com", ["ramesh", "example"]),
        ("call 98765 43210 or +91-9876543210", ["98765", "43210"]),
        ("मैं अंधेरी में रहता हूँ", ["अंधेरी"]),
        ("நான் சென்னையில் இருக்கிறேன்", ["சென்னை"]),
    ],
)
def test_places_names_and_numbers_are_masked(message, secrets) -> None:
    safe = redact(message)
    assert not [secret for secret in secrets if secret in safe], safe


def tokens(line: str) -> set[str]:
    return {word.strip(string.punctuation).lower() for word in line.split()}


def test_no_street_from_the_official_events_survives() -> None:
    everyday = {"new", "main", "road", "house", "flat", "no", "near", "the", "park", "lake", "line"}
    for event in EVENTS:
        line = event["address"]["line1"]
        safe = tokens(redact(f"send to {line}"))
        assert not (tokens(line) - everyday - {""}) & safe, (line, safe)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("kal shaam ko bhej do", "kal shaam ko bhej do"),
        ("tommorow evning plz", "tomorow evening plz"),
        ("Can I pay online instead of cash?", "Can I pay online instead of cash?"),
        ("5pm ke baad aana", "5pm ke baad aana"),
        ("कल शाम को भेज दीजिए", "कल शाम को भेज दीजिए"),
    ],
)
def test_everyday_messages_stay_readable(message, expected) -> None:
    assert redact(message) == expected


def test_database_errors_hide_bound_values(monkeypatch) -> None:
    engine = build_engine(Settings(database_url="postgresql://u:p@127.0.0.1:1/x", _env_file=None))
    assert engine.hide_parameters is True
    lite = create_engine("sqlite://", hide_parameters=engine.hide_parameters)
    with pytest.raises(SQLAlchemyError) as caught, lite.connect() as connection:
        connection.execute(text("insert into missing values (:phone)"), {"phone": "9876543210"})
    assert "9876543210" not in str(caught.value)


async def test_pincodes_are_not_logged(caplog) -> None:
    fake = FakeTms()
    fake.read_faults = ["500"] * 9
    with caplog.at_level(logging.INFO), pytest.raises(TmsUnavailable):
        await fake.client().check_pincode("411021")
    # The HTTP library logs whole URLs; configure_logging() silences it in the real process.
    ours = [record.getMessage() for record in caplog.records if record.name.startswith("app.")]
    assert ours and not [line for line in ours if "411021" in line]
