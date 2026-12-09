import pytest

from email_check import get_domain, is_valid_email


@pytest.mark.parametrize(
    "text",
    [
        "user@example.com",
        "first.last@mail.co.in",
    ],
    ids=["simple", "dotted-local-and-multi-label-domain"],
)
def test_is_valid_email_accepts(text):
    assert is_valid_email(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",  # empty string
        "userexample.com",  # no @
        "user@@example.com",  # two @ (adjacent)
        "a@b@example.com",  # two @ (separated)
        "user@example",  # no dot in the domain
        "user@",  # empty domain
        "@example.com",  # empty local part
        "user @example.com",  # space in local part
        "user@ example.com",  # space in domain
        "user@example.com ",  # trailing space
        " user@example.com",  # leading space
        "user\t@example.com",  # tab counts as whitespace
        "user@.com",  # domain starts with a dot
        "user@example.",  # domain ends with a dot
        "user@exa..mple.com",  # empty label
        "user@exa\u200bmple.com",  # zero-width space, not ASCII
        "us\u00e9r@example.com",  # non-ASCII letter
    ],
    ids=[
        "empty",
        "no-at",
        "two-at-adjacent",
        "two-at-separated",
        "no-dot-domain",
        "empty-domain",
        "empty-local",
        "space-in-local",
        "space-in-domain",
        "trailing-space",
        "leading-space",
        "tab",
        "domain-leading-dot",
        "domain-trailing-dot",
        "empty-label",
        "zero-width-space",
        "non-ascii",
    ],
)
def test_is_valid_email_rejects(text):
    assert is_valid_email(text) is False


@pytest.mark.parametrize("value", [None, 42, b"user@example.com"])
def test_is_valid_email_rejects_non_string(value):
    assert is_valid_email(value) is False


def test_get_domain_lowercases():
    assert get_domain("A@Gmail.COM") == "gmail.com"


def test_get_domain_returns_part_after_at():
    assert get_domain("first.last@mail.co.in") == "mail.co.in"


@pytest.mark.parametrize(
    "email",
    [
        "",
        "userexample.com",
        "user@@example.com",
        "user@example",
        "user @example.com",
    ],
    ids=["empty", "no-at", "two-at", "no-dot-domain", "space"],
)
def test_get_domain_raises_for_invalid(email):
    with pytest.raises(ValueError):
        get_domain(email)


def test_get_domain_raises_for_non_string():
    with pytest.raises(ValueError):
        get_domain(None)
