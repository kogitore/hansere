from collections.abc import Mapping
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.scoring.constants import (
    DIMENSIONS,
    FILL_RATE_FLOOR,
    FILL_RATE_TARGET,
    LEAD_TIME_FLOOR,
    LEAD_TIME_TARGET,
    ON_TIME_FLOOR,
    ON_TIME_TARGET,
    PRICE_FLOOR,
    PRICE_TARGET,
    QUALITY_FLOOR,
    QUALITY_TARGET,
    SHRINKAGE_K,
    STABILITY_FLOOR,
    STABILITY_TARGET,
    WINDOW_DAYS,
    baseline_weights,
)
from app.scoring.types import (
    DimensionScore,
    LineRecord,
    ReceiptRecord,
    ScoreRequest,
    SupplierRecord,
    SupplierScore,
)

_HUNDRED = Decimal(100)
_FIFTY = Decimal(50)
_ZERO = Decimal(0)
_ONE = Decimal(1)
_TENTH = Decimal("0.1")
_CENT = Decimal("0.01")

_BOUNDS: dict[str, tuple[Decimal, Decimal]] = {
    "quality": (QUALITY_TARGET, QUALITY_FLOOR),
    "price": (PRICE_TARGET, PRICE_FLOOR),
    "on_time": (ON_TIME_TARGET, ON_TIME_FLOOR),
    "fill_rate": (FILL_RATE_TARGET, FILL_RATE_FLOOR),
    "lead_time": (LEAD_TIME_TARGET, LEAD_TIME_FLOOR),
    "lead_time_stability": (STABILITY_TARGET, STABILITY_FLOOR),
}


def score(request: ScoreRequest) -> tuple[SupplierScore, ...]:
    window_start = request.as_of - timedelta(days=WINDOW_DAYS - 1)
    deliveries = [
        item for item in request.receipts if window_start <= item.receipt_date <= request.as_of
    ]
    by_supplier: dict[int, list[ReceiptRecord]] = {}
    by_product: dict[int, dict[int, list[ReceiptRecord]]] = {}
    for item in deliveries:
        by_supplier.setdefault(item.supplier_id, []).append(item)
        by_product.setdefault(item.product_id, {}).setdefault(item.supplier_id, []).append(item)
    lines_by_supplier: dict[int, list[LineRecord]] = {}
    for item in request.lines:
        lines_by_supplier.setdefault(item.supplier_id, []).append(item)
    weights = _weights(request.weights)
    prepared: list[tuple[SupplierRecord, tuple[DimensionScore, ...], Decimal]] = []
    for party in request.suppliers:
        dimensions, composite = _score_supplier(
            party.supplier_id,
            by_supplier.get(party.supplier_id, []),
            lines_by_supplier.get(party.supplier_id, []),
            by_product,
            weights,
            window_start,
            request.as_of,
        )
        prepared.append((party, dimensions, composite))
    eligible = [
        (party, composite)
        for party, _, composite in prepared
        if party.is_active and party.has_purchase_order
    ]
    eligible.sort(key=lambda item: (-item[1], item[0].supplier_code))
    ranks = {party.supplier_id: index for index, (party, _) in enumerate(eligible, start=1)}
    cards = [
        SupplierScore(
            supplier_id=party.supplier_id,
            supplier_code=party.supplier_code,
            supplier_name=party.supplier_name,
            as_of=request.as_of,
            window_start=window_start,
            composite=_one_decimal(composite),
            rank=ranks.get(party.supplier_id),
            low_confidence=any(item.low_confidence for item in dimensions),
            dimensions=dimensions,
        )
        for party, dimensions, composite in prepared
    ]
    cards.sort(key=lambda card: (card.rank is None, card.rank or 0, card.supplier_code))
    return tuple(cards)


def normalize_weights(weights: Mapping[str, Decimal]) -> dict[str, Decimal]:
    total = sum(weights.values(), _ZERO)
    rounded = {
        name: (amount / total * _HUNDRED).quantize(_CENT, rounding=ROUND_HALF_UP)
        for name, amount in weights.items()
    }
    residue = _HUNDRED.quantize(_CENT) - sum(rounded.values(), _ZERO)
    winner = min(rounded, key=lambda name: (-rounded[name], name))
    rounded[winner] = (rounded[winner] + residue).quantize(_CENT, rounding=ROUND_HALF_UP)
    return rounded


def _weights(weights: Mapping[str, Decimal] | None) -> dict[str, Decimal]:
    if weights is None:
        return baseline_weights()
    return {name: weights[name] for name in DIMENSIONS}


def _score_supplier(
    supplier_id: int,
    events: list[ReceiptRecord],
    lines: list[LineRecord],
    by_product: dict[int, dict[int, list[ReceiptRecord]]],
    weights: Mapping[str, Decimal],
    window_start: date,
    as_of: date,
) -> tuple[tuple[DimensionScore, ...], Decimal]:
    measured = {
        "quality": _quality(events),
        "price": _price(supplier_id, by_product),
        "on_time": _on_time(events),
        "fill_rate": _fill_rate(lines, window_start, as_of),
        "lead_time": _lead_time(supplier_id, by_product),
        "lead_time_stability": _stability(events),
    }
    dimensions: list[DimensionScore] = []
    weighted = _ZERO
    for name in DIMENSIONS:
        raw, sample_size = measured[name]
        target, floor_value = _BOUNDS[name]
        dimension, unrounded = _dimension(
            name,
            raw,
            sample_size,
            weights[name],
            target,
            floor_value,
        )
        dimensions.append(dimension)
        weighted += weights[name] * unrounded
    return tuple(dimensions), weighted / _HUNDRED


def _dimension(
    name: str,
    raw: Decimal | None,
    sample_size: int,
    weight: Decimal,
    target: Decimal,
    floor_value: Decimal,
) -> tuple[DimensionScore, Decimal]:
    if sample_size == 0 or raw is None:
        unrounded = _FIFTY
        visible = None
    else:
        unrounded = _shrink(sample_size, _scale(raw, target, floor_value))
        visible = raw
    return (
        DimensionScore(
            dimension=name,
            raw=visible,
            score=_one_decimal(unrounded),
            weight=weight,
            sample_size=sample_size,
            low_confidence=sample_size < SHRINKAGE_K,
        ),
        unrounded,
    )


def _scale(raw: Decimal, target: Decimal, floor_value: Decimal) -> Decimal:
    scaled = (raw - floor_value) / (target - floor_value)
    if scaled < _ZERO:
        return _ZERO
    if scaled > _ONE:
        return _HUNDRED
    return _HUNDRED * scaled


def _shrink(sample_size: int, scaled: Decimal) -> Decimal:
    if sample_size == 0:
        return _FIFTY
    numerator = Decimal(sample_size) * scaled + Decimal(SHRINKAGE_K) * _FIFTY
    return numerator / Decimal(sample_size + SHRINKAGE_K)


def _one_decimal(value: Decimal) -> Decimal:
    return value.quantize(_TENTH, rounding=ROUND_HALF_UP)


def _lead_days(receipt_date: date, submitted_date: date) -> int:
    days = (receipt_date - submitted_date).days
    if days < 0:
        return 0
    return days


def _accepted(item: ReceiptRecord) -> int:
    return item.quantity - item.quantity_rejected


def _on_time(events: list[ReceiptRecord]) -> tuple[Decimal | None, int]:
    sample_size = len(events)
    if sample_size == 0:
        return None, 0
    hits = sum(1 for item in events if item.delivery_date <= item.due_date)
    return Decimal(hits) / Decimal(sample_size), sample_size


def _quality(events: list[ReceiptRecord]) -> tuple[Decimal | None, int]:
    sample_size = len(events)
    if sample_size == 0:
        return None, 0
    accepted = sum(_accepted(item) for item in events)
    received = sum(item.quantity for item in events)
    if received == 0:
        return _ZERO, sample_size
    return Decimal(accepted) / Decimal(received), sample_size


def _stability(events: list[ReceiptRecord]) -> tuple[Decimal | None, int]:
    sample_size = len(events)
    if sample_size == 0:
        return None, 0
    leads = [_lead_days(item.delivery_date, item.submitted_date) for item in events]
    return _variation(leads), sample_size


def _variation(values: list[int]) -> Decimal:
    count = Decimal(len(values))
    mean = Decimal(sum(values)) / count
    if mean == _ZERO:
        return _ZERO
    variance = sum(((Decimal(value) - mean) ** 2 for value in values), _ZERO) / count
    return variance.sqrt() / mean


def _fill_rate(
    lines: list[LineRecord],
    window_start: date,
    as_of: date,
) -> tuple[Decimal | None, int]:
    due_lines = [item for item in lines if window_start <= item.due_date <= as_of]
    sample_size = len(due_lines)
    if sample_size == 0:
        return None, 0
    numerator = 0
    denominator = 0
    for item in due_lines:
        accepted = sum(
            quantity for delivered_on, quantity in item.receipts if delivered_on <= item.due_date
        )
        numerator += min(accepted, item.ordered_quantity)
        denominator += item.ordered_quantity
    if denominator == 0:
        return _ZERO, sample_size
    return Decimal(numerator) / Decimal(denominator), sample_size


def _lead_time(
    supplier_id: int,
    by_product: dict[int, dict[int, list[ReceiptRecord]]],
) -> tuple[Decimal | None, int]:
    weighted = _ZERO
    weight_total = _ZERO
    sample_size = 0
    for suppliers in by_product.values():
        if len(suppliers) < 2 or supplier_id not in suppliers:
            continue
        means: dict[int, Decimal] = {}
        for sid, events in suppliers.items():
            total = sum(
                max(_lead_days(item.delivery_date, item.submitted_date), 1) for item in events
            )
            means[sid] = Decimal(total) / Decimal(len(events))
        shortest = min(means.values())
        own_events = suppliers[supplier_id]
        sample_size += len(own_events)
        quantity = sum(item.quantity for item in own_events)
        weighted += (means[supplier_id] / shortest) * Decimal(quantity)
        weight_total += Decimal(quantity)
    if sample_size == 0:
        return None, 0
    if weight_total == _ZERO:
        return _ZERO, sample_size
    return weighted / weight_total, sample_size


def _price(
    supplier_id: int,
    by_product: dict[int, dict[int, list[ReceiptRecord]]],
) -> tuple[Decimal | None, int]:
    weighted = _ZERO
    weight_total = _ZERO
    sample_size = 0
    for suppliers in by_product.values():
        means: dict[int, tuple[Decimal, int]] = {}
        for sid, events in suppliers.items():
            accepted = sum(_accepted(item) for item in events)
            if accepted <= 0:
                continue
            cost = sum((item.unit_cost * Decimal(_accepted(item)) for item in events), _ZERO)
            means[sid] = (cost / Decimal(accepted), accepted)
        if len(means) < 2 or supplier_id not in suppliers:
            continue
        own_events = suppliers[supplier_id]
        sample_size += len(own_events)
        if supplier_id not in means:
            continue
        lowest = min(mean for mean, _accepted_qty in means.values())
        own_mean, own_accepted = means[supplier_id]
        weighted += (own_mean / lowest) * Decimal(own_accepted)
        weight_total += Decimal(own_accepted)
    if sample_size == 0:
        return None, 0
    if weight_total == _ZERO:
        return _ZERO, sample_size
    return weighted / weight_total, sample_size
