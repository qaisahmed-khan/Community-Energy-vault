from fractions import Fraction
from cev.presentation import annual_summary

def state(status=1,pool=7200,credits=None):
    credits=credits if credits is not None else [240000,120000,0,-120000,-240000,0,0,0,0,0]
    weights=[max(0,v) for v in credits]
    allocations=[4800,2400]+[0]*8 if sum(weights) else [0]*10
    return {'vault':[0 if status==3 else pool,0,pool,7200,0],
            'years':{'2027':[status,12,credits,weights,pool,pool if sum(weights) else 0,allocations,[status==3]*10]},'months':[]}

def test_credit_value_and_household_payouts():
    result=annual_summary(state(),2027)
    assert result['totalPositiveWh']==360000
    assert result['eurosPerCredit']==Fraction(1,5)
    assert result['allocations']==[4800,2400]+[0]*8
    assert result['rows'][0]['share']==Fraction(2,3)

def test_closed_year_uses_its_snapshot_not_empty_live_vault():
    result=annual_summary(state(3),2027)
    assert result['poolCents']==7200 and result['eurosPerCredit']==Fraction(1,5)
    assert result['rows'][0]['paid']

def test_zero_credits_keep_money_without_division_by_zero():
    result=annual_summary(state(credits=[-1000]*10),2027)
    assert result['eurosPerCredit'] is None
    assert result['poolCents']==0 and result['availableCents']==7200
    assert result['allocations']==[0]*10
