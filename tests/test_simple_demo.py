from decimal import Decimal
import pytest
from cev.chain import Chain
from cev.service import Service
from cev.demo import Demo,generate_months,PRESETS,wh
from cev.accounting import GOLDEN

@pytest.fixture
def demo():
    c=Chain();c.deploy(True)
    return Demo(Service(manifest=c.manifest))

def test_generation_controls_and_repeatability():
    assert generate_months(GOLDEN,variation=0)==[GOLDEN]*12
    a=generate_months(GOLDEN,seed=150,variation=30)
    assert a==generate_months(GOLDEN,seed=150,variation=30)
    assert a!=generate_months(GOLDEN,seed=151,variation=30)
    assert generate_months(GOLDEN,variation=0,scale=50)[0]==[v//2 for v in GOLDEN]
    assert generate_months(GOLDEN,variation=0,seasonal=True)[0][0]>generate_months(GOLDEN,variation=0,seasonal=True)[6][0]
    assert all(0<=v<=5000000 for m in generate_months([5000000]*10,scale=200,variation=50) for v in m)
    assert wh(Decimal('145.125'))==145125
    with pytest.raises(ValueError): wh(Decimal('0.0001'))
    with pytest.raises(Exception): generate_months([True]*10)

def test_controlled_year_and_locked_months(demo):
    demo.generate(2027,GOLDEN,variation=0)
    demo.settle_month(2027,0)
    assert demo.s.c.functions.vaultCents().call()==600
    demo.settle_month(2027,0)
    assert demo.s.c.functions.vaultCents().call()==600
    updated=demo.generate(2027,[50000]*10,variation=0)
    assert updated['monthly'][0]==GOLDEN and updated['monthly'][1]==[50000]*10
    with pytest.raises(ValueError,match='locked'): demo.edit_month(2027,0,[1]*10)
    with pytest.raises(ValueError,match='order'): demo.settle_month(2027,2)

def test_exact_final_settlement_and_retry(demo):
    demo.generate(2027,PRESETS['Clear payout example'],variation=0)
    demo.settle_remaining(2027)
    result=demo.finish_year(2027)
    assert result['poolCents']==7200 and result['totalPositiveWh']==360000
    assert result['allocations']==[4800,2400]+[0]*8
    assert result['status']==3 and result['rows'][0]['paid']
    assert demo.finish_year(2027)['allocations']==result['allocations']
    assert demo.s.verify()['vaultCents']==0

def test_custom_month_and_no_positive_credits(demo):
    demo.generate(2027,[110000]*10,variation=0)
    demo.edit_month(2027,0,[120000]*10)
    demo.settle_remaining(2027)
    result=demo.finish_year(2027)
    assert result['poolCents']==0 and result['eurosPerCredit'] is None
    assert demo.s.c.functions.vaultCents().call()>0

def test_monthly_timeout_recovers_without_double_payment(demo,monkeypatch):
    from web3.exceptions import TimeExhausted
    demo.generate(2027,GOLDEN,variation=0)
    original=demo.s.chain.w3.eth.wait_for_transaction_receipt
    calls=0
    def timeout_once(*args,**kwargs):
        nonlocal calls
        calls+=1
        if calls==2: raise TimeExhausted('simulated payment receipt timeout')
        return original(*args,**kwargs)
    monkeypatch.setattr(demo.s.chain.w3.eth,'wait_for_transaction_receipt',timeout_once)
    with pytest.raises(TimeExhausted): demo.settle_month(2027,0)
    demo.settle_month(2027,0)
    assert demo.s.c.functions.vaultCents().call()==600
    assert not [r for r in demo.s.store.intents(demo.s.namespace) if r['state']!='CONFIRMED']
