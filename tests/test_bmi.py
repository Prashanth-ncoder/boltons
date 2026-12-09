import pytest

from bmi import bmi, bmi_category


def test_bmi_example_rounds_to_one_decimal():
    # AC-1: weight / height**2, rounded to one decimal place
    assert bmi(70, 1.75) == 22.9


@pytest.mark.parametrize(
    "weight_kg, height_m, expected",
    [
        (50, 1.80, 15.4),
        (80, 1.80, 24.7),
        (100, 1.60, 39.1),
    ],
)
def test_bmi_rounds_various_inputs(weight_kg, height_m, expected):
    # AC-1
    assert bmi(weight_kg, height_m) == expected


@pytest.mark.parametrize(
    "weight_kg, height_m",
    [
        (0, 1.75),
        (-70, 1.75),
        (70, 0),
        (70, -1.75),
        (0, 0),
    ],
)
def test_bmi_raises_for_zero_or_negative_inputs(weight_kg, height_m):
    # AC-3
    with pytest.raises(ValueError):
        bmi(weight_kg, height_m)


@pytest.mark.parametrize(
    "weight_kg, height_m",
    [
        (float("nan"), 1.75),
        (70, float("nan")),
        (float("inf"), 1.75),
        (70, float("inf")),
    ],
)
def test_bmi_raises_for_non_finite_inputs(weight_kg, height_m):
    # Not in the criteria: NaN and infinity would otherwise return NaN or inf
    with pytest.raises(ValueError):
        bmi(weight_kg, height_m)


def test_bmi_category_raises_for_non_finite_value():
    # NaN compares False to every threshold and would fall through to "Obese"
    with pytest.raises(ValueError):
        bmi_category(float("nan"))
    with pytest.raises(ValueError):
        bmi_category(float("inf"))


@pytest.mark.parametrize(
    "value, expected",
    [
        (10.0, "Underweight"),
        (18.4, "Underweight"),
        (18.5, "Normal"),
        (22.0, "Normal"),
        (24.9, "Normal"),
        (24.99, "Normal"),
        (25, "Overweight"),
        (27.5, "Overweight"),
        (29.9, "Overweight"),
        (29.999, "Overweight"),
        (30, "Obese"),
        (35.0, "Obese"),
    ],
)
def test_bmi_category_covers_every_category_and_boundary(value, expected):
    # AC-2 and AC-4: every category, with 18.5, 25 and 30 as boundaries
    assert bmi_category(value) == expected
