import assert from 'node:assert/strict';
import { describe,it } from 'node:test';
import { network } from 'hardhat';
import { keccak256,toHex,zeroAddress } from 'viem';

const id=(s:string)=>keccak256(toHex(s));
const uses=[80000n,90000n,100000n,110000n,120000n,100000n,100000n,100000n,100000n,100000n];
async function fixture(){
  const conn=await network.create(); const {viem}=conn;
  const wallets=await viem.getWalletClients(); const pub=await viem.getPublicClient();
  const args=[wallets.slice(0,10).map(w=>w.account.address),...wallets.slice(10,13).map(w=>w.account.address),2027] as const;
  const c=await viem.deployContract('CommunityEnergyVault',args);
  const write=async(name:string,args:any[],who:number)=>{const hash=await (c.write as any)[name](args,{account:wallets[who].account}); const r=await pub.waitForTransactionReceipt({hash}); assert.equal(r.status,'success'); return r;};
  const settle=(p:number,v=uses)=>write('settleMonth',[p,1,v,id('batch'+p),id('settle'+p)],10);
  const advance=async()=>{const q:any=await c.read.getProposal([await c.read.activeProposalId()]); await conn.provider.request({method:'evm_setNextBlockTimestamp',params:[Number(q.deadline)]}); await conn.provider.request({method:'evm_mine',params:[]});};
  const approve=async(n=8)=>{const q=await c.read.activeProposalId(); for(let i=0;i<10;i++) await write('vote',[q,i<n],i); await advance(); await write('finalizeProposal',[q],0); return q;};
  return {conn,viem,wallets,pub,c,write,settle,advance,approve,args};
}

describe('CommunityEnergyVault real EVM',()=>{
  it('constructor identities, defaults, unknown year and invalid constructors',async()=>{
    const f=await fixture(); assert.equal(await f.c.read.currentYear(),2027); assert.equal((await f.c.read.getYear([2030])).status,0);
    for(const args of [[Array(10).fill(zeroAddress),...f.args.slice(1)],[Array(10).fill(f.wallets[0].account.address),...f.args.slice(1)],[f.args[0],f.args[1],f.args[1],f.args[3],2027],[...f.args.slice(0,4),2026]]) await assert.rejects(async()=>f.viem.deployContract('CommunityEnergyVault',args as any));
    assert.deepEqual(await f.c.read.getVault(),[0n,0n,0n,0n,0n]);
  });
  it('ABI has exactly the eleven approved mutation routes and no payable route',async()=>{
    const {c}=await fixture(); const writes=c.abi.filter((a:any)=>a.type==='function'&&a.stateMutability!=='view'&&a.stateMutability!=='pure').map((a:any)=>a.name).sort();
    assert.deepEqual(writes,['activateRule','appendAdjustment','finalizeProposal','finishAnnualClose','prepareAnnualClose','proposeAdjustment','proposeRule','recordPayment','recordPayout','settleMonth','vote'].sort());
    assert.ok(c.abi.every((a:any)=>a.stateMutability!=='payable'));
  });
  it('every mutation rejects a funded outsider, preserving complete community/vault state',async()=>{
    const {c,write}=await fixture(); const before=[await c.read.getCommunity(),await c.read.getVault()];
    const calls:any[]=[['settleMonth',[0,1,uses,id('b'),id('o')]],['recordPayment',[id('i'),1n,id('r')]],['prepareAnnualClose',[2027,id('p')]],['recordPayout',[2027,0,id('q')]],['finishAnnualClose',[2027,id('f')]],['proposeRule',[100000n,20,1,id('why'),id('pr')]],['proposeAdjustment',[0,0,90000n,id('c'),id('why'),id('pa')]],['vote',[1n,true]],['finalizeProposal',[1n]],['activateRule',[1n]],['appendAdjustment',[1n]]];
    for(const [name,args] of calls) {await assert.rejects(async()=>write(name,args,13),/Unauthorized|0x82b42900/); assert.deepEqual([await c.read.getCommunity(),await c.read.getVault()],before);}
  });
  it('G1 partial receipt, duplicate/overpayment, rounding and atomic invalid batch',async()=>{
    const {c,write,settle}=await fixture(); const v=Array(10).fill(100000n); v[6]=145000n; v[0]=100025n;
    const bad=[...v]; bad[9]=5000001n;
    await assert.rejects(async()=>settle(0,bad)); assert.equal((await c.read.getMonth([0])).settled,false);
    await settle(0,v); const invoice=await c.read.invoiceId([0,6]);
    assert.equal((await c.read.getMonth([0])).signedCreditWh[6],-45000n);
    assert.equal((await c.read.getInvoice([await c.read.invoiceId([0,0])])).chargeCents,1n);
    await write('recordPayment',[invoice,400n,id('partial')],11);
    assert.equal((await c.read.getInvoice([invoice])).paidCents,400n); assert.equal(await c.read.vaultCents(),400n);
    await assert.rejects(async()=>write('recordPayment',[invoice,400n,id('partial')],11));
    await assert.rejects(async()=>write('recordPayment',[invoice,501n,id('over')],11));
    await assert.rejects(async()=>write('recordPayment',[invoice,0n,id('zero')],11));
    await write('recordPayment',[invoice,500n,id('rest')],11);
    await assert.rejects(async()=>settle(0)); await assert.rejects(async()=>settle(2)); assert.equal(await c.read.vaultCents(),900n);
  });
  it('G2 reserves exact annual shares, receipt freeze, payouts once and opens next year',async()=>{
    const {c,write,settle}=await fixture();
    await assert.rejects(async()=>write('prepareAnnualClose',[2027,id('early')],12));
    for(let p=0;p<12;p++){await settle(p); for(const [h,amt] of [[3,200n],[4,400n]] as const) await write('recordPayment',[await c.read.invoiceId([p,h]),amt,id(`r${p}-${h}`)],11);}
    assert.equal(await c.read.vaultCents(),7200n);
    await write('prepareAnnualClose',[2027,id('prep')],12);
    const a=await c.read.getYear([2027]); assert.deepEqual(a.netCreditWh,[240000n,120000n,0n,-120000n,-240000n,0n,0n,0n,0n,0n]); assert.deepEqual(a.allocations,[4800n,2400n,0n,0n,0n,0n,0n,0n,0n,0n]);
    await assert.rejects(async()=>write('finishAnnualClose',[2027,id('too')],12));
    await assert.rejects(async()=>write('recordPayment',[await c.read.invoiceId([0,3]),1n,id('frozen')],11));
    await assert.rejects(async()=>settle(12)); await assert.rejects(async()=>write('recordPayout',[2027,2,id('zero-share')],11));
    await write('recordPayout',[2027,0,id('pay1')],11); assert.equal(await c.read.reservedCents(),2400n);
    await assert.rejects(async()=>write('recordPayout',[2027,0,id('pay1again')],11));
    await write('recordPayout',[2027,1,id('pay2')],11); await write('finishAnnualClose',[2027,id('finish')],12);
    assert.equal(await c.read.currentYear(),2028); assert.deepEqual((await c.read.getYear([2028])).netCreditWh,Array(10).fill(0n)); assert.equal(await c.read.vaultCents(),0n); assert.equal((await c.read.getYear([2027])).status,3);
  });
  for(const yes of [7,8]) it(`G4 ${yes} yes votes and exact activation barrier`,async()=>{
    const {c,write,settle,approve}=await fixture();
    await write('proposeRule',[110000n,25,1,id('why'),id('pr')],0);
    await assert.rejects(async()=>write('finalizeProposal',[1n],0)); await assert.rejects(async()=>write('activateRule',[1n],0));
    await settle(0); await assert.rejects(async()=>settle(1));
    const q=await approve(yes);
    if(yes===8){await write('activateRule',[q],0); await write('settleMonth',[1,2,uses,id('b2'),id('s2')],10); assert.equal((await c.read.getMonth([1])).ruleVersion,2);}
    else {assert.equal(await c.read.activeProposalId(),0n); await settle(1);}
    assert.equal(await c.read.activeRuleVersion(),yes===8?2:1); await assert.rejects(async()=>write('finalizeProposal',[q],0));
  });
  it('G5 approved correction freezes target and uses original monthly rule',async()=>{
    const {c,write,settle,approve}=await fixture(); const v=Array(10).fill(100000n); v[6]=145000n; await settle(0,v);
    await write('proposeAdjustment',[0,6,140000n,id('correction'),id('why'),id('adjust')],0);
    await assert.rejects(async()=>write('recordPayment',[await c.read.invoiceId([0,6]),1n,id('locked')],11));
    await assert.rejects(async()=>write('appendAdjustment',[1n],10));
    await approve(); await write('appendAdjustment',[1n],10);
    const m=await c.read.getMonth([0]); assert.equal(m.acceptedUseWh[6],140000n); assert.equal(m.signedCreditWh[6],-40000n); assert.equal(m.revision,1);
    assert.equal((await c.read.getInvoice([await c.read.invoiceId([0,6])])).chargeCents,800n); await assert.rejects(async()=>write('appendAdjustment',[1n],10));
    await write('recordPayment',[await c.read.invoiceId([0,6]),1n,id('paid')],11);
    await assert.rejects(async()=>write('proposeAdjustment',[0,6,130000n,id('c'),id('w'),id('a2')],0));
  });
  it('duplicate ballots, deadline boundary, rule bounds and operator ballots',async()=>{
    const {c,write,conn}=await fixture();
    await assert.rejects(async()=>write('proposeRule',[1000001n,20,1,id('w'),id('bad')],0));
    await write('proposeRule',[100000n,20,1,id('w'),id('p')],0);
    await write('vote',[1n,true],0); await assert.rejects(async()=>write('vote',[1n,false],0)); await assert.rejects(async()=>write('vote',[1n,true],10));
    const q=await c.read.getProposal([1n]); await conn.provider.request({method:'evm_setNextBlockTimestamp',params:[Number(q.deadline)-1]}); await write('vote',[1n,true],1);
    await conn.provider.request({method:'evm_setNextBlockTimestamp',params:[Number(q.deadline)]}); await conn.provider.request({method:'evm_mine',params:[]}); await assert.rejects(async()=>write('vote',[1n,true],2)); await write('finalizeProposal',[1n],0); assert.equal((await c.read.getProposal([1n])).status,3);
  });
  it('zero eligible weights retain cash; old debts can pay in next OPEN year',async()=>{
    const {c,write,settle}=await fixture();
    for(let p=0;p<12;p++) await settle(p,Array(10).fill(110000n));
    const invoice=await c.read.invoiceId([0,0]); await write('recordPayment',[invoice,50n,id('receipt')],11);
    await write('prepareAnnualClose',[2027,id('p')],12); assert.equal((await c.read.getYear([2027])).distributionPoolCents,0n);
    await write('finishAnnualClose',[2027,id('f')],12); await write('recordPayment',[invoice,150n,id('late')],11);
    assert.equal(await c.read.vaultCents(),200n); assert.equal(await c.read.reservedCents(),0n);
  });
  it('on-chain largest remainders agree with G3 and ties favor H01',async()=>{
    for(const tie of [false,true]) {
      const {c,write,settle}=await fixture();const v=Array(10).fill(100000n);v[0]=tie?99999n:99940n;v[1]=tie?99999n:99960n;v[3]=105050n;
      for(let p=0;p<12;p++) await settle(p,v);
      await write('recordPayment',[await c.read.invoiceId([0,3]),tie?1n:101n,id('pool')],11);
      await write('prepareAnnualClose',[2027,id('prepare')],12);
      const a=await c.read.getYear([2027]);assert.equal(a.allocations[0],tie?1n:61n);assert.equal(a.allocations[1],tie?0n:40n);
    }
  });
  it('future January rule survives annual close and zero-pool close',async()=>{
    const {c,write,settle,approve}=await fixture();
    for(let p=0;p<11;p++) await settle(p,Array(10).fill(90000n));
    await write('proposeRule',[110000n,25,12,id('next January'),id('proposal')],0);await approve();await settle(11,Array(10).fill(90000n));
    await assert.rejects(async()=>write('activateRule',[1n],0));
    await write('prepareAnnualClose',[2027,id('p')],12);await write('finishAnnualClose',[2027,id('f')],12);await write('activateRule',[1n],0);
    assert.equal(await c.read.activeRuleVersion(),2);assert.equal((await c.read.getYear([2027])).distributionPoolCents,0n);
    await write('settleMonth',[12,2,uses,id('b12'),id('s12')],10);assert.equal((await c.read.getMonth([12])).ruleVersion,2);
  });
  it('correction reads historical version after activation and blocks annual preparation',async()=>{
    const {c,write,settle,approve}=await fixture();const v=Array(10).fill(100000n);v[6]=145000n;await settle(0,v);
    await write('proposeRule',[110000n,25,2,id('change'),id('p')],0);await approve();await settle(1);await write('activateRule',[1n],0);
    for(let p=2;p<12;p++)await write('settleMonth',[p,2,uses,id('b'+p),id('s'+p)],10);
    await write('proposeAdjustment',[0,6,140000n,id('correction'),id('why'),id('adjust')],0);
    await assert.rejects(async()=>write('prepareAnnualClose',[2027,id('locked')],12));await approve();await write('appendAdjustment',[2n],10);
    assert.equal((await c.read.getInvoice([await c.read.invoiceId([0,6])])).chargeCents,800n);
    await write('prepareAnnualClose',[2027,id('unlocked')],12);
  });
  it('zero operation IDs and direct ETH are rejected; namespaces remain independent',async()=>{
    const {c,write,wallets,pub}=await fixture();const zero=('0x'+'00'.repeat(32)) as `0x${string}`;
    await assert.rejects(async()=>write('settleMonth',[0,1,uses,id('b'),zero],10));
    await write('proposeRule',[100000n,20,1,id('why'),id('shared')],0);
    await write('settleMonth',[0,1,uses,id('b'),id('shared')],10);
    await assert.rejects(async()=>wallets[13].sendTransaction({to:c.address,value:1n}));assert.equal(await pub.getBalance({address:c.address}),0n);assert.equal(await c.read.vaultCents(),0n);
  });
});
