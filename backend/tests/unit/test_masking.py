"""Personal data in any script stays here. Ordinary Hindi and Tamil stays readable."""

import json
import logging
from pathlib import Path

import httpx
import pytest

from app.agent.intent.reader import ReadContext, read_message
from app.agent.llm.gemini import GeminiProvider
from app.agent.llm.groq import GroqProvider
from app.agent.llm.router import LlmRouter, Route
from app.agent.nlu.redact import redact
from app.services.conversations import handle_customer_message
from tests.unit.test_agent import freeze, start  # noqa: F401 - fixtures

ROOT = Path(__file__).parents[3]

# None of these names is known to us: the customer writes them in the chat.
HINDI_NAMES = """राहुल वर्मा सुनीता देशपांडे आशा किरण विजय लक्ष्मी मोहन गीता अर्जुन पूजा दीपक ज्योति राज
    खुशी अमन शर्मा पटेल सिंह कुमार प्रिया अनिल फ़ातिमा ज़ाकिर मनोज करण वरुण सोना माया शांति कमल""".split()
TAMIL_NAMES = """ராகுல் வர்மா மாலதி செல்வம் அன்பு முருகன் லட்சுமி கார்த்திக் பிரியா மணி கண்ணன் சரவணன்
    மீனா குமார் ராஜா வருண் அனு நிலா கவிதா சுரேஷ் பாத்திமா அருண் தமிழ்ச்செல்வி நல்லதம்பி""".split()
OTHER_NAMES = [
    "రాజు",
    "রহিম",
    "ਗੁਰਪ੍ਰੀਤ",
    "ಮಂಜುನಾಥ್",
    "Иван",
    "محمد",
    "José",
    "Zoë",
    "小明",
    "Ｒａｈｕｌ",
]
SENTENCES = {
    "hi": ["मेरा नाम {} है, आप कौन हैं", "{} से बात कर लीजिए", "मैं {} बोल रहा हूँ", "{} घर पर है"],
    "ta": [
        "என் பெயர் {}, நீங்கள் யார்",
        "{} கிட்ட பேசுங்க",
        "நான் {} பேசுறேன்",
        "{} வீட்டில் இருக்கார்",
    ],
    "en": ["my name is {}, who are you", "please call {} at home", "{} will take the parcel"],
}


@pytest.mark.parametrize("name", HINDI_NAMES)
def test_hindi_names_are_masked(name) -> None:
    for sentence in SENTENCES["hi"]:
        assert name not in redact(sentence.format(name)), sentence


@pytest.mark.parametrize("name", TAMIL_NAMES)
def test_tamil_names_are_masked(name) -> None:
    for sentence in SENTENCES["ta"]:
        assert name not in redact(sentence.format(name)), sentence


@pytest.mark.parametrize("name", OTHER_NAMES)
def test_names_in_any_other_script_are_masked(name) -> None:
    for sentence in SENTENCES["en"]:
        safe = redact(sentence.format(name))
        assert name not in safe and "Rahul" not in safe, safe


@pytest.mark.parametrize("name", ["Happy Singh", "Rose Mary", "Sunny", "Rahul Verma"])
def test_names_that_are_also_words(name) -> None:
    for sentence in ("my name is {}", "mera naam {} hai", "मेरा नाम {} है"):
        assert name.split()[0] not in redact(sentence.format(name))


@pytest.mark.parametrize(
    ("message", "secret"),
    [
        ("मेरा नंबर ९८७६५४३२१० है", "९८७६५"),
        ("என் நம்பர் ௯௮௭௬௫௪௩௨௧௦", "௯௮௭"),
        ("call 98765.43210", "98765"),
        ("call (98765) 432-10", "98765"),
        ("call 98765\u200b43210", "98765"),
        ("call ９８７６５４３２１０", "９８７"),
        ("नौ आठ सात छह पाँच चार तीन", "आठ सात"),
        ("ஒன்பது எட்டு ஏழு ஆறு ஐந்து", "எட்டு ஏழு"),
        ("मेल राहुल@example.com पर", "example"),
        ("मैं कोरमंगला में रहता हूँ", "कोरमंगला"),
        ("நான் வேளச்சேரியில இருக்கேன்", "வேளச்சேரி"),
        ("शास्त्री नगर वाले घर पर", "शास्त्री"),
        ("பிள்ளையார் கோவில் பக்கத்துல", "பிள்ளையார்"),
    ],
)
def test_numbers_mails_and_places_are_masked(message, secret) -> None:
    safe = redact(message)
    assert secret not in safe and "98765" not in safe, safe


@pytest.mark.parametrize(
    "message",
    [
        "कल शाम को घर पर रहूँगा, तब भेजिए",
        "मेरे पास अभी पैसे नहीं हैं, क्या फोन से पेमेंट कर सकता हूँ?",
        "क्या मैं पार्सल खोलकर देख सकता हूँ",
        "डिलीवरी वाला कब आएगा और कितने पैसे देने हैं",
        "मुझे यह ऑर्डर नहीं चाहिए, वापस ले जाइए",
        "आप लोग कौन हैं और कहाँ से बोल रहे हैं",
        "10 बजे के बाद आइए",
        "நாளை காலை 10 மணிக்கு வாங்க",
        "எவ்வளவு பணம் கொடுக்கணும்",
        "பார்சலை திறந்து பார்க்கலாமா",
        "நீங்கள் யார், எங்கிருந்து பேசுறீங்க",
        "எனக்கு இந்த ஆர்டர் வேண்டாம், திருப்பி அனுப்புங்க",
        "இப்போ வீட்டில் யாரும் இல்லை, அப்புறம் வாங்க",
    ],
)
def test_ordinary_messages_are_untouched(message) -> None:
    assert redact(message) == message


def test_real_messages_stay_readable() -> None:
    """Hindi and Tamil messages of the official pack and of the independent cases."""
    lines = (ROOT / "reference/sample_conversations.jsonl").read_text(encoding="utf-8")
    texts = [t for line in lines.splitlines() for t in json.loads(line)["customer_turns"]]
    cases = json.loads(
        (ROOT / "evaluation/independent/test_cases.json").read_text(encoding="utf-8")
    )["cases"]
    texts += [t for case in cases for t in case["turns"]]
    indic = {t for t in texts if any("\u0900" <= c <= "\u0bff" for c in t)}
    # Messages with an address are masked on purpose and never need the model.
    plain = [t for t in indic if not any(c.isdigit() for c in t)]
    touched = [(t, redact(t)) for t in plain if "[X]" in redact(t)]
    assert len(plain) > 50 and len(touched) <= len(plain) * 0.03, touched


def capture(sent: list[str]) -> LlmRouter:
    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.dumps(json.loads(request.content), ensure_ascii=False))
        return httpx.Response(503)

    transport = httpx.MockTransport(answer)
    gemini, groq = GeminiProvider("k", transport), GroqProvider("k", transport)
    return LlmRouter([Route(gemini, "g"), Route(groq, "q")], 5)


@pytest.mark.parametrize(
    ("text", "secrets"),
    [
        ("என் பெயர் ராகுல் வர்மா, 98765 43210, நீங்கள் யார்", ["ராகுல்", "வர்மா", "98765"]),
        ("मैं सुनीता बोल रही हूँ, आप कौन हैं", ["सुनीता"]),
        ("I am Rahul Verma rahul@mail.com, who are you", ["Rahul", "Verma", "mail.com"]),
        ("my friend José at Koramangala, who are you", ["José", "Koramangala"]),
    ],
)
async def test_both_providers_get_only_masked_text(text, secrets) -> None:
    sent: list[str] = []
    await read_message(capture(sent), text, ReadContext())
    assert len(sent) == 2 and "x-goog" not in "".join(sent)
    for body in sent:
        assert "CUSTOMER MESSAGE" in body
        assert not [secret for secret in secrets if secret in body]


async def test_a_whole_chat_leaves_nothing_in_requests_or_logs(start, caplog) -> None:  # noqa: F811
    """The history is sent as well, so an earlier name must not travel with a later message."""
    chat, sent = await start(language="ta"), []
    with caplog.at_level(logging.DEBUG):
        for text in (
            "என் பெயர் ராகுல் வர்மா, 98765 43210, நீங்கள் யார்",
            "मैं सुनीता देशपांडे बोल रही हूँ, आप कौन हैं",
            "who are you people exactly",
        ):
            await handle_customer_message(chat.id, text, chat.client, capture(sent))
    ours = " ".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))
    assert len(sent) >= 4 and "RECENT CHAT" in sent[-1]
    for secret in ("ராகுல்", "வர்மா", "सुनीता", "देशपांडे", "98765", "Sneha", "Yadav", "Gandhi"):
        assert not [body for body in sent if secret in body], secret
        assert secret not in ours
