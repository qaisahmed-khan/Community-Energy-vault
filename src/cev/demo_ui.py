"""Three-step presentation mode; every write goes through the real ledger service."""
from calendar import month_name
from decimal import Decimal, localcontext
import pandas as pd
import streamlit as st
from .accounting import charge
from .chain import Chain
from .service import Service
from .demo import Demo,PRESETS,wh
from .presentation import annual_summary

def money(cents): return f'€{Decimal(cents)/100:,.2f}'
def credits(value): return f'{Decimal(value)/1000:,.3f}'.rstrip('0').rstrip('.')
def credit_price(value):
    if value is None: return '—'
    with localcontext() as ctx:
        ctx.prec=28
        shown=f'{Decimal(value.numerator)/Decimal(value.denominator):.6f}'.rstrip('0').rstrip('.')
        whole,_,fraction=shown.partition('.')
        return '€'+whole+'.'+fraction.ljust(2,'0')

def perform(fn,message,next_step=None):
    try:
        with st.spinner(message): fn()
        st.session_state['simple_notice']=message+' — complete.'
        if next_step: st.session_state['next_simple_step']=next_step
        st.rerun()
    except Exception as e: st.error(str(e))

def render():
    st.markdown('''<style>.stApp{background:#f4f9fa}h1,h2,h3{color:#075c68}div[data-testid="stMetric"]{background:white;padding:16px;border-radius:12px;border-top:3px solid #009b96}</style>''',unsafe_allow_html=True)
    st.title('Community Energy Vault')
    st.write('**Generate household readings → settle each month → share the yearly vault.**')
    st.caption('Local blockchain demo · synthetic household energy use · simulated euro payments')
    try:
        s=Service('local');state=s.snapshot();demo=Demo(s)
    except Exception as e:
        st.error('The local blockchain is unavailable or its deployment needs attention.')
        st.code('.\\scripts\\run-local.ps1',language='powershell')
        with st.expander('Technical details'): st.write(str(e))
        return
    current=state['community'][4];years=[int(y) for y in state['years']]
    with st.sidebar:
        st.caption('The demo automatically signs and records each action on the local blockchain.')
        if st.button('Refresh',key='simple_refresh'): st.rerun()
        if st.button('Start a new demo',key='new_demo'):
            def start():
                Chain('local').deploy(True)
                st.session_state.pop('demo_year',None)
            perform(start,'Starting a separate demo','1. Generate readings')
        st.caption('A new demo creates a separate contract. Earlier evidence is retained.')
    year=st.selectbox('Accounting year',years,index=len(years)-1,key='demo_year')
    record=state['years'][str(year)];rule=state['rule'];plan=demo.plan(year)
    if notice:=st.session_state.pop('simple_notice',None): st.success(notice)
    st.info(f'Each household has a {credits(rule[1])} kWh monthly allowance. Using less earns credits; using more creates a bill at {rule[2]} cents/kWh. **1 credit = 1 kWh saved.**')
    a,b,c=st.columns(3)
    a.metric('Months settled',f'{record[1]} / 12')
    b.metric('Vault available now',money(state['vault'][2]))
    c.metric('Year status',{0:'Not started',1:'In progress',2:'Ready for payouts',3:'Paid and closed'}[record[0]])

    if next_step:=st.session_state.pop('next_simple_step',None): st.session_state['simple_steps']=next_step
    generation_tab,monthly_tab,yearly_tab=st.tabs(['1. Generate readings','2. Monthly settlement','3. Yearly payouts'],key='simple_steps',on_change='rerun')
    with generation_tab:
        st.header('1. Generate household energy use')
        st.write('Choose how much each household uses. Generate a repeatable year, then adjust any unsettled month.')
        if year==current and record[0]==1:
            preset=st.selectbox('Usage preset',list(PRESETS),key='usage_preset')
            with st.form('generation_controls'):
                st.caption('Average monthly use per household (kWh). These are simulated use readings, not solar generation.')
                values=[];cols=st.columns(5)
                for i,default in enumerate(PRESETS[preset]):
                    with cols[i%5]:
                        values.append(st.number_input(f'H{i+1:02} use (kWh)',min_value=0,max_value=5000,value=default//1000,step=5,key=f'base_{preset}_{i}'))
                scale=st.slider('Overall usage (%)',0,200,100,step=5,key='usage_scale')
                variation=st.slider('Random variation between months (%)',0,50,0 if preset=='Clear payout example' else 15,key=f'variation_{preset}')
                seed=st.number_input('Random seed (same seed = same readings)',0,1000000,150,key='generation_seed')
                seasonal=st.checkbox('Use more energy in winter and less in summer',False,key='seasonal_use')
                generate=st.form_submit_button('Generate household readings',type='primary')
            if generate: perform(lambda:demo.generate(year,[wh(v) for v in values],int(seed),int(variation),int(scale),seasonal),'Generating twelve monthly readings for every household','2. Monthly settlement')
            if record[1]: st.caption('Already settled months stay locked when you regenerate. Only future readings change.')
        if plan:
            frame=pd.DataFrame(plan['monthly'],columns=[f'H{i:02}' for i in range(1,11)],index=[month_name[i] for i in range(1,13)])/1000
            with st.expander('See all generated monthly readings (kWh)',expanded=False):
                st.dataframe(frame,width='stretch')
                st.bar_chart(frame,y_label='Household energy use (kWh)')
        elif record[0]==1: st.caption('Generate household readings to begin.')

    with monthly_tab:
        st.header('2. Settle the months')
        st.write('Calculate credits and bills, then collect those bills into the simulated vault. The contract confirms every result.')
        if plan and record[0]==1 and year==current and record[1]<12:
            month=record[1]
            st.subheader(f'Next month: {month_name[month+1]} {year}')
            use=plan['monthly'][month]
            rows=[{'Household':f'H{i+1:02}','Use (kWh)':v/1000,'Credits this month':(rule[1]-v)/1000,'Bill':money(charge(v,rule[1],rule[2]))} for i,v in enumerate(use)]
            st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
            with st.expander('Adjust this month before settling'):
                with st.form(f'edit_month_{year}_{month}'):
                    cols=st.columns(5);edited=[]
                    for i,v in enumerate(use):
                        with cols[i%5]: edited.append(st.number_input(f'H{i+1:02} this month (kWh)',min_value=0.0,max_value=5000.0,value=v/1000,step=1.0,key=f'edit_{s.namespace}_{year}_{month}_{i}'))
                    save=st.form_submit_button('Save monthly changes')
                if save: perform(lambda:demo.edit_month(year,month,[wh(v) for v in edited]),'Saving monthly changes')
            left,right=st.columns(2)
            with left:
                if st.button(f'Settle {month_name[month+1]}',type='primary',key='settle_next'):
                    perform(lambda:demo.settle_month(year,month),f'Settling {month_name[month+1]} and collecting its simulated payments')
            with right:
                if st.button('Settle all remaining months',key='settle_remaining'):
                    progress=st.progress(0,text='Starting monthly settlements')
                    perform(lambda:demo.settle_remaining(year,lambda n,name:progress.progress(n/12,text=f'{name} settled')),'Settling the remaining months','3. Yearly payouts')
        if record[1]:
            monthly_rows=[]
            for month in range(record[1]):
                p=(year-2027)*12+month;m=state['months'][p]
                inv=[v for v in state['invoices'] if v['period']==p]
                monthly_rows.append({'Month':month_name[month+1],'Use (kWh)':sum(m[5])/1000,'Positive monthly credits':sum(max(0,v) for v in m[6])/1000,'Bills':money(sum(v['chargeCents'] for v in inv)),'Collected':money(sum(v['paidCents'] for v in inv))})
            st.dataframe(pd.DataFrame(monthly_rows),hide_index=True,width='stretch')
            outstanding=[v for v in state['invoices'] if v['period']//12==year-2027 and v['outstandingCents']>0]
            if outstanding:
                st.warning('Some monthly payments still need confirmation. Retry collection before finishing the year.')
                if plan and record[0]==1 and st.button('Collect remaining monthly payments'):
                    perform(lambda:demo.settle_remaining(year),'Collecting the remaining simulated payments')
        else: st.caption('No months settled yet.')

    with yearly_tab:
        st.header('3. Final yearly settlement')
        summary=annual_summary(state,year)
        if record[1]<12: st.caption('Running preview: the final value is fixed after all twelve months are settled.')
        if summary['snapshot']: st.caption('Stored year-end figures remain visible after the vault has paid out.')
        cols=st.columns(3)
        cols[0].metric('Money to share',money(summary['poolCents']))
        cols[1].metric('Total positive credits',credits(summary['totalPositiveWh']))
        cols[2].metric('Value of one credit',credit_price(summary['eurosPerCredit']))
        if summary['totalPositiveWh']:
            st.markdown(f"**{money(summary['poolCents'])} ÷ {credits(summary['totalPositiveWh'])} positive credits = {credit_price(summary['eurosPerCredit'])} per credit**")
            st.write('Each household receives: **its positive credits × value per credit**. Negative balances receive no payout.')
            st.caption('Annual credits are the net of all monthly credits and overuse. Payouts use exact proportions with largest-remainder cent rounding. The displayed credit price is rounded for readability.')
        else: st.write('No positive annual credits: no money is distributed. Any vault balance is kept for a later year.')
        payout_rows=[]
        for row in summary['rows']:
            status='Paid' if row['paid'] else 'No payout' if not row['payoutCents'] else 'Ready to pay' if summary['snapshot'] else 'Preview'
            payout_rows.append({'Household':row['household'],'Yearly use (kWh)':row['useWh']/1000,'Net yearly credits':row['netCreditWh']/1000,'Positive credits':row['positiveCreditWh']/1000,'Share (%)':round(float(row['share'])*100,2),'Final payout' if summary['snapshot'] else 'Expected payout':money(row['payoutCents']),'Status':status})
        st.dataframe(pd.DataFrame(payout_rows),hide_index=True,width='stretch')
        if record[0]==3: st.success(f'{year} is complete. {money(sum(summary["allocations"]))} was paid to households. Every final figure remains here.')
        elif year==current:
            if st.button('Finish year and pay households',type='primary',disabled=record[1]!=12,key='finish_demo_year'):
                perform(lambda:demo.finish_year(year),'Fixing the yearly credit value and paying households')
        st.download_button('Download household settlement',pd.DataFrame(payout_rows).to_csv(index=False),f'household-settlement-{year}.csv','text/csv')
    with st.expander('Blockchain proof',key='simple_proof'):
        st.write('Every monthly settlement, payment, annual allocation and payout is recorded in the smart contract.')
        st.code(state['address']);st.caption(f'Local chain 31337 · block {state["block"]} · deployment {s.namespace}')
        if st.button('Check the ledger',key='simple_verify'):
            try:
                if s.verify()['ok']: st.success('Ledger matches all cash, credit and payout invariants.')
            except Exception as e: st.error(str(e))
        st.caption('Advanced tools contain governance, individual payments and detailed transaction history.')
