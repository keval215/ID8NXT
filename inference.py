"""Guardrails for the optional language model. Rules get the first decision."""
import re
from dataclasses import replace

from quantities import compare


# A high model score can hide a missing restriction.
CONDITIONAL = re.compile(
    r"\b(if|unless|except|provided|when|only|subject to|as long as|excluding|"
    r"before|after|until|once|without|depending|during|limited to|as soon as|"
    r"prior to|following|contingent on|with (?:a |an |your )?(?:valid |original )?"
    r"(?:receipt|proof|membership|id|ticket|subscription|purchase)|on condition)\b")
QUALIFIERS = re.compile(
    r"\b(?:members?|subscribers?|students?|residents?|employees?|guests?|"
    r"premium|basic|standard|express|priority|pro|plus|international|domestic|"
    r"vip|gold|silver|platinum|bronze|trial|full price|sale|refurbished|"
    r"debit|credit|prepaid|valid|active|registered|original|overnight|return shipping|"
    r"receipts?|membership|subscriptions?|warranty|proof|approval|identification|id|"
    r"new|existing|unused|used|unopened|opened|eligible|selected|participating|"
    r"online|in store|weekdays?|weekends?|business days?|"
    r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?|"
    r"may|might|usually|typically|sometimes|estimated|approximately|"
    r"all|always|every|guaranteed|each|any|must|optional|everyone|anyone|"
    r"non members?|expired|disabled|suspended|unverified|verified|non refundable|"
    r"for purchases|per (?:day|month|week|year)|daily|weekly|monthly|annually|"
    r"luxury|economy|business class|first class|full price|discounted|unworn|sealed|"
    r"physical|digital|outside|inside|permanent|temporary|"
    r"(?:plan|product|zone|tier|item|class) [a-z0-9]+)\b")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
NEGATIVE = re.compile(r"\b(not|never|no|forbidden|excluded|denied|prohibited)\b")
BOUND = re.compile(r"\b(over|under|within|up to|between|at least|at most|less than|more than)\b|[<>≤≥]")
STOP = set("the any all this that they with you your for from are can and but will may not have has had".split())


def words(text):
    return set(re.findall(r"[a-z]{3,}", text)) - STOP


def qualifiers(key):
    return sorted(token.removesuffix("s") for token in QUALIFIERS.findall(key))


def compatible(a, b):
    # Only identical trailing conditions can pass through to the model.
    left, right = CONDITIONAL.search(a), CONDITIONAL.search(b)
    if left or right:
        if not left or not right or not left.start() or not right.start():
            return False
        if a[left.start():] != b[right.start():]:
            return False
    if qualifiers(a) != qualifiers(b):
        return False
    # Swapping the sender and recipient leaves the same words.
    if a != b and sorted(a.split()) == sorted(b.split()):
        return False
    return True


def measured_pair(source, claim, model):
    """Compare what is measured with a shared placeholder, then do the math."""
    p, q = source.quantity, claim.quantity
    if not p or not q or p.unit != q.unit or not hasattr(model, "scores"):
        return None
    a, b = p.context, q.context
    if not compatible(a, b) or NEGATIVE.search(a + " " + b):
        return None
    # Eligibility limits and delivery guarantees use opposite comparisons.
    if re.search(r"\b(can|allowed|accepted|orders over|minimum order|free|eligible)\b", a + " " + b):
        return None
    if not words(a) & words(b) or p.unit == "clock hour":
        return None
    sample = {"$": "$12", "₹": "₹12", "£": "£12", "€": "€12", "%": "12%"}.get(
        p.unit, "12 " + p.unit + "s")
    left, right = a.replace("#", sample), b.replace("#", sample)
    if model.score(left, right) < .95 or model.score(right, left) < .90:
        return None
    label, reason = compare(p, replace(q, context=a))
    return label, "The local model matched the quantity's context. " + reason


def infer(source, claim, model):
    a, b = source.key, claim.key
    if not compatible(a, b):
        return None
    if source.quantity or claim.quantity:
        return measured_pair(source, claim, model)

    # Unparsed numbers can be restated, but the model cannot infer new values.
    numbers = NUMBER.findall(b)
    if numbers or NUMBER.search(a):
        if not numbers or not set(numbers) <= set(NUMBER.findall(a)):
            return None
        if BOUND.findall(a) != BOUND.findall(b) or sorted(re.findall(r"[$€£₹%]", a)) != sorted(re.findall(r"[$€£₹%]", b)):
            return None
    if not hasattr(model, "scores"):
        if not numbers and not NEGATIVE.search(a + " " + b) and model(source.text, claim.text):
            return "supported", "Matched by the supplied paraphrase checker."
        return None

    entails, contradicts = model.scores(source.text, claim.text)
    shared = words(a) & words(b)
    negative = bool(NEGATIVE.search(a)) != bool(NEGATIVE.search(b))
    if contradicts >= .99 and shared and negative:
        # A different channel, weekday, etc. is not necessarily the opposite.
        if model.scores(claim.text, source.text)[1] >= .98:
            return "contradicted", "The local model detected opposing claims. Review the quoted wording."
    if negative or entails < .95:
        return None
    threshold = .97 if len(shared) >= 2 and len(shared) >= .75 * len(words(b)) else .98
    if entails >= threshold and shared and not NEGATIVE.search(a):
        return "supported", "The local model found the claim in the policy. Review this inference."
    if model.score(claim.text, source.text) >= .95:
        return "supported", "The local model matched both directions. Review this paraphrase."
    return None
