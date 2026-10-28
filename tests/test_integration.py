import json
import uuid
from concurrent.futures import ThreadPoolExecutor
import pytest
from cev.chain import Chain
from cev.service import Service,request_id
from cev.config import ROOT
from cev.accounting import GOLDEN

@pytest.fixture
def service():
    c=Chain(); c.deploy(True)
    return Service(manifest=c.manifest)

def test_real_golden(service):
    result=service.demo(); assert result['ok'] and result['receiptsCents']==7200 and result['vaultCents']==0
    assert service.c.functions.currentYear().call()==2028
    # The same saved annual scenario is safely resumable.
    assert service.demo()['ok']

def test_g1_idempotency_concurrency_restart(service):
    v=[100000]*10;v[6]=145000; intent=str(uuid.uuid4())
    with ThreadPoolExecutor(2) as pool:
        futures=[pool.submit(service.settle,0,v,intent=intent) for _ in range(2)]
        results=[f.result() for f in futures]
    assert results[0]['transactionHash']==results[1]['transactionHash']
    receipt=str(uuid.uuid4()); service.pay(0,6,400,receipt)
    restarted=Service(manifest=service.chain.manifest); restarted.pay(0,6,400,receipt)
    assert restarted.c.functions.vaultCents().call()==400
    with pytest.raises(Exception): restarted.pay(0,6,501)
    assert restarted.verify()['ok']

def test_failed_simulations_and_projection_rebuild(service):
    service.settle(0,[145000]*10)
    assert service.pay(0,0,400,failed=True)['state']=='FAILED'
    assert service.c.functions.vaultCents().call()==0
    service.pay(0,0,400)
    with service.store.db() as db:
        db.execute('DELETE FROM projections WHERE deployment=?',(service.namespace,))
        db.execute('DELETE FROM chain_events WHERE deployment=?',(service.namespace,))
    assert service.verify()['receiptsCents']==400

def test_stale_deployment_and_wrong_chain(service,monkeypatch):
    m=dict(service.chain.manifest);m['runtimeHash']='wrong'
    stale=Service(manifest=m)
    with pytest.raises(ValueError,match='runtime'): stale.settle(0,GOLDEN)
    monkeypatch.setattr(service.chain,'network','sepolia')
    with pytest.raises(ValueError,match='WrongNetwork'): service.chain.network_check()

def test_recovery_after_signed_and_mined(service):
    intent=str(uuid.uuid4()); service.settle(0,GOLDEN,intent=intent)
    original=service.store.intent(intent)
    service.store.update(intent,state='SIGNED',receipt=None)
    new=Service(manifest=service.chain.manifest)
    assert new.chain._recover(new.store.intent(intent))['transactionHash']==original['hash']
    assert new.c.functions.getYear(2027).call()[1]==1

def test_simulator_through_service(service):
    sim=service.simulate(); assert sim['hours']==8760
    service.settle(0,sim['monthly'][0],source='SIMULATOR')
    assert service.verify()['ok']
    with pytest.raises(ValueError): service.settle(1,[0]*10,source='SIMULATOR')

def test_governance_and_adjustment(service):
    v=[100000]*10; v[6]=145000; service.settle(0,v)
    service.propose_adjustment(0,6,140000,'Correct input')
    with pytest.raises(Exception): service.pay(0,6,1)
    for i in range(10): service.tx('vote',[1,i<8],i)
    deadline=service.c.functions.getProposal(1).call()[6]
    service.chain.w3.provider.make_request('evm_setNextBlockTimestamp',[deadline]); service.chain.w3.provider.make_request('evm_mine',[])
    service.tx('finalizeProposal',[1],0); service.tx('appendAdjustment',[1],10)
    assert service.c.functions.getMonth(0).call()[6][6]==-40000
    assert service.verify()['ok']

def test_broadcast_failure_then_same_signed_recovery(service,monkeypatch):
    intent=str(uuid.uuid4()); send=service.chain.w3.eth.send_raw_transaction
    def fail(_): raise OSError('simulated unavailable RPC')
    monkeypatch.setattr(service.chain.w3.eth,'send_raw_transaction',fail)
    with pytest.raises(ValueError): service.settle(0,GOLDEN,intent=intent)
    record=service.store.intent(intent); assert record['state']=='UNKNOWN' and record['hash']
    monkeypatch.setattr(service.chain.w3.eth,'send_raw_transaction',send)
    with pytest.raises(ValueError,match='PENDING'): service.settle(0,GOLDEN,intent=intent)
    service.settle(0,GOLDEN,intent=intent)
    assert service.c.functions.getYear(2027).call()[1]==1

def test_receipt_timeout_then_restart(service,monkeypatch):
    from web3.exceptions import TimeExhausted
    intent=str(uuid.uuid4())
    def timeout(*args,**kwargs): raise TimeExhausted('test receipt timeout')
    monkeypatch.setattr(service.chain.w3.eth,'wait_for_transaction_receipt',timeout)
    with pytest.raises(TimeExhausted): service.settle(0,GOLDEN,intent=intent)
    assert service.store.intent(intent)['state']=='PENDING'
    restarted=Service(manifest=service.chain.manifest)
    restarted.settle(0,GOLDEN,intent=intent)
    assert restarted.c.functions.getYear(2027).call()[1]==1
    assert restarted.store.intent(intent)['state']=='CONFIRMED'

def test_reorg_invalidates_confirmed_receipt_and_rebuilds(service):
    service.settle(0,GOLDEN)
    snap=service.chain.w3.provider.make_request('evm_snapshot',[])['result']
    intent=str(uuid.uuid4()); service.pay(0,3,200,intent)
    assert service.snapshot()['vault'][0]==200
    service.chain.w3.provider.make_request('evm_revert',[snap])
    with pytest.raises(ValueError,match='UNKNOWN'): service.chain._recover(service.store.intent(intent))
    assert service.store.intent(intent)['state']=='UNKNOWN'
    assert service.verify()['vaultCents']==0

def test_failed_payout_and_concurrent_confirmation(service):
    for p in range(12):
        service.settle(p,GOLDEN)
        service.pay(p,3,200);service.pay(p,4,400)
    service.prepare(2027)
    assert service.payout(2027,0,failed=True)['state']=='FAILED'
    assert service.c.functions.reservedCents().call()==7200
    with pytest.raises(ValueError): service.pay(0,3,1)
    intent=str(uuid.uuid4())
    with ThreadPoolExecutor(2) as pool:
        out=list(pool.map(lambda _:service.payout(2027,0,intent),range(2)))
    assert out[0]['transactionHash']==out[1]['transactionHash']
    assert service.verify()['vaultCents']==2400

def test_private_export_and_persistent_ui_keys(service):
    service.settle(0,GOLDEN)
    out=json.dumps(service.export())
    assert 'salt' not in out and 'private_key' not in out and '.raw' not in out
    first=service.store.ui_request(service.namespace,'demo','payment')
    service.store.ui_done(service.namespace,'demo','payment')
    restarted=Service(manifest=service.chain.manifest)
    assert restarted.store.ui_request(service.namespace,'demo','payment')==(first[0],1)
    restarted.store.new_ui_requests(service.namespace,'demo')
    assert restarted.store.ui_request(service.namespace,'demo','payment')[0]!=first[0]

@pytest.mark.parametrize('yes',[7,8])
def test_real_governance_demo_and_resume(service,yes):
    q=service.governance_demo(yes)
    assert q[2]==(4 if yes==8 else 3)
    assert service.c.functions.activeRuleVersion().call()==(2 if yes==8 else 1)
    assert service.governance_demo(yes)[2]==q[2]
    if yes==8:
        assert service.c.functions.getMonth(0).call()[2]==1
        assert service.c.functions.getMonth(1).call()[2]==2

def test_request_ids_are_isolated_by_deployment(service):
    service.settle(0,GOLDEN,intent='same-user-request')
    service.pay(0,3,100,intent='same-receipt-request')
    c=Chain();c.deploy(True); other=Service(manifest=c.manifest)
    other.settle(0,GOLDEN,intent='same-user-request')
    other.pay(0,3,100,intent='same-receipt-request')
    assert other.c.functions.vaultCents().call()==100
    assert service.c.functions.vaultCents().call()==100
    assert service.store.intent('same-user-request')['deployment']!=other.store.intent('same-user-request')['deployment']
