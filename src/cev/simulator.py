from datetime import datetime, timedelta, timezone
import numpy as np
from .accounting import shares

SHAPE=[0,0,0,0,0,0,0,100,300,550,800,950,1000,950,800,550,300,100,0,0,0,0,0,0]
SEASON=[400,500,650,800,950,1000,1000,900,750,600,450,350]
FACTORS=[45,55,65,75,85,115,125,135,145,155]

def dispatch(demands, generation, battery):
    demand=sum(demands)
    direct=min(generation,demand)
    surplus=generation-direct
    charge=min(surplus,5000,40000-battery)
    discharge=min(demand-direct,5000,battery) if not surplus else 0
    row={'pv':generation,'direct':direct,'charge':charge,'discharge':discharge,'imports':demand-direct-discharge,'exports':surplus-charge,'batteryStart':battery,'batteryEnd':battery+charge-discharge,'demand':demands,'useWh':shares(demands,direct+discharge)}
    validate_hour(row)
    return row

def validate_hour(r):
    assert r['pv']+r['imports']+r['discharge']==sum(r['demand'])+r['charge']+r['exports']
    assert r['batteryEnd']==r['batteryStart']+r['charge']-r['discharge']
    assert 0<=r['batteryStart']<=40000 and 0<=r['batteryEnd']<=40000
    assert 0<=r['charge']<=5000 and 0<=r['discharge']<=5000
    assert not (r['charge'] and r['discharge'])
    assert sum(r['useWh'])==r['direct']+r['discharge']
    assert all(0<=a<=d for a,d in zip(r['useWh'],r['demand']))

def simulate(year=2027,seed=150,years=1):
    rng=np.random.Generator(np.random.PCG64(seed))
    t=datetime(year,1,1,tzinfo=timezone.utc); end=datetime(year+years,1,1,tzinfo=timezone.utc)
    battery=20000; hours=[]; monthly={}
    while t<end:
        d=[int(rng.integers(100,351))*f//100 for f in FACTORS]
        generation=8000*SHAPE[t.hour]*SEASON[t.month-1]//1000000
        r=dispatch(d,generation,battery); r['timestamp']=t.isoformat(); battery=r['batteryEnd']
        p=12*(t.year-year)+t.month-1
        totals=monthly.setdefault(p,[0]*10)
        for i,v in enumerate(r['useWh']): totals[i]+=v
        hours.append(r); t+=timedelta(hours=1)
    return {'source':'SIMULATOR','seed':seed,'year':year,'hours':hours,'monthly':monthly}
