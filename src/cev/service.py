import hashlib
import json
import secrets
import uuid
import time
from pathlib import Path
from filelock import FileLock
from web3 import Web3
from .chain import Chain, hexstr
from .config import ROOT, SECRETS, CONFIG, LOCAL
from .models import Batch
from .storage import dumps, now,decimalize
from .accounting import charge, shares, GOLDEN
from .simulator import simulate, validate_hour

def request_id(intent): return bytes(Web3.keccak(text=intent))

class Service:
    def __init__(self,network='local',manifest=None):
        self.chain=Chain(network,manifest); self.c=self.chain.contract; self.store=self.chain.store
    @property
    def namespace(self): return self.chain.manifest['deployment_uuid']
    def tx(self,method,args,signer,intent=None):
        result=self.chain.send(method,args,signer,intent)
        return result
    def snapshot(self):
        self.chain.validate(); c=self.c; w=self.chain.w3
        # Pin all views to one block so concurrent UI reads cannot mix transitions.
        b=w.eth.get_block('latest')
        if self.chain.network=='sepolia': b=w.eth.get_block(b.number-1)
        call=lambda f:f.call(block_identifier=b.number)
        community=call(c.functions.getCommunity()); current=community[4]; nextp=community[6]
        invoices=[]; months=[]
        for p in range(nextp):
            m=call(c.functions.getMonth(p)); months.append(m)
            for h in range(10):
                v=call(c.functions.getInvoice(c.functions.invoiceId(p,h).call()))
                invoices.append({'period':p,'household':f'H{h+1:02}','chargeCents':v[3],'paidCents':v[4],'outstandingCents':v[3]-v[4]})
        years={str(y):call(c.functions.getYear(y)) for y in range(2027,current+1)}
        vault=call(c.functions.getVault())
        result={'deployment':self.namespace,'network':self.chain.network,'address':c.address,'block':b.number,'blockHash':hexstr(b.hash),'community':community,'rule':call(c.functions.getRule(community[7])),'vault':vault,'years':years,'months':months,'invoices':invoices,'proposal':call(c.functions.getProposal(community[8])) if community[8] else None}
        with self.store.db() as db:
            old=db.execute('SELECT blocknumber,blockhash FROM projections WHERE deployment=?',(self.namespace,)).fetchone()
            if old:
                try: matching=hexstr(w.eth.get_block(old[0]).hash)==old[1]
                except Exception: matching=False
                if not matching: db.execute('DELETE FROM chain_events WHERE deployment=?',(self.namespace,))
            # Rebuild bounded event history when checkpoint changed; event data contains no private traces.
            last=db.execute('SELECT MAX(blocknumber) FROM chain_events WHERE deployment=?',(self.namespace,)).fetchone()[0]
            start=(last+1) if last is not None else self.chain.manifest['blockNumber']
            from web3._utils.events import get_event_data
            events={hexstr(Web3.keccak(text=e['name']+'('+','.join(i['type'] for i in e['inputs'])+')')):e for e in self.chain.a['abi'] if e['type']=='event'}
            for lo in range(start,b.number+1,500):
                for log in w.eth.get_logs({'address':c.address,'fromBlock':lo,'toBlock':min(b.number,lo+499)}):
                    abi=events.get(hexstr(log.topics[0]))
                    if abi:
                        ev=get_event_data(w.codec,abi,log)
                        db.execute('INSERT OR REPLACE INTO chain_events VALUES(?,?,?,?,?,?,?)',(self.namespace,hexstr(log.transactionHash),log.logIndex,log.blockNumber,hexstr(log.blockHash),ev.event,dumps(decimalize(ev.args))))
            db.execute('INSERT OR REPLACE INTO projections VALUES(?,?,?,?)',(self.namespace,b.number,hexstr(b.hash),dumps(decimalize(result))))
        return result
    def simulate(self,year=2027,seed=150):
        data=simulate(year,seed); scenario=f'simulator-{year}-{seed}'
        path=SECRETS/f'{self.namespace}-{scenario}.json'; path.write_text(dumps(data))
        with self.store.db() as db:
            for r in data['hours']:
                db.execute('INSERT OR REPLACE INTO community_hours VALUES(?,?,?,?)',(self.namespace,scenario,r['timestamp'],dumps({k:v for k,v in r.items() if k not in ('demand','useWh')})))
                for h in range(10): db.execute('INSERT OR REPLACE INTO meter_hours VALUES(?,?,?,?,?,?)',(self.namespace,scenario,r['timestamp'],h,str(r['demand'][h]),str(r['useWh'][h])))
        return {'path':str(path),'hours':len(data['hours']),'monthly':data['monthly'],'source':'SIMULATOR'}
    def settle(self,period,values,source='GOLDEN_FIXTURE',intent=None,signer=10):
        with FileLock(str(SECRETS/'commitments.lock'),timeout=60):
            return self._settle(period,values,source,intent,signer)
    def _settle(self,period,values,source='GOLDEN_FIXTURE',intent=None,signer=10):
        values=Batch(period=period,useWh=values,source=source).validated_values()
        intent=intent or str(uuid.uuid4()); commit_path=SECRETS/f'{self.store.key(intent)}.commit.json'
        self.chain.validate()
        if commit_path.exists():
            payload=json.loads(commit_path.read_text()); canonical=payload['canonical']
            if canonical['period']!=period or canonical['useWh']!=values or canonical['source']!=source or canonical['deployment']!=self.namespace: raise ValueError('Intent batch differs')
        else:
            raw=dumps(values).encode()
            if source=='SIMULATOR':
                year=2027+period//12
                paths=list(SECRETS.glob(f'{self.namespace}-simulator-{year}-*.json'))
                if not paths: raise ValueError('Generate and validate hourly simulation first')
                data=json.loads(paths[-1].read_text())
                for r in data['hours']: validate_hour(r)
                if data['monthly'][str(period%12)]!=values: raise ValueError('Monthly vector differs from validated raw trace')
                raw=paths[-1].read_bytes()
            if source=='DEMO_GENERATOR':
                plan_path=LOCAL/'demo'/self.namespace/f'{2027+period//12}.json'
                if not plan_path.exists(): raise ValueError('Generate household readings first')
                plan=json.loads(plan_path.read_text())
                if plan['monthly'][period%12]!=values: raise ValueError('Readings differ from the saved demo plan')
            version=self.c.functions.activeRuleVersion().call()
            canonical={'schema':1,'deployment':self.namespace,'period':period,'expectedRuleVersion':version,'members':self.chain.manifest['members'],'useWh':values,'source':source,'simulatorHash':hashlib.sha256((ROOT/'src/cev/simulator.py').read_bytes()).hexdigest(),'configHash':hashlib.sha256(dumps(CONFIG).encode()).hexdigest(),'rawSha256':hashlib.sha256(raw).hexdigest()}
            if source=='DEMO_GENERATOR':
                canonical['generatorConfig']=plan['config']
                canonical['generatorCodeHash']=hashlib.sha256((ROOT/'src/cev/demo.py').read_bytes()).hexdigest()
            salt=secrets.token_bytes(32)
            payload={'canonical':canonical,'salt':salt.hex(),'hash':hexstr(Web3.keccak(salt+dumps(canonical).encode()))}
            commit_path.write_text(dumps(payload))
            with self.store.db() as db: db.execute('INSERT OR REPLACE INTO meter_batches VALUES(?,?,?,?,?)',(self.namespace,source,period,0,dumps({'hash':payload['hash'],'privatePath':str(commit_path),'validated':True})))
        return self.tx('settleMonth',[period,canonical['expectedRuleVersion'],values,bytes.fromhex(payload['hash'][2:]),request_id(intent)],signer,intent)
    def failed_attempt(self,target,amount=0):
        id=str(uuid.uuid4())
        with self.store.db() as db: db.execute('INSERT INTO payment_attempts VALUES(?,?,?,?)',(id,self.namespace,now(),dumps({'target':target,'amountCents':str(amount),'state':'FAILED','reason':'Simulated failure; no chain submission'})))
        return {'state':'FAILED','id':id}
    def pay(self,period,household,amount,intent=None,failed=False,signer=11):
        if type(amount)!=int or amount<=0: raise ValueError('Positive integer cents required')
        if failed: return self.failed_attempt(f'{period}:{household}',amount)
        intent=intent or str(uuid.uuid4()); invoice=self.c.functions.invoiceId(period,household).call()
        return self.tx('recordPayment',[invoice,amount,request_id(intent)],signer,intent)
    def prepare(self,year,intent=None,signer=12):
        pending=[r for r in self.store.intents(self.namespace) if r['state'] in ('DRAFT','VALIDATED','SIGNED','SUBMITTED','PENDING','MINED','UNKNOWN') and r['id']!=(self.store.key(intent) if intent else None)]
        if pending: raise ValueError('Reconcile unresolved intents before annual preparation')
        intent=intent or str(uuid.uuid4()); return self.tx('prepareAnnualClose',[year,request_id(intent)],signer,intent)
    def payout(self,year,household,intent=None,failed=False,signer=11):
        if failed: return self.failed_attempt(f'payout:{year}:{household}')
        intent=intent or str(uuid.uuid4()); return self.tx('recordPayout',[year,household,request_id(intent)],signer,intent)
    def close(self,year,intent=None,signer=12):
        intent=intent or str(uuid.uuid4()); return self.tx('finishAnnualClose',[year,request_id(intent)],signer,intent)
    def propose_rule(self,allowance,tariff,effective,reason,signer=0,intent=None):
        intent=intent or str(uuid.uuid4()); return self.tx('proposeRule',[allowance,tariff,effective,Web3.keccak(text=reason),request_id(intent)],signer,intent)
    def propose_adjustment(self,period,household,use,reason,signer=0,intent=None):
        intent=intent or str(uuid.uuid4()); return self.tx('proposeAdjustment',[period,household,use,Web3.keccak(text=f'{intent}:{use}'),Web3.keccak(text=reason),request_id(intent)],signer,intent)
    def verify(self):
        s=self.snapshot(); vault,reserved,available,receipts,payouts=s['vault']
        assert vault==receipts-payouts and 0<=reserved<=vault and available==vault-reserved
        assert sum(i['paidCents'] for i in s['invoices'])==receipts
        for i in s['invoices']: assert 0<=i['paidCents']<=i['chargeCents']
        for ystr,a in s['years'].items():
            y=int(ystr); credit=[0]*10
            for p in range((y-2027)*12,(y-2027)*12+a[1]):
                m=s['months'][p]; r=self.c.functions.getRule(m[2]).call()
                for h in range(10):
                    credit[h]+=r[1]-m[5][h]
                    inv=self.c.functions.getInvoice(self.c.functions.invoiceId(p,h).call()).call()
                    assert inv[3]==charge(m[5][h],r[1],r[2])
                    assert m[6][h]==r[1]-m[5][h]
            assert credit==list(a[2])
            if a[0]>=2:
                assert list(a[3])==[max(0,v) for v in credit]
                assert list(a[6])==shares(credit,a[4])
                assert sum(a[6])==a[5]
        positive_payouts=sum(a[6][h] for a in s['years'].values() for h in range(10) if a[7][h])
        assert payouts==positive_payouts
        assert reserved==sum(a[6][h] for a in s['years'].values() if a[0]==2 for h in range(10) if not a[7][h])
        return {'ok':True,'deployment':self.namespace,'block':s['block'],'vaultCents':vault,'reservedCents':reserved,'receiptsCents':receipts,'payoutsCents':payouts,'invariants':['cash conservation','reservation bounds','invoices','monthly arithmetic','annual credits','largest remainders','payout sums']}
    def demo(self):
        # Deterministic business intent IDs allow an interrupted annual route to resume.
        prefix=self.namespace+'-golden'
        for p in range(12):
            if not self.c.functions.getMonth(p).call()[0]: self.settle(p,GOLDEN,intent=f'{prefix}-month-{p}')
            for h in (3,4):
                inv=self.c.functions.getInvoice(self.c.functions.invoiceId(p,h).call()).call()
                if inv[3]>inv[4]: self.pay(p,h,inv[3]-inv[4],intent=f'{prefix}-receipt-{p}-{h}')
        a=self.c.functions.getYear(2027).call()
        if a[0]==1: self.prepare(2027,intent=f'{prefix}-prepare')
        a=self.c.functions.getYear(2027).call()
        assert list(a[2])==[240000,120000,0,-120000,-240000,0,0,0,0,0]
        assert list(a[6])==[4800,2400,0,0,0,0,0,0,0,0]
        for h in (0,1):
            if not a[7][h]: self.payout(2027,h,intent=f'{prefix}-payout-{h}')
        if self.c.functions.currentYear().call()==2027: self.close(2027,intent=f'{prefix}-close')
        result=self.verify(); assert result['receiptsCents']==7200 and result['payoutsCents']==7200
        self.export(ROOT/'evidence'/f'{self.chain.network}-golden-{self.namespace}.json')
        return result
    def governance_demo(self,yes=8):
        p=self.c.functions.nextPeriod().call(); id=self.c.functions.activeProposalId().call()
        if not id:
            previous=self.store.intent(self.namespace+'-gov-proposal')
            if previous and previous['state']=='CONFIRMED':
                receipt=self.chain.w3.eth.get_transaction_receipt(previous['hash'])
                emitted=self.c.events.ProposalCreated().process_receipt(receipt)
                if emitted:
                    old=self.c.functions.getProposal(emitted[0]['args']['id']).call()
                    if old[2] in (3,4):
                        if old[2]==4 and p==old[13]: self.settle(p,[100000]*10,intent=f'{self.namespace}-gov-month-{p}')
                        return old
            self.propose_rule(110000,25,p+1,'Demo rule',intent=self.namespace+'-gov-proposal')
            id=self.c.functions.activeProposalId().call()
        q=self.c.functions.getProposal(id).call(); effective=q[13]
        if q[2]==1:
            for i in range(10):
                if not self.c.functions.hasVoted(id,self.chain.accounts[i].address).call():
                    self.chain.send('vote',[id,i<yes],i,f'{self.namespace}-gov-vote-{id}-{i}',wait=self.chain.network=='local')
            if self.chain.network=='sepolia':
                for i in range(10):
                    intent=f'{self.namespace}-gov-vote-{id}-{i}'; record=self.store.intent(intent)
                    if record and record['state']!='CONFIRMED':
                        self.chain.w3.eth.wait_for_transaction_receipt(record['hash'],timeout=60)
            deadline=q[6]
            if self.chain.network=='local':
                self.chain.w3.provider.make_request('evm_setNextBlockTimestamp',[max(deadline,self.chain.w3.eth.get_block('latest').timestamp+1)]); self.chain.w3.provider.make_request('evm_mine',[])
            else:
                until=time.monotonic()+180
                while self.chain.w3.eth.get_block('latest').timestamp<deadline:
                    if time.monotonic()>until: raise ValueError('Deadline not yet observed; resume governance-demo')
                    time.sleep(3)
            self.tx('finalizeProposal',[id],0,f'{self.namespace}-gov-finalize-{id}')
        if yes>=8:
            nextp=self.c.functions.nextPeriod().call()
            while nextp<effective:
                self.settle(nextp,[100000]*10,intent=f'{self.namespace}-gov-month-{nextp}'); nextp+=1
            self.tx('activateRule',[id],0,f'{self.namespace}-gov-activate-{id}')
            self.settle(effective,[100000]*10,intent=f'{self.namespace}-gov-month-{effective}')
        return self.c.functions.getProposal(id).call()
    def export(self,path=None):
        snapshot=self.snapshot()
        # Decimal strings for arbitrary-width accounting integers in exported state.
        def public(v):
            if type(v)==int: return str(v)
            if isinstance(v,bytes): return hexstr(v)
            if isinstance(v,(list,tuple)): return [public(x) for x in v]
            if isinstance(v,dict): return {k:public(x) for k,x in v.items()}
            return v
        out={'manifest':self.chain.manifest,'snapshot':public(snapshot),'intents':self.store.intents(self.namespace),'verification':public(self.verify())}
        with self.store.db() as db:
            out['events']=[{'txHash':r[0],'event':r[1],'payload':json.loads(r[2])} for r in db.execute('SELECT tx,name,payload FROM chain_events WHERE deployment=? ORDER BY blocknumber,logindex',(self.namespace,))]
        if path: Path(path).write_text(dumps(out))
        return out
