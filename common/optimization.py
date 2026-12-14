from decimal import Decimal

def scenario(base, percent):
    base, percent = Decimal(str(base)), Decimal(str(percent))
    if base < 0 or not 0 <= percent <= 100:
        raise ValueError('Invalid scenario inputs')
    return (base * percent / 100).quantize(Decimal('0.01'))

def growth(current, previous):
    return (current-previous)/previous*100 if previous > 0 else None
