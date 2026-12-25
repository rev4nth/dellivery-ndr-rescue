from app.utils.pii import mask_phone


def test_mask_phone_keeps_last_four_digits() -> None:
    assert mask_phone("9167021521") == "******1521"
