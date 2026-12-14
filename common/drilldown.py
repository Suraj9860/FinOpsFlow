"""Parameterized filters and positive-cost concentration metrics."""
DIMENSIONS = ('ServiceName', 'RegionName', 'BusinessUnit', 'ResourceId')

def narrow(context, dimension, values):
    if dimension not in DIMENSIONS:
        raise ValueError('Unsupported dimension')
    where, params, rev, currency = context
    if not values:
        return context
    return (where + ' AND ' + dimension + ' IN (' + ','.join('?' for _ in values) + ')', tuple(params) + tuple(values), rev, currency)

def concentration(costs, n=5):
    positive = sorted((float(x) for x in costs if x > 0), reverse=True)
    total = sum(positive)
    return 100 * sum(positive[:n]) / total if total else None
