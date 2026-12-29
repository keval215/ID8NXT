"""Compare one measured quantity per claim, using exact decimal endpoints."""
import re
from dataclasses import dataclass
from decimal import Decimal

NUMBER = r"\d+(?:\.\d+)?"
BOUND = (r"no more than|no less than|at least|at most|more than|less than|"
         r"fewer than|within|up to|over|under|exactly|between|from|>=|<=|>|<|≥|≤")
# Collapse repeated units only when both ends use the same unit.
REPEATED = re.compile(
    rf"({NUMBER})\s*(business days?|days?|hours?|weeks?|months?|years?|minutes?|%|percent)"
    rf"\s*(to|and|[-–—])\s*({NUMBER})\s*\2(?!\w)"
)
MEASURE = re.compile(
    rf"(?<![\w.-])(?:(?P<op>{BOUND})\s*)?(?P<currency>[$€£₹])?\s*(?P<a>{NUMBER})"
    rf"(?:\s*(?P<sep>to|and|[-–—])\s*(?P<currency2>[$€£₹])?\s*(?P<b>{NUMBER}))?"
    r"\s*(?P<unit>business days?|days?|hours?|weeks?|minutes?|months?|years?|"
    r"seconds?|items?|dollars?|euros?|rupees?|percent\b|%|kg|km|gb|mb|tb|"
    r"points?|credits?|devices?|users?|seats?|tickets?|files?|orders?|visits?|"
    r"copies|units?|nights?|am|pm)?(?!\w)"
)
UNITS = {"dollar": "$", "euro": "€", "rupee": "₹", "percent": "%"}
SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800}
INF = Decimal("Infinity")


@dataclass(frozen=True)
class Interval:
    low: Decimal
    high: Decimal
    include_low: bool = True
    include_high: bool = True

    def contains(self, other):
        left = self.low < other.low or (
            self.low == other.low and (self.include_low or not other.include_low))
        right = self.high > other.high or (
            self.high == other.high and (self.include_high or not other.include_high))
        return left and right

    def precedes(self, other):
        return self.high < other.low or (
            self.high == other.low and not (self.include_high and other.include_low))


@dataclass(frozen=True)
class Measurement:
    context: str
    unit: str
    interval: Interval


def parse_measurement(text):
    """Leave ambiguous, negative or multi-quantity statements to literal matching."""
    text = REPEATED.sub(r"\1 \3 \4 \2", text)
    m = MEASURE.search(text)
    if not m or re.search(r"\d", text[:m.start()] + text[m.end():]):
        return None
    op, a, b = m["op"], m["a"], m["b"]
    if m["currency2"] and m["currency2"] != m["currency"]:
        return None
    if m["currency"] and m["unit"]:
        return None
    unit = m["currency"] or (m["unit"] or "").removesuffix("s")
    if not unit:
        return None
    unit = UNITS.get(unit, unit)
    scale = SECONDS.get(unit, 1)
    if unit in SECONDS:
        unit = "second"
    value = Decimal(a) * scale
    if unit in {"am", "pm"}:
        if b or op or not 1 <= value <= 12:
            return None
        value = value % 12 + (12 if unit == "pm" else 0)
        unit = "clock hour"
    if b:
        if op not in (None, "between", "from") or (m["sep"] == "and") != (op == "between"):
            return None
        end = Decimal(b) * scale
        if end < value:
            return None
        interval = Interval(value, end)
    elif op in ("within", "at most", "up to", "no more than", "<=", "≤", "under", "less than", "fewer than", "<"):
        interval = Interval(Decimal(0), value, include_high=op not in ("under", "less than", "fewer than", "<"))
    elif op in ("at least", "no less than", ">=", "≥", "more than", "over", ">"):
        interval = Interval(value, INF, include_low=op not in ("more than", "over", ">"))
    elif op in (None, "exactly"):
        interval = Interval(value, value)
    else:
        return None
    context = " ".join((text[:m.start()] + " # " + text[m.end():]).split())
    return Measurement(context, unit, interval)


def compare(policy, answer):
    """Compare outcomes in the policy-to-answer direction, preserving strict bounds."""
    if policy.unit != answer.unit or policy.context != answer.context:
        return None
    source, claim = policy.interval, answer.interval
    if source == claim:
        return "supported", "The amounts and bounds are equivalent."

    # Permissions specify a set of eligible cases, unlike delivery guarantees.
    # A longer return period permits a shorter one, never the reverse.
    if re.search(r"\b(if|unless|except|when|only|not|excluding|usually|typically|approximately|around|may|might|upwards|about)\b", policy.context):
        return "unsupported", "This is a condition. Check which cases qualify."
    if re.search(r"\b(?:is|are) free (?:on|for) (?:orders|purchases)\b", policy.context):
        if source.contains(claim):
            return "supported", "All orders in the answer qualify under the policy."
        return "unsupported", "Some orders in the answer may not qualify for free shipping."
    if re.search(r"\b(can return|returns are accepted|can cancel|can exchange|can connect|can add|may use)\b", policy.context):
        if source.contains(claim):
            return "supported", "The requested window is inside the permitted window."
        return "unsupported", "The answer promises permission outside the stated window."

    if re.search(r"\b(for orders|on orders|minimum order|purchases|spend|qualify|requires?)\b", policy.context):
        return "unsupported", "This is a condition. Check which cases qualify."
    if re.search(r"\b(includes?|permits?|allows?)\b", policy.context):
        if source.precedes(claim) or claim.precedes(source):
            return "contradicted", "The stated allowance conflicts with the policy."
        return "unsupported", "The answer changes the allowance. Check the policy limit."
    if claim.contains(source):
        return "supported", "Every value allowed by the policy fits the answer."
    if source.low == source.high and claim.low == claim.high:
        return "contradicted", "The answer gives a different exact amount."
    if source.precedes(claim) or claim.precedes(source):
        return "contradicted", "The two ranges have no possible value in common."
    return "unsupported", "The ranges overlap, but the policy does not guarantee this claim."
