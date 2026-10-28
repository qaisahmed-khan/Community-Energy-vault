import pytest
from hypothesis import given, strategies as st
from cev.accounting import charge,shares
from cev.models import Batch,validate_households
from cev.simulator import dispatch,simulate

def test_golden_rounding():
    assert charge(145000)==900
    assert charge(100025)==1
    assert shares([60,40]+[0]*8,101)==[61,40]+[0]*8
    assert shares([1]*10,1)==[1]+[0]*9
    assert shares([0]*10,900)==[0]*10
    assert shares([1]*10,0)==[0]*10

@given(st.lists(st.integers(0,5000000),min_size=10,max_size=10),st.integers(0,10**15))
def test_share_sum(weights,pool):
    result=shares(weights,pool)
    assert sum(result)==(pool if sum(weights) else 0)
    for i,w in enumerate(weights):
        assert result[i]>=0
        if not w: assert result[i]==0

@given(st.integers(0,4999999))
def test_monotonic(x): assert charge(x+1)>=charge(x)

@given(st.lists(st.integers(0,1000),min_size=10,max_size=10),st.integers(0,8000),st.integers(0,40000))
def test_physics(d,pv,battery): dispatch(d,pv,battery)

@pytest.mark.parametrize('value',[-1,1.5,True,float('nan'),float('inf'),5000001])
def test_invalid(value):
    with pytest.raises(Exception): Batch(period=0,useWh=[value]+[100000]*9).validated_values()

def test_missing_and_duplicate():
    with pytest.raises(ValueError): validate_households([{'household':'H01','useWh':1}]*10)
    with pytest.raises(Exception): Batch(period=0,useWh=[1]*9)

def test_dispatch_boundaries():
    for d,pv,b in [([0]*10,0,0),([0]*10,8000,40000),([100]*10,0,0),([100]*10,0,40000)]: dispatch(d,pv,b)

def test_simulation_determinism_and_leap():
    a=simulate(); b=simulate(); assert a==b and len(a['hours'])==8760
    assert a['hours'][743]['batteryEnd']==a['hours'][744]['batteryStart']
    assert len(simulate(2028)['hours'])==8784
