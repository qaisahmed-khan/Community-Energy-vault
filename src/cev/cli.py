import argparse
import json
import sys
import platform
from .config import ROOT
from .storage import dumps

def main():
    p=argparse.ArgumentParser(description='Community Energy Vault (simulated euros)')
    sub=p.add_subparsers(dest='command',required=True)
    for cmd in ('doctor','deploy','demo','verify','simulate','settle-month','pay','annual-prepare','annual-payouts','annual-close','governance-demo','export'):
        s=sub.add_parser(cmd); s.add_argument('--network',choices=['local','sepolia'],default='local')
        if cmd in ('deploy','demo'): s.add_argument('--fresh',action='store_true')
        if cmd=='demo': s.add_argument('--scenario',choices=['golden'],default='golden')
        if cmd in ('simulate','annual-prepare','annual-payouts','annual-close'): s.add_argument('--year',type=int,default=2027)
        if cmd=='simulate': s.add_argument('--seed',type=int,default=150)
        if cmd in ('pay','settle-month'): s.add_argument('--period',type=int,required=True)
        if cmd=='settle-month':
            s.add_argument('--use-wh',required=True,help='JSON array of exactly ten integer Wh'); s.add_argument('--source',choices=['SIMULATOR','GOLDEN_FIXTURE'],default='GOLDEN_FIXTURE')
        if cmd in ('pay','annual-payouts'): s.add_argument('--household',type=int,help='0-9',required=True); s.add_argument('--failed',action='store_true')
        if cmd=='pay': s.add_argument('--amount',type=int,required=True,help='Positive integer cents')
        if cmd in ('pay','settle-month','annual-prepare','annual-payouts','annual-close'): s.add_argument('--intent',help='Stable UUID/request key for retries')
        if cmd=='governance-demo': s.add_argument('--yes',type=int,choices=[7,8],default=8)
        if cmd=='export': s.add_argument('--output',default=str(ROOT/'evidence/export.json'))
    a=p.parse_args()
    try:
        from .service import Service
        from .chain import Chain
        if a.command=='doctor':
            from importlib.metadata import version
            c=Chain(a.network); c.network_check()
            result={'python':platform.python_version(),'dependencies':{name:version(name) for name in ['web3','eth-account','streamlit','numpy','pandas','plotly','pydantic','python-dotenv','pytest','hypothesis']},'chainId':c.w3.eth.chain_id,'signers':len(c.accounts),'contract':bool(c.manifest),'secrets':'redacted'}
            if c.manifest: c.validate()
        elif a.command=='deploy': result=Chain(a.network).deploy(a.fresh)
        else:
            if a.command=='demo' and a.fresh: Chain(a.network).deploy(True)
            s=Service(a.network)
            match a.command:
                case 'demo': result=s.demo()
                case 'verify': result=s.verify()
                case 'simulate': result=s.simulate(a.year,a.seed)
                case 'settle-month': result=s.settle(a.period,json.loads(a.use_wh),a.source,a.intent)
                case 'pay': result=s.pay(a.period,a.household,a.amount,a.intent,a.failed)
                case 'annual-prepare': result=s.prepare(a.year,a.intent)
                case 'annual-payouts': result=s.payout(a.year,a.household,a.intent,a.failed)
                case 'annual-close': result=s.close(a.year,a.intent)
                case 'governance-demo': result=s.governance_demo(a.yes)
                case 'export': result=s.export(a.output)
        print(dumps(result))
    except Exception as e:
        print(dumps({'ok':False,'error':str(e) if isinstance(e,ValueError) else type(e).__name__}),file=sys.stderr); return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
