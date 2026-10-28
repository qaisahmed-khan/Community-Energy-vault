"""Run complete checks, retaining exact stdout/stderr and machine-readable results."""
import json
import os
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path

root=Path(__file__).resolve().parents[1]; os.chdir(root)
npm=['node',str(root/'.tools/npm/package/bin/npm-cli.js')] if (root/'.tools/npm/package/bin/npm-cli.js').exists() else ['npm.cmd' if os.name=='nt' else 'npm']
commands=[('build',npm+['run','build']),('contract-tests',npm+['test']),('python-tests',[sys.executable,'-m','pytest','-q','--tb=short','--junitxml=evidence/python-tests.xml']),('golden',[sys.executable,'-m','cev.cli','demo','--network','local','--scenario','golden','--fresh']),('doctor',[sys.executable,'-m','cev.cli','doctor']),('verify',[sys.executable,'-m','cev.cli','verify'])]
summary={'timestamp':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'node':subprocess.check_output(['node','--version'],text=True).strip(),'commands':[],'status':'INCOMPLETE'}
for name,cmd in commands:
    result=subprocess.run(cmd,text=True,capture_output=True,encoding='utf-8',errors='replace')
    (root/f'evidence/{name}.log').write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
    summary['commands'].append({'name':name,'command':cmd if name not in ('build','contract-tests') else ['npm','run','build'] if name=='build' else ['npm','test'],'exitCode':result.returncode})
    print(f'{name}: exit {result.returncode}',flush=True)
    (root/'evidence/local-summary.json').write_text(json.dumps(summary,indent=2))
    if result.returncode: sys.exit(result.returncode)
tree=ET.parse(root/'evidence/python-tests.xml'); suites=tree.getroot().findall('testsuite'); summary['pythonTests']={k:sum(int(s.get(k,0)) for s in suites) for k in ['tests','failures','errors','skipped']}
import re
summary['contractTests']=int(re.search(r'(\d+) passing', (root/'evidence/contract-tests.log').read_text()).group(1))
summary['manifest']=json.loads((root/'deployments/local.json').read_text())
summary['invariants']=json.loads((root/'evidence/verify.log').read_text().strip())
summary['status']='LOCAL_CHECKS_PASSED'
(root/'evidence/local-summary.json').write_text(json.dumps(summary,indent=2)); print(summary['status'])
