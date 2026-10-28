"""Generate a separate private demo set without displaying keys or overwriting configuration."""
import json
from eth_account import Account
from cev.config import ROOT,SECRETS
path=SECRETS/'sepolia-accounts.json'
if not path.exists():
    path.write_text(json.dumps([Account.create().key.hex() for _ in range(13)]))
accounts=[Account.from_key(k) for k in json.loads(path.read_text())]
members=SECRETS/'sepolia-members.json'
members.write_text(json.dumps([a.key.hex() for a in accounts[:10]]))
env=SECRETS/'sepolia.env'
if not env.exists(): env.write_text('\n'.join(['CEV_NETWORK=sepolia','CEV_SEPOLIA_RPC_URL=',f'CEV_MEMBER_KEYS_FILE={members.as_posix()}']+[f'CEV_{role}_PRIVATE_KEY={a.key.hex()}' for role,a in zip(['ORACLE','PAYMENT','KEEPER'],accounts[10:])])+'\n')
public={'status':'SEPOLIA_PENDING','reason':'Configure HTTPS RPC; fund the thirteen separate demo signers with faucet test ETH. No public deployment attempted without funded credentials.','addresses':{**{f'H{i+1:02}':a.address for i,a in enumerate(accounts[:10])},**{r:a.address for r,a in zip(['oracle','paymentRecorder','keeper'],accounts[10:])}},'privateConfig':'.local/secrets/sepolia.env','resume':'.\\scripts\\run-sepolia.ps1'}
(ROOT/'evidence/sepolia-pending.json').write_text(json.dumps(public,indent=2)); print(json.dumps(public,indent=2))
