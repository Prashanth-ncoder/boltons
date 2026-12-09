from pytest import raises

from cart import apply_discount, cart_subtotal, cart_total


def test_subtotal_sums_price_times_qty():
    """AC-1: subtotal is the sum of price * qty"""
    items = [{"price": 2.50, "qty": 4}, {"price": 1.00, "qty": 1}]
    assert cart_subtotal(items) == 11.0


def test_subtotal_empty_cart_is_zero():
    """AC-4 support: an empty cart has a zero subtotal"""
    assert cart_subtotal([]) == 0


def test_subtotal_zero_price_or_qty_allowed():
    """zero is not negative: the line contributes 0"""
    items = [{"price": 0, "qty": 5}, {"price": 3.0, "qty": 0}]
    assert cart_subtotal(items) == 0


def test_apply_discount_examples():
    """AC-2: apply_discount reduces the amount by the percentage"""
    assert apply_discount(200.0, 25) == 150.0
    assert apply_discount(80.0, 0) == 80.0


def test_apply_discount_percent_boundaries():
    """AC-2: 0 and 100 are allowed"""
    assert apply_discount(50.0, 0) == 50.0
    assert apply_discount(50.0, 100) == 0.0


def test_apply_discount_rejects_out_of_range_percent():
    """AC-2: percent outside 0-100 raises ValueError"""
    for percent in (-1, -0.01, 100.01, 101):
        with raises(ValueError):
            apply_discount(10.0, percent)


def test_apply_discount_rejects_nan_percent():
    """AC-2: a NaN percent is not a number in 0-100"""
    with raises(ValueError):
        apply_discount(10.0, float("nan"))


def test_total_subtotal_discount_then_tax():
    """AC-3: subtotal 20.00, discount 10% gives 18.00, tax 18% gives 21.24"""
    items = [{"price": 10.0, "qty": 2}]
    assert cart_total(items, discount_percent=10, tax_percent=18) == 21.24


def test_total_default_tax_is_18_percent():
    """AC-3: tax_percent defaults to 18 and no discount is applied by default"""
    items = [{"price": 100.0, "qty": 1}]
    assert cart_total(items) == 118.0


def test_total_applies_discount_then_tax():
    """AC-3: the discount reduces the subtotal before tax is added"""
    items = [{"price": 100.0, "qty": 1}]
    assert cart_total(items, discount_percent=50, tax_percent=18) == 59.0
    assert cart_total(items, discount_percent=10, tax_percent=0) == 90.0


def test_total_rounds_to_two_decimals():
    """AC-3: the result is rounded to 2 decimals"""
    items = [{"price": 0.333, "qty": 3}]
    assert cart_total(items, discount_percent=0, tax_percent=0) == 1.0


def test_non_finite_price_or_qty_rejected():
    """AC-5: NaN and infinity are not valid prices or quantities"""
    for bad in (float("nan"), float("inf")):
        with raises(ValueError):
            cart_subtotal([{"price": bad, "qty": 1}])
        with raises(ValueError):
            cart_total([{"price": 1.0, "qty": bad}])


def test_bool_price_or_qty_rejected():
    """AC-5: True is not a number for a price or qty"""
    with raises(TypeError):
        cart_subtotal([{"price": True, "qty": 3}])
    with raises(TypeError):
        cart_subtotal([{"price": 3.0, "qty": True}])


def test_total_empty_cart_is_zero():
    """AC-4: an empty cart returns 0.00"""
    assert cart_total([]) == 0.00


def test_total_negative_price_raises():
    """AC-5: a negative price raises ValueError from cart_total"""
    with raises(ValueError):
        cart_total([{"price": -1.0, "qty": 1}])


def test_total_negative_qty_raises():
    """AC-5: a negative qty raises ValueError from cart_total"""
    with raises(ValueError):
        cart_total([{"price": 1.0, "qty": -1}])


def test_subtotal_negative_price_raises():
    """AC-5: a negative price raises ValueError from cart_subtotal"""
    with raises(ValueError):
        cart_subtotal([{"price": -0.5, "qty": 2}])


def test_subtotal_negative_qty_raises():
    """AC-5: a negative qty raises ValueError from cart_subtotal"""
    with raises(ValueError):
        cart_subtotal([{"price": 0.5, "qty": -2}])


def test_total_discount_percent_boundaries():
    """AC-6: discount_percent 0 and 100 are allowed"""
    items = [{"price": 10.0, "qty": 1}]
    assert cart_total(items, discount_percent=0, tax_percent=0) == 10.0
    assert cart_total(items, discount_percent=100, tax_percent=0) == 0.0


def test_total_tax_percent_boundaries():
    """AC-6: tax_percent 0 and 100 are allowed"""
    items = [{"price": 10.0, "qty": 1}]
    assert cart_total(items, tax_percent=0) == 10.0
    assert cart_total(items, tax_percent=100) == 20.0


def test_total_rejects_out_of_range_discount_percent():
    """AC-6: discount_percent outside 0-100 raises ValueError"""
    items = [{"price": 10.0, "qty": 1}]
    for percent in (-1, 100.01, 101):
        with raises(ValueError):
            cart_total(items, discount_percent=percent)


def test_total_rejects_out_of_range_tax_percent():
    """AC-6: tax_percent outside 0-100 raises ValueError"""
    items = [{"price": 10.0, "qty": 1}]
    for percent in (-1, 100.01, 101):
        with raises(ValueError):
            cart_total(items, tax_percent=percent)
