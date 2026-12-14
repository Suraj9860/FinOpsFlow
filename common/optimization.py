from decimal import Decimal

def scenario(base, percent):
    base, percent = Decimal(str(base)), Decimal(str(percent))
    if base < 0 or not 0 <= percent <= 100:
        raise ValueError('Invalid scenario inputs')
    return (base * percent / 100).quantize(Decimal('0.01'))

def growth(current, previous):
    return (current-previous)/previous*100 if previous > 0 else None

def recommendation(service):
    name = service.lower()
    if any(x in name for x in ('storage','blob','s3')):
        return 'Review object age, access frequency, lifecycle policies and retrieval charges.'
    if any(x in name for x in ('sql','rds','database')):
        return 'Review database utilization, query efficiency, storage and replica requirements.'
    if any(x in name for x in ('network','cloudfront','cdn')):
        return 'Review traffic, egress routes, caching and regional transfer pricing.'
    if any(x in name for x in ('bigquery','analytics')):
        return 'Review scanned bytes, partitioning, query frequency and pricing model.'
    if any(x in name for x in ('lambda','functions','cloud run')):
        return 'Review invocation counts, execution duration, memory and concurrency.'
    if any(x in name for x in ('ec2','virtual machines','compute engine')):
        return 'Review CPU and memory utilization, instance sizing and commitment eligibility.'
    return 'Review usage metrics, demand and contractual pricing before changing capacity.'

def priority_band(share):
    if share >= 10: return 'High'
    if share >= 5: return 'Medium'
    return 'Low'
