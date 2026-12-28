from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import tables
from app.models.enums import ScoringDimension
from app.schemas import Page, Scorecard, ScorecardDimension
from app.scoring import score
from app.scoring.types import DimensionScore, SupplierScore
from app.services.access import is_satellite
from app.services.as_of import check_as_of
from app.services.filters import choice_check, flag_check, restrict
from app.services.pagination import page, paginate_sequence
from app.services.scoring_load import load_score_request

_TAIPEI = ZoneInfo("Asia/Taipei")
_FOUR = Decimal("0.0001")
_CENT = Decimal("0.01")


def list_scorecards(
    session: Session,
    user: object,
    as_of: date | None,
    supplier_id: list[int] | None,
    low_confidence: bool | None,
    limit: int,
    offset: int,
) -> Page[Scorecard]:
    del user
    matched = ranked_scorecards(session, as_of, supplier_id, low_confidence)
    items, total = paginate_sequence(matched, limit=limit, offset=offset)
    return page(items, total, limit=limit, offset=offset)


def ranked_scorecards(
    session: Session,
    as_of: date | None,
    supplier_id: list[int] | None,
    low_confidence: bool | None,
) -> list[Scorecard]:
    ranked = [
        _scorecard(card, hide_rank=False)
        for card in _score(session, as_of)
        if card.rank is not None
    ]
    ranked.sort(key=lambda card: (card.rank if card.rank is not None else 0, card.supplier_id))
    return restrict(
        ranked,
        [
            choice_check(lambda card: card.supplier_id, supplier_id),
            flag_check(lambda card: card.low_confidence, low_confidence),
        ],
    )


def get_scorecard(
    session: Session,
    user: object,
    supplier_id: int,
    as_of: date | None,
) -> Scorecard:
    actor = _actor(user)
    found = next(
        (card for card in _score(session, as_of) if card.supplier_id == supplier_id),
        None,
    )
    satellite = is_satellite(actor)
    if found is None or (satellite and actor.supplier_id != supplier_id):
        raise NotFoundError("supplier not found")
    return _scorecard(found, hide_rank=satellite)


def _actor(user: object) -> tables.User:
    if isinstance(user, tables.User):
        return user
    raise NotFoundError("supplier not found")


def _score(session: Session, as_of: date | None) -> tuple[SupplierScore, ...]:
    day = check_as_of(datetime.now(_TAIPEI).date() if as_of is None else as_of)
    return score(load_score_request(session, day))


def _scorecard(card: SupplierScore, *, hide_rank: bool) -> Scorecard:
    return Scorecard(
        supplier_id=card.supplier_id,
        supplier_code=card.supplier_code,
        supplier_name=card.supplier_name,
        as_of=card.as_of,
        window_start=card.window_start,
        composite=card.composite,
        rank=None if hide_rank else card.rank,
        low_confidence=card.low_confidence,
        dimensions=[_dimension(item) for item in card.dimensions],
    )


def _dimension(item: DimensionScore) -> ScorecardDimension:
    raw = item.raw
    visible = None if raw is None else raw.quantize(_FOUR, rounding=ROUND_HALF_UP)
    return ScorecardDimension(
        dimension=ScoringDimension(item.dimension),
        raw=visible,
        score=item.score,
        weight=item.weight.quantize(_CENT, rounding=ROUND_HALF_UP),
        sample_size=item.sample_size,
        low_confidence=item.low_confidence,
    )


def _dimension_name(dimension: object) -> str:
    value = getattr(dimension, "value", dimension)
    return str(value)
