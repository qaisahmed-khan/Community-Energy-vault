"""Presenter controls for synthetic household use, backed by the existing real ledger."""
import json
from calendar import month_name
from decimal import Decimal
import numpy as np
from filelock import FileLock
from .config import LOCAL
from .models import Batch
from .presentation import annual_summary
from .storage import dumps

PRESETS={
    'Mixed households':[80000,90000,100000,110000,120000,75000,105000,85000,125000,95000],
    'Clear payout example':[80000,90000,100000,110000,120000,100000,100000,100000,100000,100000],
    'Mostly low usage':[60000,70000,80000,90000,95000,65000,85000,75000,105000,115000],
    'Mostly high usage':[90000,95000,100000,105000,110000,120000,125000,130000,140000,150000],
    'Everyone uses the allowance':[100000]*10,
}

def wh(kwh):
    amount=Decimal(str(kwh))*1000
    if not amount.is_finite() or amount!=amount.to_integral_value() or not 0<=amount<=5000000:
        raise ValueError('Energy must be 0–5,000 kWh, in steps of 0.001 kWh')
    return int(amount)

def generate_months(base_wh,seed=150,variation=15,scale=100,seasonal=False):
    Batch(period=0,useWh=base_wh,source='DEMO_GENERATOR').validated_values()
    if type(seed)!=int or seed<0 or type(variation)!=int or not 0<=variation<=50 or type(scale)!=int or not 0<=scale<=200:
        raise ValueError('Invalid generation controls')
    rng=np.random.Generator(np.random.PCG64(seed))
    factors=[110,105,100,95,90,85,85,90,100,105,110,115] if seasonal else [100]*12
    values=[]
    for factor in factors:
        month=[]
        for base in base_wh:
            jitter=int(rng.integers(100-variation,101+variation))
            # All stored and submitted values are integer Wh, never float money/energy.
            month.append(min(5000000,(base*scale*factor*jitter+500000)//1000000))
        values.append(month)
    return values

class Demo:
    def __init__(self,service):
        self.s=service
        self.folder=LOCAL/'demo'/service.namespace
        self.folder.mkdir(parents=True,exist_ok=True)
    def path(self,year): return self.folder/f'{year}.json'
    def plan(self,year):
        p=self.path(year)
        return json.loads(p.read_text()) if p.exists() else None
    def generate(self,year,base_wh,seed=150,variation=15,scale=100,seasonal=False):
        if year!=self.s.c.functions.currentYear().call(): raise ValueError('Generate readings for the current open year')
        if any(r['method']=='settleMonth' and r['state'] in ('DRAFT','VALIDATED','SIGNED','SUBMITTED','MINED','PENDING','UNKNOWN') for r in self.s.store.intents(self.s.namespace)):
            raise ValueError('Retry the pending monthly settlement before regenerating readings')
        monthly=generate_months(base_wh,seed,variation,scale,seasonal)
        with FileLock(str(self.folder/'plan.lock'),timeout=60):
            old=self.plan(year)
            for m in range(12):
                accepted=self.s.c.functions.getMonth((year-2027)*12+m).call()
                if accepted[0]: monthly[m]=list(accepted[5])
            data={'year':year,'source':'DEMO_GENERATOR','config':{'baseWh':base_wh,'seed':seed,'variation':variation,'scale':scale,'seasonal':seasonal},'monthly':monthly}
            if old:
                archive=self.folder/'history';archive.mkdir(exist_ok=True)
                import uuid
                (archive/f'{year}-{uuid.uuid4()}.json').write_text(dumps(old))
            self.path(year).write_text(dumps(data))
        return data
    def edit_month(self,year,month,values):
        if not 0<=month<12: raise ValueError('Month must be January–December')
        values=Batch(period=(year-2027)*12+month,useWh=values,source='DEMO_GENERATOR').validated_values()
        with FileLock(str(self.folder/'plan.lock'),timeout=60):
            if self.s.c.functions.getMonth((year-2027)*12+month).call()[0]: raise ValueError('Settled months are locked')
            previous=self.s.store.intent(f'simple-{year}-month-{month}')
            if previous and previous['state'] not in ('REJECTED','REVERTED'): raise ValueError('This month has a submitted request; retry its original readings')
            data=self.plan(year)
            if not data: raise ValueError('Generate readings first')
            data['monthly'][month]=values;self.path(year).write_text(dumps(data))
        return data
    def settle_month(self,year,month):
        if self.s.chain.network!='local': raise ValueError('Presenter automation is local only; use advanced tools for public signers')
        data=self.plan(year)
        if not data: raise ValueError('Generate readings first')
        p=(year-2027)*12+month
        results=[]
        accepted=self.s.c.functions.getMonth(p).call()
        if not accepted[0] and p!=self.s.c.functions.nextPeriod().call(): raise ValueError('Settle months in order, starting with January')
        previous_month=self.s.store.intent(f'simple-{year}-month-{month}')
        if not accepted[0] or previous_month:
            results.append(self.s.settle(p,data['monthly'][month],source='DEMO_GENERATOR',intent=f'simple-{year}-month-{month}'))
        else:
            existing=list(self.s.c.functions.getMonth(p).call()[5])
            if existing!=data['monthly'][month]: raise ValueError('Readings differ from the confirmed month')
        # Monthly demo = confirmed reading settlement + simulated full invoice collections.
        # These remain separate, separately signed EVM transactions and can resume safely.
        for h in range(10):
            inv=self.s.c.functions.getInvoice(self.s.c.functions.invoiceId(p,h).call()).call()
            intent=f'simple-{year}-receipt-{month}-{h}'
            previous=self.s.store.intent(intent)
            if inv[3]>inv[4] or previous:
                amount=int(json.loads(previous['args'])[1]) if previous else inv[3]-inv[4]
                results.append(self.s.pay(p,h,amount,intent=intent))
        return results
    def settle_remaining(self,year,progress=None):
        data=self.plan(year)
        if not data: raise ValueError('Generate readings first')
        for month in range(12):
            self.settle_month(year,month)
            if progress: progress(month+1,month_name[month+1])
    def finish_year(self,year):
        if self.s.chain.network!='local': raise ValueError('Presenter automation is local only')
        record=self.s.c.functions.getYear(year).call()
        if record[0]==3: return annual_summary(self.s.snapshot(),year)
        if record[1]!=12: raise ValueError('Settle all twelve months first')
        if record[0]==1:
            if self.plan(year): self.settle_remaining(year)
            self.s.prepare(year,intent=f'simple-{year}-prepare')
        record=self.s.c.functions.getYear(year).call()
        for h,amount in enumerate(record[6]):
            if amount>0 and not record[7][h]: self.s.payout(year,h,intent=f'simple-{year}-payout-{h}')
        self.s.close(year,intent=f'simple-{year}-close')
        self.s.verify()
        return annual_summary(self.s.snapshot(),year)
