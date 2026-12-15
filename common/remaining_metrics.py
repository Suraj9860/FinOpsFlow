import pandas as pd
import numpy as np

def telemetry(dates):
    dates=pd.to_datetime(dates)
    n=(dates-pd.Timestamp('2025-01-01')).days.to_numpy()
    active=20000+n*35+((n%7)-3)*180
    premium=(active*0.22).astype(int)
    return pd.DataFrame({'day':dates,'active':active,'premium':premium,'api_calls':active*42,'revenue':premium*2.5})

def allocate(costs, weights):
    if not weights or any(v<0 for v in weights.values()) or sum(weights.values())<=0: raise ValueError('Positive total weights required')
    shared=float(costs.get('Shared Services',0))
    result={k:float(v) for k,v in costs.items() if k!='Shared Services'}
    for k,v in weights.items(): result[k]=result.get(k,0)+shared*v/sum(weights.values())
    return result

def anomalies(frame, threshold=3):
    d=frame.sort_values('day').copy()
    prior=d.cost.shift(1).rolling(14,min_periods=14)
    d['baseline']=prior.mean(); d['sd']=prior.std(ddof=0)
    d['score']=(d.cost-d.baseline)/d.sd.replace(0,np.nan)
    d['flag']=(d.score>=threshold)|((d.sd==0)&(d.cost>d.baseline))
    return d
