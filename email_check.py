"""Lightweight email address checks for sign-up style input validation.

This is a deliberately simple rule set, not a full RFC 5322 parser. An
address is accepted when it:

* contains exactly one ``@``,
* has a non-empty local part,
* has a domain whose dot-separated labels are all non-empty (so the
  domain contains a dot and does not start or end with one), and
* contains no whitespace anywhere.

Example:
    >>> is_valid_email('first.last@mail.co.in')
    True
    >>> get_domain('A@Gmail.COM')
    'gmail.com'
"""


def is_valid_email(text):
    """Return ``True`` if *text* looks like a valid email address.

    Non-string input and the empty string return ``False``.

    >>> is_valid_email('user@example.com')
    True
    >>> is_valid_email('user@example')
    False
    """
    if not isinstance(text, str) or not text:
        return False
    if not text.isascii() or any(char.isspace() for char in text):
        return False
    if text.count("@") != 1:
        return False
    local, domain = text.split("@")
    if not local:
        return False
    labels = domain.split(".")
    if len(labels) < 2:
        return False
    return all(labels)


def get_domain(email):
    """Return the lowercase domain part of a valid *email* address.

    Raises :exc:`ValueError` if *email* is not a valid address.

    >>> get_domain('A@Gmail.COM')
    'gmail.com'
    """
    if not is_valid_email(email):
        raise ValueError("invalid email address")
    return email.split("@")[1].lower()
