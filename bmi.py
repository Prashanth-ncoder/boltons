"""Body mass index (BMI) helpers.

BMI is weight in kilograms divided by height in metres squared. The
categories follow the thresholds in QT-126.
"""

import math


def _check_finite(name, value):
    """Raise ``ValueError`` if ``value`` is NaN or infinite."""
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")


def bmi(weight_kg, height_m):
    """Return the body mass index, rounded to one decimal place.

    >>> bmi(70, 1.75)
    22.9

    Raises ``ValueError`` if the weight or height is zero, negative, NaN or
    infinite.
    """
    _check_finite("weight_kg", weight_kg)
    _check_finite("height_m", height_m)
    if weight_kg <= 0:
        raise ValueError(f"weight_kg must be positive, got {weight_kg!r}")
    if height_m <= 0:
        raise ValueError(f"height_m must be positive, got {height_m!r}")
    return round(weight_kg / height_m**2, 1)


def bmi_category(value):
    """Return the weight category for a BMI value.

    The thresholds are applied to the value as given, without rounding.
    Raises ``ValueError`` if the value is NaN or infinite, so a bad value is
    never reported as a category:

    * ``"Underweight"`` for less than 18.5
    * ``"Normal"`` for 18.5 up to (not including) 25
    * ``"Overweight"`` for 25 up to (not including) 30
    * ``"Obese"`` for 30 and above

    >>> bmi_category(22.9)
    'Normal'
    """
    _check_finite("value", value)
    if value < 18.5:
        return "Underweight"
    if value < 25:
        return "Normal"
    if value < 30:
        return "Overweight"
    return "Obese"
