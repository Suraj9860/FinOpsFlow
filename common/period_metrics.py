from datetime import timedelta
import math
import pandas as pd

def previous_window(start, end):
    return start - timedelta(days=(end-start).days+1), start-timedelta(days=1)

def growth_percent(current, baseline):
    if pd.isna(current) or pd.isna(baseline) or baseline<=0:
        return None
    result=float((current-baseline)/baseline*100)
    return result if math.isfinite(result) else None

def complete_months(monthly, start, end):
    return monthly[monthly.category.apply(lambda x: x.date()>=start and (x+pd.offsets.MonthEnd(0)).date()<=end)].sort_values('category')
