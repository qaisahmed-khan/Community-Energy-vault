"""Verify locked installs in new private directories without changing the live node."""
import json
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
target=root/'.local/rebuild-python'
venv.EnvBuilder(with_pip=False).create(target)
py=target/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
results=[]
def run(name,cmd,cwd=root):
    r=subprocess.run(cmd,cwd=cwd,text=True,capture_output=True,encoding='utf8',errors='replace')
    (root/f'evidence/clean-{name}.log').write_text(r.stdout+'\n'+r.stderr,encoding='utf8')
    results.append({'step':name,'exitCode':r.returncode});print(name,r.returncode,flush=True)
    (root/'evidence/clean-setup.json').write_text(json.dumps({'ok':all(x['exitCode']==0 for x in results),'steps':results},indent=2))
    if r.returncode: sys.exit(r.returncode)
run('python-lock',[sys.executable,'-m','pip','--python',str(py),'install','-r',str(root/'requirements.lock')])
run('python-project',[str(py),'-m','pip','install','--no-deps','--no-build-isolation','-e',str(root)])
run('python-import',[str(py),'-c','import cev,web3,streamlit,hypothesis;print("locked imports OK")'])
node=root/'.local/rebuild-node';node.mkdir(exist_ok=True)
for name in ['package.json','package-lock.json','hardhat.config.ts']:shutil.copyfile(root/name,node/name)
for name in ['contracts','test','scripts']:shutil.copytree(root/name,node/name,dirs_exist_ok=True)
npm=['node',str(root/'.tools/npm/package/bin/npm-cli.js')]
run('npm-ci',npm+['ci'],node)
run('contract-build',npm+['run','build'],node)
run('contract-tests',npm+['test'],node)
