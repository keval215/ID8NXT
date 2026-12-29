"""English support-language normalization. Keep qualifications in the comparison key."""
import re


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
NUMBERS = {word: str(i) for i, word in enumerate(ONES)}
for i, tens in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2):
    NUMBERS[tens] = str(i * 10)
    for j, one in enumerate(ONES[1:10], 1):
        NUMBERS[tens + " " + one] = str(i * 10 + j)
NUMBER_WORDS = re.compile(r"\b(?:" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")\b")

PHRASES = [
    (r"cannot", "can not"),
    (r"we'll", "we will"),
    (r"you'll", "you will"),
    (r"does not (appl|qualif)y", r"not \1ies"),
    (r"does not (expire|renew|include|cover|allow|accept|require|cost|offer|ship|last)", r"not \1s"),
    (r"do(?:es)? not", "not"),

    (r"charge (\d+(?:\.\d+)?) (?:us dollars?|dollars?|usd) for", r"charge $\1 for"),
    (r"charge (\d+(?:\.\d+)?) euros? for", r"charge €\1 for"),
    (r"charge (\d+(?:\.\d+)?) rupees? for", r"charge ₹\1 for"),
    (r"(?:us dollars?|usd)(?! \d)", "dollars"),
    (r"(?:we )?charge ([$€£₹]\d+(?:\.\d+)?) for ((?:\w+ ){0,2}(?:shipping|delivery|pickup))", r"\2 costs \1"),
    (r"there is no charge to ([a-z]+) (?:a |an )?([a-z]+) (item|product)", r"we \1 \2 \3s free"),
    (r"you (?:will )?(?:receive|get) (?:your |a )?refund (in|within|after)", r"refunds take \1"),
    (r"(?:your )?refund (?:is|will be) processed", "refunds are processed"),
    (r"(?:there is|there will be) no", "there is not a"),
    (r"(?:prohibited|forbidden|disallowed)", "not allowed"),
    (r"not optional", "required"),
    (r"optional", "not required"),
    (r"mandatory", "required"),
    (r"unavailable", "not available"),
    (r"never", "not"),
    (r"no (refunds|exchanges|returns|cancellations) are (offered|allowed|accepted)", r"\1 are not \2"),
    (r"(?:free of charge|at no (?:extra )?(?:charge|cost))", "free"),
    (r"telephone", "phone"),
    (r"(?:if you are a member, |if you're a member, )(shipping|delivery) is free", r"\1 is free for members"),
    (r"members (?:receive|get|enjoy) free ((?:standard )?(?:shipping|delivery|returns))", r"\1 is free for members"),
    (r"returns is free", "returns are free"),
    (r"purchases (over|above|of at least)", r"orders \1"),
    (r"orders (?:above|more than)", "orders over"),
    (r"orders of at least", "orders at least"),
    (r"orders (?:worth |of )?([$€£₹]\d+(?:\.\d+)?) (?:and up|or more)", r"orders at least \1"),

    (r"on (?:the )?internet", "online"),
    (r"each (day|month|week|year)", r"every \1"),
    (r"photo identification", "photo id"),
    (r"(?:upon pickup|when collecting (?:your|an) order)", "at pickup"),
    (r"you (?:must|need to) (?:show|present) (?:a |an )?((?:valid )?(?:photo )?id)", r"a \1 is required"),
    (r"(?:on )?monday (?:through|to) friday", "on weekdays"),
    (r"(?:on )?saturdays and sundays", "on weekends"),
    (r"(?:shop|store) is shut", "store is closed"),
    (r"shop is (open|closed)", r"store is \1"),
    (r"office is shut", "office is closed"),
    (r"(is|are) closed", r"\1 not open"),
    (r"we deliver to", "we ship to"),
    (r"customers? (?:may|can)|you may", "you can"),
    (r"send back", "return"),
    (r"working (days?)", r"business \1"),
    (r"permitted", "allowed"),
    (r"not eligible for refunds?|not eligible for a refund", "not refundable"),
    (r"you (?:need|must provide) a receipt to return (?:an item|a product)", "receipt is required to return"),
    (r"you can return (?:items|products) without (?:a receipt|proof of purchase)", "receipt is not required to return"),
    (r"we accept returns|you can return items", "returns are accepted"),
    (r"returns are (not )?allowed", r"returns are \1accepted"),
    (r"non[- ]?refundable", "not refundable"),
    (r"(?:you (?:need|must have) a receipt (?:for exchanges|to exchange an item)|exchanges require a receipt)",
     "a receipt is required for exchanges"),
    (r"(?:we (?:offer|provide) free|there is not a charge for|you (?:pay nothing|not pay) for) ((?:standard |return )?(?:shipping|delivery))",
     r"\1 is free"),
    (r"complimentary", "free"),

    (r"we process refunds", "refunds are processed"),
    (r"refunds are processed in", "refunds are processed"),
    (r"(shipping is free) for orders", r"\1 on orders"),
    (r"(?:you will (?:receive|get) (?:a refund|your money back)|we will (?:refund you|return your money))",
     "you will receive a refund"),
    (r"we will credit your card", "you will receive a refund on your card"),
    (r"(?:your )?refunds? (?:will arrive|arrives?|take|takes)", "refunds take"),
    (r"we (?:will )?deliver (in|within|between)", r"delivery takes \1"),
    (r"(?:your )?(?:orders?|packages?) (?:will arrive|arrives?)", "delivery takes"),
    (r"delivery (?:will take|is made)", "delivery takes"),
    (r"delivery (?:is )?(within|in|between|under|up to)", r"delivery takes \1"),
    (r"(?:no later than|in no more than)", "within"),
    (r"via (?:e mail|email)", "by email"),
    (r"we (?:reply|respond)|(?:you (?:will )?(?:get|receive) a (?:reply|response))", "we respond"),
    (r"delivery time is", "delivery takes"),
    (r"you can expect a (?:reply|response)", "we respond"),
    (r"(?:initial |first )?response time is", "we respond"),
    (r"first response takes", "we respond"),
    (r"(?:your )?parcels? (?:will arrive|arrives?)", "delivery takes"),
    (r"(?:your )?(?:orders?|packages?|parcels?) (?:will be|are|is) delivered", "delivery takes"),
    (r"orders (?:will be|are) (?:sent out|dispatched|shipped)", "orders ship"),
    (r"(?:we (?:ship|dispatch) orders|orders will ship)", "orders ship"),
    (r"orders ship in (?=\d)", "orders ship "),
    (r"we respond in (?=\d)", "we respond "),
    (r"(?:the )?(?:cost|price) of ((?:[a-z]+ ){0,3}(?:shipping|delivery|pickup)) is", r"\1 costs"),
    (r"(shipping|delivery|pickup) (?:fee|charge|price|cost) is", r"\1 costs"),
    (r"you (?:will )?pay ([$€£₹]\d+(?:\.\d+)?) for ((?:[a-z]+ ){0,2}(?:shipping|delivery|pickup))", r"\2 costs \1"),
    (r"(?:comes with|provides|offers) (?=\d)", "includes "),
    (r"([a-z]+) (?:plan|tier) includes", r"\1 includes"),

    (r"gigabytes?", "gb"),
    (r"megabytes?", "mb"),
    (r"per cent", "percent"),
    (r"usd (\d+(?:\.\d+)?)", r"$\1"),
    (r"no fewer than|a minimum of|not less than", "at least"),
    (r"a maximum of|not more than", "at most"),
    (r"(?:a |an )?(\d+) (?:calendar )?days? (?:return window|return period)", r"returns are accepted within \1 days"),
    (r"you have (\d+) days? to return (?:your )?(?:items|order)", r"returns are accepted within \1 days"),
    (r"free (standard |express )?(shipping|delivery) (?:is available )?(?:on|for) orders", r"\1\2 is free on orders"),
    (r"you can (?:reach|contact) (?:us|support) by email", "support is available by email"),
]
RULES = [(re.compile(r"\b(?:" + part + r")\b"), target) for part, target in PHRASES]


def normalize(text):
    text = " ".join(text.casefold().replace("’", "'").split()).rstrip(".!?")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)
    text = re.sub(r"\b(can't|won't)\b", lambda m: "can not" if m[0] == "can't" else "will not", text)
    text = re.sub(r"n't\b", " not", text)
    text = NUMBER_WORDS.sub(lambda m: NUMBERS[m[0]], text)
    text = re.sub(r"\b(\d+)-(day|week|hour|month|year)\b", r"\1 \2", text)
    for pattern, replacement in RULES:
        text = pattern.sub(replacement, text)
    text = re.sub(r"\bthe\s+", "", text)
    text = re.sub(r"\b(takes?|costs) (?:in|of) ", r"\1 ", text)
    text = re.sub(r"(?<=\w) (?=[.,!?])", "", text).rstrip(".!?")
    text = re.sub(r"\b(within|in|takes?|lasts?) (?:a|an) (second|minute|hour|day|week|month|year)\b", r"\1 1 \2", text)
    destinations = re.fullmatch(r"we ship to ([a-z]+) and ([a-z]+)", text)
    if destinations:
        text = "we ship to " + " and ".join(sorted(destinations.groups()))
    return " ".join(text.split())


def polarity(text):
    """Match simple auxiliary negation, without mistaking numeric bounds for denials."""
    if re.search(r"\b(?:no more|no less|not only|not all|not every|not necessarily)\b", text):
        return text, False
    if len(re.findall(r"\bnot\b", text)) != 1:
        return text, False
    return re.sub(r"\bnot\s+", "", text, count=1), True
