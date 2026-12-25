def mask_phone(phone: str) -> str:
    digits = "".join(character for character in phone if character.isdigit())
    if len(digits) < 4:
        return "****"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def mask_name(name: str) -> str:
    """ "Sneha Yadav" becomes "Sneha Y." so the desk can greet without seeing the full name."""
    first, *rest = name.split() or ["Customer"]
    return f"{first} {rest[-1][0]}." if rest else first
