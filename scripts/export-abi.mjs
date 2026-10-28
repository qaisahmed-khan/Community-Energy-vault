import fs from 'node:fs';
const p='artifacts/contracts/CommunityEnergyVault.sol/CommunityEnergyVault.json';
const a=JSON.parse(fs.readFileSync(p,'utf8'));
fs.writeFileSync('artifacts/CommunityEnergyVault.json',JSON.stringify(a,null,2));
const size=(a.deployedBytecode.length-2)/2;
if(size>24576) throw Error(`Runtime too large: ${size}`);
console.log(`Exported ABI; runtime ${size} bytes (limit 24576)`);
