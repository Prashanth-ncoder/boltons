"""Shopping cart totals: subtotal, then discount, then tax.

All functions are pure and use only the standard library.
"""

import math


def _check_percent(name, percent):
    # `not 0 <= x <= 100` also rejects NaN.
    if not 0 <= percent <= 100:
        raise ValueError(f"{name} must be between 0 and 100, got {percent!r}")


def _check_number(name, value):
    # bool is an int subclass: reject it so True does not count as 1.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    if value < 0:
        raise ValueError(f"{name} must not be negative, got {value!r}")


def _check_items(items):
    for item in items:
        _check_number("price", item["price"])
        _check_number("qty", item["qty"])


def cart_subtotal(items):
    """Return the sum of ``price * qty`` over ``items``.

    ``items`` is a list of ``{"price": float, "qty": int}``. An empty
    list returns ``0.0``. A negative price or qty raises ``ValueError``.
    """
    _check_items(items)
    return sum((item["price"] * item["qty"] for item in items), 0.0)


def apply_discount(amount, percent):
    """Return ``amount`` reduced by ``percent`` per cent.

    ``percent`` must be between 0 and 100 inclusive, otherwise
    ``ValueError`` is raised.
    """
    _check_percent("percent", percent)
    return amount * (100 - percent) / 100


def cart_total(items, discount_percent=0, tax_percent=18):
    """Return the cart total: subtotal, then discount, then tax.

    The discount and the tax are percentages between 0 and 100. The
    result is rounded to 2 decimals. An empty cart returns ``0.0``.
    Negative prices or quantities, and percentages outside 0-100, raise
    ``ValueError``.
    """
    _check_percent("discount_percent", discount_percent)
    _check_percent("tax_percent", tax_percent)
    subtotal = cart_subtotal(items)
    discounted = apply_discount(subtotal, discount_percent)
    total = discounted * (100 + tax_percent) / 100
    return round(total, 2)
