import json
from cev.chain import Chain
from cev.service import Service
from cev.config import ROOT

pointer=ROOT/'deployments/local.json';original=pointer.read_text()
results={}
def fresh():
    c=Chain();c.deploy(True);return Service(manifest=c.manifest)
try:
    s=fresh();v=[100000]*10;v[6]=145000;s.settle(0,v);s.pay(0,6,400,'scenario-g1-partial')
    assert s.c.functions.vaultCents().call()==400
    s.pay(0,6,400,'scenario-g1-partial');assert s.c.functions.vaultCents().call()==400
    results['G1']=s.export(ROOT/'evidence/scenario-g1.json')['verification']
    for yes in [7,8]:
        s=fresh();q=s.governance_demo(yes);assert q[2]==(4 if yes==8 else 3)
        assert s.governance_demo(yes)[2]==q[2]
        results[f'G4-{yes}']={'deployment':s.namespace,'status':q[2],'export':f'scenario-governance-{yes}.json'}
        s.export(ROOT/f'evidence/scenario-governance-{yes}.json')
    s=fresh();s.settle(0,v);s.propose_adjustment(0,6,140000,'Correct unpaid reading')
    for i in range(10):s.tx('vote',[1,i<8],i)
    deadline=s.c.functions.getProposal(1).call()[6]
    s.chain.w3.provider.make_request('evm_setNextBlockTimestamp',[deadline]);s.chain.w3.provider.make_request('evm_mine',[])
    s.tx('finalizeProposal',[1],0);s.tx('appendAdjustment',[1],10)
    assert s.c.functions.getMonth(0).call()[6][6]==-40000
    results['G5']=s.export(ROOT/'evidence/scenario-correction.json')['verification']
    (ROOT/'evidence/local-scenarios.json').write_text(json.dumps({'ok':True,'scenarios':results},indent=2));print('G1, accepted/rejected governance and G5 evidence saved')
finally: pointer.write_text(original)
