"""Manual verified USD/EUR rate; never invent live exchange rates."""
from decimal import Decimal, InvalidOperation

def to_eur(price,currency,usd_to_eur=None):
    try: value=Decimal(str(price))
    except (InvalidOperation,TypeError): return None
    curr=str(currency or '').upper().strip()
    if curr=='EUR': return value
    if curr=='USD':
        if usd_to_eur is None: return None
        rate=Decimal(str(usd_to_eur))
        if rate<=0: raise ValueError('USD/EUR rate must be positive')
        return value*rate
    return None
