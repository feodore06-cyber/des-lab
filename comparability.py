"""Decide whether two results may be compared at all, before any difference is calculated."""

import re
import unicodedata

DIRECTLY = "directly_comparable"
CAVEATS = "comparable_with_caveats"
NOT_COMPARABLE = "not_comparable"
INSUFFICIENT = "insufficient_information"

STATUS_ORDER = (DIRECTLY, CAVEATS, NOT_COMPARABLE, INSUFFICIENT)

# the classic trap: same number, different denominator
# most specific first: a recovery definition also mentions biomass, and must not be mistaken for
# a yield-on-biomass definition
DENOMINATOR_FAMILIES = {
    "recovery_on_lignin": ("klason", "lignin content", "lignin_content", "initial lignin"),
    "purity_on_total": ("total protein", "total mass"),
    "yield_on_biomass": ("biomass", "dry weight", "dry mass"),
}


def _text(value) -> str:
    return "" if value is None else str(value).strip()


def _definition(item: dict) -> str:
    return (_text(item.get("definition")) + " " + _text(item.get("formula"))).strip().lower()


def _method(item: dict) -> str:
    """How the number was measured: method first, then the free-text field if it is separate."""
    return (_text(item.get("method")) or _text(item.get("measurement_method"))).strip().lower()


def _norm(text: str) -> str:
    """Normalise conservatively: keep every character, its order and its operators.

    Only formatting is removed (width, case, spacing). Dropping non-Latin characters would make
    "木质素质量除以生物质质量" and "蛋白质质量除以生物质质量" look identical, and turning the text
    into a set of words would make "mass a / mass b" and "mass b / mass a" look identical. Both are
    different formulas and must stay different here.
    """
    value = unicodedata.normalize("NFKC", str(text or "")).strip().lower()
    for source, target in (("×", "*"), ("÷", "/"), ("／", "/"), ("／", "/"), ("·", "*"),
                           ("–", "-"), ("—", "-")):
        value = value.replace(source, target)
    return re.sub(r"\s+", " ", value)


def _denominator(definition: str) -> str:
    """Which denominator a definition names, when it names one."""
    for family, words in DENOMINATOR_FAMILIES.items():
        if any(word in definition for word in words):
            return family
    return ""


def _unit(item: dict) -> str:
    return _text(item.get("unit")).lower()


def check(mine: dict, theirs: dict, mine_item: dict | None = None,
          theirs_item: dict | None = None, replicates: int = 1) -> dict:
    """Return {status, reasons, blocking}.

    ``mine`` and ``theirs`` are the two records; ``mine_item``/``theirs_item`` are the variable
    definitions of the result being compared. A comparison is only allowed to proceed when the two
    numbers mean the same thing.
    """
    reasons = []
    blocking = []
    mine_item = mine_item or {}
    theirs_item = theirs_item or {}

    mine_definition = _definition(mine_item)
    theirs_definition = _definition(theirs_item)
    mine_unit, theirs_unit = _unit(mine_item), _unit(theirs_item)
    mine_method, theirs_method = _method(mine_item), _method(theirs_item)

    mine_feed = _text((mine or {}).get("feedstock")).lower()
    theirs_feed = _text((theirs or {}).get("feedstock")).lower()

    if not mine_definition and not theirs_definition:
        return {"status": INSUFFICIENT,
                "reasons": ["neither side says what the number means (no definition, no formula)"],
                "blocking": []}
    if not mine_definition or not theirs_definition:
        blocking.append("one side does not define what the number means")
    else:
        mine_den, theirs_den = _denominator(mine_definition), _denominator(theirs_definition)
        if mine_den and theirs_den and mine_den != theirs_den:
            blocking.append(
                f"the denominators differ: one is per {mine_den.replace('yield_on_', '').replace('recovery_on_', '').replace('_', ' ')}, "
                f"the other per {theirs_den.replace('yield_on_', '').replace('recovery_on_', '').replace('_', ' ')}")
        elif mine_den != theirs_den:
            reasons.append("one side names its denominator and the other does not")
        # full-string, order-preserving comparison: a different formula is a different meaning
        if _norm(mine_definition) != _norm(theirs_definition):
            reasons.append("the definitions are not worded the same")

    if mine_unit and theirs_unit:
        if mine_unit != theirs_unit:
            blocking.append(f"the units differ ({mine_unit} vs {theirs_unit})")
    elif not mine_unit and not theirs_unit:
        reasons.append("neither side states its unit")
    else:
        reasons.append("one side does not state its unit")

    if mine_method and theirs_method:
        if mine_method != theirs_method:
            reasons.append(f"the measurement methods differ ({mine_method} vs {theirs_method})")
    elif not mine_method and not theirs_method:
        reasons.append("neither side states its measurement method")
    else:
        reasons.append("one side does not state its measurement method")

    if mine_feed and theirs_feed:
        if mine_feed != theirs_feed:
            reasons.append("the raw material is not the same")
    else:
        reasons.append("the raw material is not stated on both sides")

    if mine_item.get("name") and theirs_item.get("name") \
            and mine_item["name"] != theirs_item["name"]:
        reasons.append(f"the variables are different ({mine_item['name']} vs "
                       f"{theirs_item['name']})")

    if blocking:
        return {"status": NOT_COMPARABLE, "reasons": blocking + reasons, "blocking": blocking}
    if reasons:
        return {"status": CAVEATS, "reasons": reasons, "blocking": []}
    if replicates < 2:
        return {"status": CAVEATS,
                "reasons": ["one run per condition, so the difference cannot be separated "
                            "from run-to-run noise"],
                "blocking": []}
    # every item below was actually compared above, and every one was stated on both sides
    return {"status": DIRECTLY,
            "reasons": ["same definition, unit, raw material and method (each stated on both "
                        "sides), and at least 2 replicates"],
            "blocking": []}


def conversion_note(mine_item: dict, theirs_item: dict) -> str:
    """What would have to change for these two numbers to become comparable."""
    mine_den = _denominator(_definition(mine_item))
    theirs_den = _denominator(_definition(theirs_item))
    if mine_den and theirs_den and mine_den != theirs_den:
        return (f"Convert both to the same basis first: divide by the same denominator "
                f"({mine_den.replace('_', ' ')} on one side, {theirs_den.replace('_', ' ')} "
                f"on the other).")
    return ""
