from app.models import Base


def test_foundation_tables_are_registered() -> None:
    expected = {
        "customers",
        "shipments",
        "ndr_cases",
        "conversations",
        "messages",
        "actions",
        "timeline_events",
        "background_jobs",
        "opt_outs",
        "takeovers",
    }
    assert expected.issubset(set(Base.metadata.tables))
