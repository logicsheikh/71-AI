from dataset.processors.pii import (
    REDACTED_EMAIL,
    REDACTED_PHONE,
    redact_pii,
)


def test_redact_email():
    text, counts = redact_pii("Contact us at hello.world+tag@example.com for details.")
    assert "hello.world+tag@example.com" not in text
    assert REDACTED_EMAIL in text
    assert counts == {"email": 1, "phone": 0}


def test_redact_bangladeshi_phone_numbers():
    for number in ("01712345678", "+8801712345678", "880-1712-345678", "+880 1812 345678"):
        text, counts = redact_pii(f"Call {number} now")
        assert REDACTED_PHONE in text
        assert number not in text
        assert counts["phone"] == 1, number


def test_non_phone_numbers_are_untouched():
    text = "Order 12345678 and year 2026 remain."
    redacted, counts = redact_pii(text)
    assert redacted == text
    assert counts == {"email": 0, "phone": 0}


def test_multiple_redactions_counted():
    text, counts = redact_pii("a@b.co and c@d.org call 01712345678")
    assert text.count(REDACTED_EMAIL) == 2
    assert text.count(REDACTED_PHONE) == 1
    assert counts == {"email": 2, "phone": 1}
