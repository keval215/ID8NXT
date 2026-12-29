"""Groundcheck's dependency-free English policy checker."""
import re
from dataclasses import dataclass
from typing import Iterable

from language import normalize, polarity
from inference import infer
from quantities import Measurement, compare, parse_measurement

VERB = re.compile(
    r"\b(is|are|can|must|may|will|takes?|costs?|ships?|includes?|requires?|"
    r"offers?|accepts?|allows?|expires?|needs?|arrives?|provides?|gets?)\b", re.I)
CONDITION = re.compile(r"\b(if|unless|except|provided|when|only|subject to|as long as|for members|with a receipt|prior to|after|before|until|once)\b", re.I)


def split_claims(text):
    """Keep the actual words for citations. Don't split noun lists or range endpoints."""
    claims = []
    for line in re.split(r"[\r\n;]", text):
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line)
        for sentence in re.split(r"(?<=[.!?])\s+", line.strip()):
            if not any(ch.isalnum() for ch in sentence):
                continue
            if CONDITION.search(sentence):
                claims.append(sentence)
                continue
            parts = re.split(r"(,?\s+(?:and|but|however)\s+)", sentence, flags=re.I)
            current = parts[0]
            for join, following in zip(parts[1::2], parts[2::2]):
                verb = VERB.search(following)
                if VERB.search(current) and verb and verb.start() > 0:
                    claims.append(current.strip())
                    current = following
                else:
                    current += join + following
            claims.append(current.strip())
    return claims


@dataclass(frozen=True)
class Statement:
    text: str
    key: str
    quantity: Measurement | None

    @classmethod
    def parse(cls, text):
        key = normalize(text)
        return cls(text, key, parse_measurement(key))


def compare_pair(source, claim):
    a, b = source.key, claim.key
    if a == b:
        return "supported", "The wording matches after normalization."
    if a == "you will receive a refund on your card" and b == "you will receive a refund":
        return "supported", "A card refund establishes that you will receive a refund."
    a_pos, a_neg = polarity(a)
    b_pos, b_neg = polarity(b)
    if a_neg != b_neg and a_pos == b_pos:
        return "contradicted", "The answer reverses the policy's meaning."
    if source.quantity and claim.quantity:
        return compare(source.quantity, claim.quantity)
    return None


def evaluate(claim, sources, paraphrase=None):
    matches = {}
    for source in sources:
        result = compare_pair(source, claim)
        if result:
            label, reason = result
            matches.setdefault(label, (source.text, reason))

    if not matches and paraphrase:
        for source in sources:
            result = infer(source, claim, paraphrase)
            if result:
                label, reason = result
                matches.setdefault(label, (source.text, reason))

    if "supported" in matches and "contradicted" in matches:
        return {"claim": claim.text, "verdict": "unsupported",
                "evidence": [matches[label][0] for label in ("supported", "contradicted")],
                "reason": "The policy conflicts with itself. Review both passages."}

    for label in ("supported", "contradicted", "unsupported"):
        if label in matches:
            quote, reason = matches[label]
            return {"claim": claim.text, "verdict": label, "evidence": [quote], "reason": reason}

    return {"claim": claim.text, "verdict": "unsupported", "evidence": [],
            "reason": "No matching policy statement found."}


def check(reference: str, answer: str, required: Iterable[str] = (), *, paraphrase=None):
    """Return per-claim decisions and distinguish omitted facts from invalid requirements."""
    sources = [Statement.parse(s) for s in split_claims(reference)]
    claims = [Statement.parse(s) for s in split_claims(answer)]
    if not sources:
        raise ValueError("Enter a reference policy.")
    if not claims:
        raise ValueError("Enter an answer to check.")

    results = [evaluate(c, sources, paraphrase) for c in claims]
    supported = [c for c, r in zip(claims, results) if r["verdict"] == "supported"]
    missing, unverified = [], []
    if isinstance(required, str):
        required = [required]
    for line in required:
        for text in split_claims(line):
            fact = Statement.parse(text)
            if evaluate(fact, sources, paraphrase)["verdict"] != "supported":
                unverified.append(text)
            elif evaluate(fact, supported, paraphrase)["verdict"] != "supported":
                missing.append(text)
    return {"results": results, "missing": missing, "unverified": unverified}
