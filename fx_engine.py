"""Explicit dated FX quotes; never silently use guessed exchange rates."""
from decimal import Decimal, InvalidOperation
from datetime import date

def convert(price, from_currency, to_currency, rate, rate_date):
    a,b=from_currency.upper(),to_currency.upper()
    if a not in ('USD','EUR') or b not in ('USD','EUR'):raise ValueError('Only USD/EUR supported')
    try:
        value=Decimal(str(price)); fx=Decimal(str(rate))
        if not value.is_finite() or not fx.is_finite() or value<=0 or fx<=0:raise ValueError
    except (InvalidOperation,ValueError):raise ValueError('Invalid price or FX rate')
    date.fromisoformat(str(rate_date))
    # rate = EUR for 1 USD
    return value if a==b else value*fx if a=='USD' else value/fx
