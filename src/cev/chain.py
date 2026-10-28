import json
import os
import time
import uuid
import hashlib
from web3 import Web3
from eth_account import Account
from filelock import FileLock
from .config import ROOT, LOCAL, SECRETS, rpc, keys
from .storage import Store, dumps,decimalize

def artifact(): return json.loads((ROOT/'artifacts/CommunityEnergyVault.json').read_text())
def digest(x): return hashlib.sha256(x).hexdigest()
def hexstr(x): return Web3.to_hex(x)

class Chain:
    def __init__(self,network='local',manifest=None):
        self.network=network; self.w3=Web3(Web3.HTTPProvider(rpc(network),request_kwargs={'timeout':20}))
        self.store=Store(); self.accounts=keys(network); self.a=artifact()
        self.path=ROOT/'deployments'/f'{network}.json'
        self.manifest=manifest or (json.loads(self.path.read_text()) if self.path.exists() else None)
        self.store.deployment_uuid=self.manifest['deployment_uuid'] if self.manifest else None
        self.contract=self.w3.eth.contract(address=self.manifest['address'],abi=self.a['abi']) if self.manifest else None
    def network_check(self):
        expected=31337 if self.network=='local' else 11155111
        if self.w3.eth.chain_id!=expected: raise ValueError('WrongNetwork')
    def validate(self):
        self.network_check()
        if not self.manifest: raise ValueError('Deploy first')
        m=self.manifest
        if digest(dumps(self.a['abi']).encode())!=m['abiHash']: raise ValueError('Stale ABI')
        if hexstr(self.w3.eth.get_block(m['blockNumber']).hash)!=m['blockHash']: raise ValueError('Deployment checkpoint changed: node reset or reorg; reconcile or explicitly deploy --fresh')
        if digest(bytes(self.w3.eth.get_code(m['address'])))!=m['runtimeHash']: raise ValueError('Contract runtime mismatch')
        if self.network=='sepolia' and self.w3.eth.block_number<m['blockNumber']+1: raise ValueError('MINED deployment: awaiting second block')
    def deploy(self,fresh=False):
        self.network_check()
        if fresh and self.network!='local': raise ValueError('--fresh is local only')
        if self.manifest and not fresh:
            self.validate(); return self.manifest
        c=self.w3.eth.contract(abi=self.a['abi'],bytecode=self.a['bytecode'])
        deployer=Account.from_key(os.environ['CEV_DEPLOYER_PRIVATE_KEY']) if self.network=='sepolia' and os.getenv('CEV_DEPLOYER_PRIVATE_KEY') else self.accounts[12]
        f=c.constructor([a.address for a in self.accounts[:10]],*[a.address for a in self.accounts[10:]],2027)
        tx=f.build_transaction({'from':deployer.address,'nonce':self.w3.eth.get_transaction_count(deployer.address,'pending'),'chainId':self.w3.eth.chain_id})
        # Estimate deploy + conservative complete public route before spending test ETH.
        if self.network=='sepolia':
            gas_price=self.w3.eth.gas_price
            for i,a in enumerate(self.accounts):
                gas_need=14_000_000 if i==10 else 4_000_000 if i==11 else 2_000_000 if i==12 else 500_000
                if a.address==deployer.address: gas_need+=tx['gas']
                if self.w3.eth.get_balance(a.address)<gas_need*gas_price: raise ValueError(f'Insufficient Sepolia test ETH for {a.address}; estimated gas {gas_need}')
        signed=deployer.sign_transaction(tx); h=self.w3.eth.send_raw_transaction(signed.raw_transaction)
        r=self.w3.eth.wait_for_transaction_receipt(h,timeout=120)
        if r.status!=1: raise ValueError('Deployment reverted')
        m={'deployment_uuid':str(uuid.uuid4()),'network':self.network,'chainId':self.w3.eth.chain_id,'address':r.contractAddress,'txHash':hexstr(h),'blockNumber':r.blockNumber,'blockHash':hexstr(r.blockHash),'abiHash':digest(dumps(self.a['abi']).encode()),'bytecodeHash':digest(bytes.fromhex(self.a['bytecode'][2:])),'runtimeHash':digest(bytes(self.w3.eth.get_code(r.contractAddress))),'compiler':'0.8.28','optimizer':200,'evmVersion':'paris','viaIR':True,'members':[a.address for a in self.accounts[:10]],'operators':{k:a.address for k,a in zip(('oracle','paymentRecorder','keeper'),self.accounts[10:])}}
        self.path.write_text(json.dumps(m,indent=2)); (ROOT/'deployments'/f"{m['deployment_uuid']}.json").write_text(json.dumps(m,indent=2))
        self.manifest=m; self.contract=self.w3.eth.contract(address=r.contractAddress,abi=self.a['abi'])
        self.store.deployment_uuid=m['deployment_uuid']
        with self.store.db() as db: db.execute('INSERT INTO deployments VALUES(?,?)',(m['deployment_uuid'],dumps(m)))
        if self.network=='sepolia':
            until=time.monotonic()+60
            while self.w3.eth.block_number<r.blockNumber+1:
                if time.monotonic()>until: raise ValueError('MINED deployment saved; resume deploy after second block')
                time.sleep(2)
        return m
    def _recover(self,r):
        if r['state']=='CONFIRMED':
            saved=json.loads(r['receipt'])
            try: matching=hexstr(self.w3.eth.get_block(saved['blockNumber']).hash)==saved['blockHash']
            except Exception: matching=False
            if matching:
                return saved
            self.store.update(r['id'],state='UNKNOWN')
            raise ValueError('UNKNOWN: previously confirmed block changed; reconcile before retrying')
        if r['state'] in ('REVERTED','REJECTED'): raise ValueError(f"Intent {r['state']}; correct the input and create a new explicit request")
        if not r['hash']: return None
        try: receipt=self.w3.eth.get_transaction_receipt(r['hash'])
        except Exception:
            raw=SECRETS/f"{r['id']}.raw"
            if raw.exists():
                try: self.w3.eth.send_raw_transaction(bytes.fromhex(raw.read_text()))
                except Exception: pass
            self.store.update(r['id'],state='PENDING')
            raise ValueError('PENDING: retry this same intent after inclusion')
        if receipt.status!=1:
            self.store.update(r['id'],state='REVERTED'); raise ValueError('Transaction reverted')
        if self.network=='sepolia' and self.w3.eth.block_number<receipt.blockNumber+1:
            self.store.update(r['id'],state='MINED'); raise ValueError('MINED: awaiting second block')
        if self.w3.eth.get_block(receipt.blockNumber).hash!=receipt.blockHash:
            self.store.update(r['id'],state='UNKNOWN'); raise ValueError('UNKNOWN: receipt block changed')
        out={'transactionHash':hexstr(receipt.transactionHash),'blockNumber':receipt.blockNumber,'blockHash':hexstr(receipt.blockHash),'gasUsed':receipt.gasUsed,'status':receipt.status}
        self.store.update(r['id'],state='CONFIRMED',receipt=dumps(out)); return out
    def send(self,method,args,signer,intent_id=None,wait=True):
        self.validate()
        intent_id=self.store.key(intent_id or str(uuid.uuid4()))
        with FileLock(str(LOCAL/'service.lock'),timeout=60):
            old=self.store.intent(intent_id)
            if old:
                if old['deployment']!=self.manifest['deployment_uuid'] or old['method']!=method or old['args'] not in (dumps(args),dumps(decimalize(args))) or old['signer']!=self.accounts[signer].address: raise ValueError('Intent payload mismatch')
                recovered=self._recover(old)
                if recovered: return recovered
            else:
                # Do not sign new writes while an earlier signed intent needs reconciliation.
                for pending in self.store.intents(self.manifest['deployment_uuid']):
                    if pending['state'] in ('SIGNED','SUBMITTED','MINED','PENDING','UNKNOWN') and (wait or pending['signer']==self.accounts[signer].address):
                        self._recover(self.store.intent(pending['id']))
                with self.store.db() as db: db.execute('INSERT INTO tx_intents(id,deployment,signer,method,args,state) VALUES(?,?,?,?,?,?)',(intent_id,self.manifest['deployment_uuid'],self.accounts[signer].address,method,dumps(decimalize(args)),'DRAFT'))
            account=self.accounts[signer]
            try:
                f=getattr(self.contract.functions,method)(*args)
                tx=f.build_transaction({'from':account.address,'nonce':self.w3.eth.get_transaction_count(account.address,'pending'),'chainId':self.w3.eth.chain_id})
                self.store.update(intent_id,state='VALIDATED',nonce=str(tx['nonce']))
                signed=account.sign_transaction(tx)
                (SECRETS/f'{intent_id}.raw').write_text(signed.raw_transaction.hex())
                self.store.update(intent_id,state='SIGNED',hash=hexstr(signed.hash),attempts=1)
                self.w3.eth.send_raw_transaction(signed.raw_transaction)
                self.store.update(intent_id,state='SUBMITTED')
            except Exception as e:
                current=self.store.intent(intent_id)
                if current['state']=='SIGNED': self.store.update(intent_id,state='UNKNOWN',error=type(e).__name__)
                else: self.store.update(intent_id,state='REJECTED',error=type(e).__name__)
                message=type(e).__name__
                for error in self.a['abi']:
                    if error['type']=='error':
                        selector=hexstr(Web3.keccak(text=error['name']+'('+','.join(a['type'] for a in error['inputs'])+')'))[:10]
                        if selector.lower() in str(e).lower() or error['name'] in str(e): message=error['name']; break
                raise ValueError(f'{method} rejected: {message}; check signer, lifecycle and inputs') from None
            if not wait:
                return {'state':'SUBMITTED','transactionHash':hexstr(signed.hash),'intent':intent_id}
            try:
                receipt=self.w3.eth.wait_for_transaction_receipt(signed.hash,timeout=30)
                if self.network=='sepolia':
                    until=time.monotonic()+30
                    while self.w3.eth.block_number<receipt.blockNumber+1 and time.monotonic()<until: time.sleep(2)
                return self._recover(self.store.intent(intent_id))
            except Exception:
                current=self.store.intent(intent_id)
                if current['state'] not in ('REVERTED','MINED','UNKNOWN'): self.store.update(intent_id,state='PENDING')
                raise
