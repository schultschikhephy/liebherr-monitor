"""Temperature alert policy shared with Grafana through Compose settings."""
import os
from decimal import Decimal, InvalidOperation


def load_limits(environ):
    try:
        lower = Decimal(environ.get("TEMP_ALERT_LOW_C", "-22"))
        upper = Decimal(environ.get("TEMP_ALERT_HIGH_C", "-18"))
        if not (lower.is_finite() and upper.is_finite() and
                Decimal('-1e100') < lower < upper < Decimal('1e100')):
            raise ValueError()
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Temperature alert limits must be finite numbers with lower < upper") from None
    return lower, upper


LOWER_LIMIT_C, UPPER_LIMIT_C = load_limits(os.environ)


def outside_limits(value):
    return value <= LOWER_LIMIT_C or value >= UPPER_LIMIT_C
