"""Exact, readable yearly settlement figures; the contract remains authoritative."""
from fractions import Fraction
from .accounting import shares

def annual_summary(state, year):
    record=state['years'][str(year)]
    prepared=record[0]>=2
    weights=list(record[3]) if prepared else [max(0,v) for v in record[2]]
    available=record[4] if prepared else state['vault'][2]
    pool=record[5] if prepared else (available if sum(weights) else 0)
    allocations=list(record[6]) if prepared else shares(weights,pool)
    total_wh=sum(weights)
    # One displayed energy credit is one kWh; storage remains exact integer Wh.
    value=Fraction(pool*10,total_wh) if total_wh else None
    rows=[]
    for h in range(10):
        total_use=sum(m[5][h] for m in state['months'] if m[1]//12==year-2027)
        rows.append({'household':f'H{h+1:02}','useWh':total_use,'netCreditWh':record[2][h],
                     'positiveCreditWh':weights[h],'payoutCents':allocations[h],
                     'paid':bool(record[7][h]),'share':Fraction(weights[h],total_wh) if total_wh else Fraction(0)})
    return {'year':year,'status':record[0],'months':record[1],'availableCents':available,
            'poolCents':pool,'totalPositiveWh':total_wh,'eurosPerCredit':value,
            'allocations':allocations,'rows':rows,'snapshot':prepared}
