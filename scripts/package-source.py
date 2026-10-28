"""Package an explicit source/evidence allowlist, excluding all private operational files."""
import json
import zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=root.parent/'output/community-energy-vault-prototype.zip'
files=[]
for name in ['README.md','AGENTS.md','.env.example','.gitignore','hardhat.config.ts','package.json','package-lock.json','pyproject.toml','requirements.lock']:
    files.append(root/name)
for directory in ['src','contracts','test','tests','app','config','scripts','docs','deployments','evidence']:
    for p in (root/directory).rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and p.name!='python-integration.xml':files.append(p)
files.append(root/'artifacts/CommunityEnergyVault.json')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for p in files:
        relative=p.relative_to(root)
        assert '.local' not in relative.parts and '.env'!=relative.name and p.suffix not in ('.raw','.sqlite3')
        z.write(p,Path('community-energy-vault')/relative)
print(json.dumps({'archive':str(out),'files':len(files),'bytes':out.stat().st_size}))
