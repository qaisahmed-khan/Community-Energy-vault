import json
import os
from pathlib import Path
from dotenv import load_dotenv,dotenv_values

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')
LOCAL = ROOT / '.local'
SECRETS = LOCAL / 'secrets'
for p in (LOCAL, SECRETS, ROOT/'deployments', ROOT/'evidence'):
    p.mkdir(exist_ok=True, parents=True)
CONFIG = json.loads((ROOT/'config/demo.json').read_text())

def setting(name):
    return os.getenv(name) or dotenv_values(SECRETS/'sepolia.env').get(name,'')

def rpc(network):
    if network not in ('local', 'sepolia'):
        raise ValueError('WrongNetwork: only local and sepolia are supported')
    url = (os.getenv('CEV_LOCAL_RPC_URL') or 'http://127.0.0.1:8545') if network=='local' else setting('CEV_SEPOLIA_RPC_URL')
    if not url or (network=='sepolia' and not url.startswith('https://')):
        raise ValueError('Set CEV_SEPOLIA_RPC_URL to an HTTPS Sepolia endpoint')
    return url

def keys(network):
    from eth_account import Account
    if network=='local':
        # Hardhat disposable development mnemonic, never used for public testnets.
        Account.enable_unaudited_hdwallet_features()
        return [Account.from_mnemonic('test test test test test test test test test test test junk', account_path=f"m/44'/60'/0'/0/{i}") for i in range(13)]
    members = setting('CEV_MEMBER_KEYS_FILE')
    if not members:
        raise ValueError('Set CEV_MEMBER_KEYS_FILE and CEV_ORACLE/PAYMENT/KEEPER_PRIVATE_KEY')
    values = json.loads(Path(members).read_text())
    values += [setting(f'CEV_{role}_PRIVATE_KEY') for role in ('ORACLE','PAYMENT','KEEPER')]
    if len(values)!=13 or not all(values):
        raise ValueError('Thirteen Sepolia signer keys are required')
    accounts=[Account.from_key(k) for k in values]
    if len({a.address for a in accounts})!=13:
        raise ValueError('Thirteen distinct signers required')
    return accounts
