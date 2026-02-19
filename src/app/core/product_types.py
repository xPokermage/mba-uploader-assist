from __future__ import annotations

# UI label -> MBA product type key
PRODUCT_TYPES = [
    ("Standard T-Shirt", "TSHIRT_STANDARD", "t shirt"),
    ("Premium T-Shirt", "TSHIRT_PREMIUM", "premium t shirt"),
    ("V-Neck T-Shirt", "TSHIRT_V_NECK", "v neck t shirt"),
    ("Tank Top", "TANK_TOP", "tank top"),
    ("Long Sleeve", "TSHIRT_LONG_SLEEVE", "long sleeve shirt"),
    ("Raglan", "RAGLAN", "raglan shirt"),
    ("Sweatshirt", "SWEATSHIRT_CREWNECK", "sweatshirt"),
    ("Hoodie", "HOODIE_PULLOVER", "hoodie"),
    ("Zip Hoodie", "HOODIE_ZIP", "zip hoodie"),
    ("Mug", "MUG", "mug"),
    ("Tumbler", "TUMBLER", "tumbler"),
    ("Water Bottle", "WATER_BOTTLE", "water bottle"),
    ("Tote Bag", "TOTE_BAG", "tote bag"),
    ("Pillow", "PILLOW", "pillow"),
    ("iPhone Case", "IPHONE_CASE", "iphone case"),
    ("PopSocket", "POPSOCKET", "popsocket"),
    ("Baseball Hat", "BASEBALL_HAT", "baseball hat"),
    ("Trucker Hat", "TRUCKER_HAT", "trucker hat"),
]


def suffix_for_key(key: str) -> str:
    for _label, k, suffix in PRODUCT_TYPES:
        if k == key:
            return suffix
    return ""
