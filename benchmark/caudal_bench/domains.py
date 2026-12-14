"""Topics the generator builds sessions from.

Every item in a domain has a different value for each attribute, so an answer
names exactly one item. Item names are made up, so the answering model cannot
know them from training.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Domain:
    key: str
    singular: str  # "car"
    plural: str  # "cars"
    attrs: dict[str, str]  # attribute key -> how a person says it
    items: dict[str, dict[str, str]]  # item name -> attribute values


DOMAINS: tuple[Domain, ...] = (
    Domain(
        key="car",
        singular="car",
        plural="cars",
        attrs={"price": "price", "range": "electric range", "seats": "number of seats"},
        items={
            "Velora X3": {"price": "$31,400", "range": "412 km", "seats": "5 seats"},
            "Corsine E": {"price": "$27,900", "range": "355 km", "seats": "4 seats"},
            "Tamaro GT": {"price": "$38,250", "range": "468 km", "seats": "7 seats"},
            "Mirela S": {"price": "$24,600", "range": "301 km", "seats": "2 seats"},
        },
    ),
    Domain(
        key="stroller",
        singular="stroller",
        plural="strollers",
        attrs={"price": "price", "weight": "weight", "fold": "folded size"},
        items={
            "Pebblo Lite": {"price": "$289", "weight": "6.1 kg", "fold": "44 x 25 cm"},
            "Nuvi Glide": {"price": "$415", "weight": "8.4 kg", "fold": "58 x 30 cm"},
            "Brisa Duo": {"price": "$532", "weight": "11.2 kg", "fold": "71 x 36 cm"},
            "Koala Trek": {"price": "$348", "weight": "7.3 kg", "fold": "50 x 28 cm"},
        },
    ),
    Domain(
        key="laptop",
        singular="laptop",
        plural="laptops",
        attrs={"price": "price", "battery": "battery life", "ram": "memory"},
        items={
            "Arkon 14": {"price": "$1,149", "battery": "14 hours", "ram": "16 GB"},
            "Nimbus Pro 16": {"price": "$1,890", "battery": "11 hours", "ram": "32 GB"},
            "Quill Air": {"price": "$899", "battery": "18 hours", "ram": "8 GB"},
            "Stratos 13": {"price": "$1,320", "battery": "9 hours", "ram": "24 GB"},
        },
    ),
    Domain(
        key="apartment",
        singular="apartment",
        plural="apartments",
        attrs={"price": "monthly rent", "size": "size", "commute": "commute time"},
        items={
            "Linden Court 4B": {"price": "$2,150 a month", "size": "68 m²", "commute": "25 minutes"},
            "Harbor Lofts 12": {"price": "$2,780 a month", "size": "81 m²", "commute": "12 minutes"},
            "Maple Row 7": {"price": "$1,890 a month", "size": "55 m²", "commute": "40 minutes"},
            "Cedar House 3A": {"price": "$2,430 a month", "size": "74 m²", "commute": "18 minutes"},
        },
    ),
    Domain(
        key="bike",
        singular="bike",
        plural="bikes",
        attrs={"price": "price", "weight": "weight", "gears": "number of gears"},
        items={
            "Ridgeline 29": {"price": "$1,240", "weight": "13.8 kg", "gears": "12 gears"},
            "Urbo Fold": {"price": "$760", "weight": "11.9 kg", "gears": "7 gears"},
            "Cirrus Road": {"price": "$2,050", "weight": "8.6 kg", "gears": "22 gears"},
            "Tandor Cargo": {"price": "$3,100", "weight": "29.5 kg", "gears": "9 gears"},
        },
    ),
    Domain(
        key="phoneplan",
        singular="phone plan",
        plural="phone plans",
        attrs={"price": "monthly price", "data": "data allowance", "contract": "contract length"},
        items={
            "Zest 20": {"price": "$22 a month", "data": "20 GB", "contract": "no contract"},
            "Orbit Unlimited": {"price": "$48 a month", "data": "unlimited data", "contract": "24 months"},
            "Pulse 50": {"price": "$35 a month", "data": "50 GB", "contract": "12 months"},
            "Lumo Family": {"price": "$79 a month", "data": "120 GB shared", "contract": "18 months"},
        },
    ),
    Domain(
        key="hotel",
        singular="hotel",
        plural="hotels",
        attrs={"price": "nightly rate", "distance": "distance to the centre", "rating": "guest rating"},
        items={
            "Casa Alba": {"price": "$142 a night", "distance": "0.8 km", "rating": "8.7 out of 10"},
            "Hotel Brume": {"price": "$219 a night", "distance": "2.4 km", "rating": "9.1 out of 10"},
            "Sorrel House": {"price": "$96 a night", "distance": "4.1 km", "rating": "7.9 out of 10"},
            "Palazzo Neri": {"price": "$305 a night", "distance": "0.3 km", "rating": "9.4 out of 10"},
        },
    ),
    Domain(
        key="espresso",
        singular="espresso machine",
        plural="espresso machines",
        attrs={"price": "price", "pressure": "pump pressure", "tank": "water tank size"},
        items={
            "Barista Uno": {"price": "$389", "pressure": "15 bar", "tank": "1.8 litres"},
            "Crema Duo": {"price": "$649", "pressure": "19 bar", "tank": "2.5 litres"},
            "Moka Mini": {"price": "$219", "pressure": "9 bar", "tank": "1.1 litres"},
            "Torre Pro": {"price": "$1,120", "pressure": "12 bar", "tank": "3.0 litres"},
        },
    ),
)

DOMAIN_BY_KEY = {d.key: d for d in DOMAINS}


def slug(name: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-").replace("--", "-")


def topic_id(domain: Domain) -> str:
    return f"topic:{domain.key}"


def item_id(domain: Domain, name: str) -> str:
    return f"{domain.key}:{slug(name)}"
