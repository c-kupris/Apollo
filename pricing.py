# pricing.py

"""
Backend-owned pricing definitions.
DO NOT duplicate these in the frontend or webhook logic.
"""

TOKEN_PACKS = {
    "pack_10": {
        "tokens": 10,
        "price_cents": 1000,
        "name": "10 Tokens"
    },
    "pack_25": {
        "tokens": 25,
        "price_cents": 2200,
        "name": "25 Tokens"
    }
}
