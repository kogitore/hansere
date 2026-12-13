from decimal import Decimal

WINDOW_DAYS = 180
SHRINKAGE_K = 5

ON_TIME_TARGET = Decimal("0.98")
ON_TIME_FLOOR = Decimal("0.80")
LEAD_TIME_TARGET = Decimal("1")
LEAD_TIME_FLOOR = Decimal("2")
STABILITY_TARGET = Decimal("0.10")
STABILITY_FLOOR = Decimal("0.60")
PRICE_TARGET = Decimal("1.00")
PRICE_FLOOR = Decimal("1.50")
QUALITY_TARGET = Decimal("0.99")
QUALITY_FLOOR = Decimal("0.90")
FILL_RATE_TARGET = Decimal("0.98")
FILL_RATE_FLOOR = Decimal("0.80")

WEIGHT_QUALITY = Decimal("40")
WEIGHT_PRICE = Decimal("25")
WEIGHT_ON_TIME = Decimal("15")
WEIGHT_FILL_RATE = Decimal("8")
WEIGHT_LEAD_TIME = Decimal("6")
WEIGHT_STABILITY = Decimal("6")

DIMENSIONS = (
    "quality",
    "price",
    "on_time",
    "fill_rate",
    "lead_time",
    "lead_time_stability",
)


def baseline_weights() -> dict[str, Decimal]:
    return {
        "quality": WEIGHT_QUALITY,
        "price": WEIGHT_PRICE,
        "on_time": WEIGHT_ON_TIME,
        "fill_rate": WEIGHT_FILL_RATE,
        "lead_time": WEIGHT_LEAD_TIME,
        "lead_time_stability": WEIGHT_STABILITY,
    }
