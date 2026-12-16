"""Keyed, local pseudonymization. Never serialize keys or lookup tables."""
from datetime import datetime, timedelta
import hashlib
import hmac
import re

from faker import Faker


def normalize(value):
    return " ".join(value.lower().split())


def seed(key, value):
    return int.from_bytes(hmac.digest(key, normalize(value).encode("utf-8"), hashlib.sha256), "big")


def person_alias(key, name, patient_id=None):
    fake = Faker("en_IN")
    identity = "uhid\0" + patient_id if patient_id else name
    fake.seed_instance(seed(key, identity))
    alias = fake.name()
    while normalize(alias) == normalize(name):
        alias = fake.name()
    return alias


def shift_dates(key, patient_id, value):
    if not patient_id:
        return "<DATE>"
    # Exclude zero and separate date and alias seeds.
    index = seed(key, "date\0" + patient_id) % 730
    days = index - 365 if index < 365 else index - 364
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.I)
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
                "%d-%b-%Y", "%d-%B-%Y", "%d/%b/%Y", "%d/%B/%Y", "%Y-%b-%d", "%Y-%B-%d",
                "%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y"):
        try:
            original = datetime.strptime(value, fmt)
            return (original + timedelta(days=days)).strftime(fmt)
        except (ValueError, OverflowError):
            continue
    return "<DATE>"
