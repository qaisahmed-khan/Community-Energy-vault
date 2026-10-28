import json
import uuid
import streamlit as st
import pandas as pd
from cev.service import Service
from cev.config import ROOT
from cev.accounting import GOLDEN, shares
from cev.storage import dumps

st.set_page_config(page_title='Community Energy Vault',page_icon='⚡',layout='wide')
st.markdown('''<style>.stApp{background:#f4f9fa}h1,h2,h3{color:#075c68}div[data-testid="stMetric"]{background:white;padding:18px;border-radius:12px;border-top:3px solid #009b96}</style>''',unsafe_allow_html=True)
st.title('Community Energy Vault')
st.caption('Ten households · integer energy accounting · simulated euro vault · public identity-based governance')
network=st.sidebar.selectbox('Network',['local','sepolia'],key='network')
page=st.sidebar.radio('Workspace',['Overview','Energy & simulation','Household','Payments','Annual close','Governance','Audit & exports'],key='page')
labels=[f'H{i:02} · member' for i in range(1,11)]+['Oracle','Payment recorder','Keeper']
signer=st.sidebar.selectbox('Demo signer',range(13),format_func=lambda i:labels[i],index=10,key='signer')
try:
    s=Service(network); state=s.snapshot()
except Exception as e:
    st.error(str(e)); st.info('Start the project-owned local node and deploy: .\\scripts\\run-local.ps1'); st.stop()
st.sidebar.code(s.chain.accounts[signer].address)
st.sidebar.caption('Locally held demo keys; selector is not production authentication.')
st.sidebar.caption(f"Deployment {s.namespace[:8]}")
current=state['community'][4]; period=state['community'][6]; rule=state['rule']; year=state['years'][str(current)]
st.caption(f"{network.upper()} · chain {s.chain.manifest['chainId']} · {state['address']} · block {state['block']}")
st.info('Meters and payment confirmations are simulated trusted inputs. Gas ETH is separate from the euro ledger. Monthly outcomes and ballots are public.')
if 'last_result' in st.session_state:
    st.success('Last request confirmed' if st.session_state['last_result'].get('state')!='FAILED' else 'Simulated failure: ledger unchanged')
    st.json(st.session_state['last_result'])
with st.sidebar.expander('Request controls'):
    st.caption('Retries reuse the current intent. Explicitly start a new request to change its payload.')
    if st.button('Start new requests'):
        s.store.new_ui_requests(s.namespace,s.chain.accounts[signer].address)
        for k in list(st.session_state):
            if k.startswith(('intent-','done-')): del st.session_state[k]
        st.rerun()

def euros(c): return f'EUR {c/100:,.2f}'
def action(key,fn):
    # A request key survives reruns. Explicit new-request button is required for a new business intent.
    intent,done=s.store.ui_request(s.namespace,s.chain.accounts[signer].address,key)
    if done:
        st.success('Confirmed. Refresh state or explicitly create a new request.')
        if st.button('New request',key='new-'+key):
            s.store.new_ui_requests(s.namespace,s.chain.accounts[signer].address); st.rerun()
        return
    try:
        with st.spinner('Checking signer, submitting and confirming…'): result=fn(intent)
        s.store.ui_done(s.namespace,s.chain.accounts[signer].address,key); st.session_state['last_result']=result; st.rerun()
    except Exception as e: st.error(str(e))

if st.button('Refresh chain state',key='refresh'): st.rerun()

if page=='Overview':
    cols=st.columns(4)
    for col,label,value in zip(cols,['Simulated vault','Reserved','Available','Collected'],state['vault'][:3]+[state['vault'][3]]): col.metric(label,euros(value))
    a,b,c=st.columns(3); a.metric('Accounting year',current); b.metric('Settled months',f'{year[1]} / 12'); c.metric('Active rule',rule[0])
    st.write(f'Next absolute period: **{period}** · allowance **{rule[1]/1000:g} kWh** · tariff **{rule[2]} cents/kWh**')
    st.subheader('Households')
    st.dataframe(pd.DataFrame({'Household':[f'H{i:02}' for i in range(1,11)],'Credit kWh':[v/1000 for v in year[2]],'Eligible Wh':[max(0,v) for v in year[2]]}),hide_index=True)
    intents=s.store.intents(s.namespace); pending=[r for r in intents if r['state'] not in ('CONFIRMED','REJECTED','REVERTED')]
    st.write(f'{len(pending)} unresolved transaction intents'); st.dataframe(pending,hide_index=True)
elif page=='Energy & simulation':
    st.subheader('Generate and validate hourly energy')
    with st.form('simulate'):
        simyear=st.number_input('Simulation year',2027,2100,current); seed=st.number_input('Seed',0,100000,150)
        generate=st.form_submit_button('Generate UTC year')
    if generate:
        with st.spinner('Simulating and checking every hour…'): st.session_state['simulation']=s.simulate(int(simyear),int(seed))
    if 'simulation' in st.session_state:
        sim=st.session_state['simulation']; st.success(f"{sim['hours']} physically balanced hours saved privately")
        totals=pd.DataFrame(sim['monthly']).T/1000; totals.columns=[f'H{i:02}' for i in range(1,11)]
        st.bar_chart(totals,x_label='Month index (January = 0)',y_label='Community energy (kWh)')
        raw=json.loads(open(sim['path']).read()); hourly=pd.DataFrame(raw['hours']); hourly.index=pd.to_datetime(hourly['timestamp'])
        st.line_chart(hourly[['pv','imports','batteryEnd']].iloc[:168]/1000,x_label='UTC hour',y_label='Energy / battery (kWh)')
    st.subheader('Settle one monthly batch')
    st.caption('GOLDEN_FIXTURE is accounting test data and has no hourly physical provenance.')
    with st.form('settle'):
        p=st.number_input('Absolute period',0,10000,period)
        source=st.selectbox('Source',['GOLDEN_FIXTURE','SIMULATOR'])
        values=st.text_area('Ten useWh integers in H01-H10 order',json.dumps(GOLDEN))
        submit=st.form_submit_button('Validate and settle',disabled=signer!=10)
    if submit: action('settle',lambda i:s.settle(int(p),json.loads(values),source,i,signer))
elif page=='Household':
    h=st.selectbox('Household',range(10),format_func=lambda i:f'H{i+1:02}',key='household')
    st.metric('Annual signed credit',f'{year[2][h]/1000:+.3f} kWh')
    st.metric('Annual eligible weight',f'{max(0,year[2][h])/1000:.3f} kWh')
    st.write('Allowance',f'{rule[1]/1000:g} kWh'); st.write('Allocation',euros(year[6][h]),'· confirmed',year[7][h])
    st.dataframe([i for i in state['invoices'] if i['household']==f'H{h+1:02}'],hide_index=True)
    st.subheader('Receipt history')
    evidence=s.export(); st.dataframe([e for e in evidence['events'] if e['event']=='PaymentRecorded' and int(e['payload']['household'])==h],hide_index=True)
elif page=='Payments':
    st.subheader('Confirm simulated receipt')
    st.dataframe(state['invoices'],hide_index=True)
    with st.form('pay'):
        p=st.number_input('Invoice period',0,10000,max(0,period-1)); h=st.selectbox('Invoice household',range(10),format_func=lambda i:f'H{i+1:02}')
        mode=st.selectbox('Payment mode',['Custom partial','Full outstanding','Simulated failure'])
        amount=st.number_input('Amount cents',1,100000000,400)
        submit=st.form_submit_button('Record receipt',disabled=signer!=11)
    if submit:
        inv=s.c.functions.getInvoice(s.c.functions.invoiceId(int(p),h).call()).call(); outstanding=inv[3]-inv[4]
        st.write('Outstanding before',euros(outstanding))
        action('payment',lambda i:s.pay(int(p),h,outstanding if mode=='Full outstanding' else int(amount),i,mode=='Simulated failure',signer))
        updated=s.c.functions.getInvoice(s.c.functions.invoiceId(int(p),h).call()).call(); st.write('Outstanding after',euros(updated[3]-updated[4]))
elif page=='Annual close':
    selected_year=st.selectbox('Annual year',[int(y) for y in state['years']],index=len(state['years'])-1)
    year=state['years'][str(selected_year)]
    st.subheader(f'Annual close · {selected_year}')
    st.write(f"Status: {['UNINITIALIZED','OPEN','PREPARED','CLOSED'][year[0]]} · {year[1]} / 12 months")
    preview=shares(year[2],state['vault'][2])
    st.dataframe(pd.DataFrame({'Household':[f'H{i:02}' for i in range(1,11)],'Net Wh':year[2],'Eligible Wh':[max(0,v) for v in year[2]],'Preview cents':preview,'Reserved allocation cents':year[6],'Payout confirmed':year[7]}),hide_index=True)
    if st.button('Prepare annual snapshot',disabled=signer!=12 or selected_year!=current): action('prepare',lambda i:s.prepare(current,i,signer))
    with st.form('payout'):
        h=st.selectbox('Payout household',range(10),format_func=lambda i:f'H{i+1:02}'); failed=st.checkbox('Simulate payout failure')
        submit=st.form_submit_button('Confirm full payout',disabled=signer!=11 or selected_year!=current)
    if submit: action('payout',lambda i:s.payout(current,h,i,failed,signer))
    if st.button('Finish annual close',disabled=signer!=12 or selected_year!=current): action('close',lambda i:s.close(current,i,signer))
elif page=='Governance':
    st.subheader('Eight of ten member approvals')
    st.write('Current rule',rule)
    q=state['proposal']
    if q:
        timestamp=s.chain.w3.eth.get_block('latest').timestamp
        st.write(f"Proposal {q[0]} · {['RULE','ADJUSTMENT'][q[1]]} · {['NONE','VOTING','APPROVED','REJECTED','EXECUTED'][q[2]]}")
        st.write(f'Yes {q[7]} · No {q[8]} · Unvoted {10-q[7]-q[8]} · threshold 8/10 · {max(0,q[6]-timestamp)} chain seconds remaining')
        st.write('Effective period',q[13],'· target period/household',q[14],q[15]); st.json(q)
        with st.form('vote'):
            support=st.checkbox('Support',True); submit=st.form_submit_button('Cast member ballot',disabled=signer>=10)
        if submit: action('vote',lambda i:s.tx('vote',[q[0],support],signer,i))
        if st.button('Finalize after deadline',disabled=signer>=10): action('finalize',lambda i:s.tx('finalizeProposal',[q[0]],signer,i))
        if st.button('Activate approved rule',disabled=signer>=10): action('activate',lambda i:s.tx('activateRule',[q[0]],signer,i))
        if st.button('Apply approved correction',disabled=signer!=10): action('adjust',lambda i:s.tx('appendAdjustment',[q[0]],signer,i))
    with st.form('propose'):
        kind=st.selectbox('Proposal kind',['Rule','Unpaid reading correction']); reason=st.text_input('Reason','Community review')
        allowance=st.number_input('Allowance Wh',0,1000000,110000); tariff=st.number_input('Tariff cents/kWh',0,100,25); effective=st.number_input('Effective absolute period',0,10000,period+1)
        target=st.number_input('Correction period',0,10000,max(0,period-1)); h=st.selectbox('Correction household',range(10),format_func=lambda i:f'H{i+1:02}'); use=st.number_input('Corrected use Wh',0,5000000,140000)
        submit=st.form_submit_button('Propose for member vote',disabled=signer>=10)
    if submit:
        if not reason.strip(): st.error('Reason required')
        elif kind=='Rule': action('proposal',lambda i:s.propose_rule(int(allowance),int(tariff),int(effective),reason,signer,i))
        else: action('proposal',lambda i:s.propose_adjustment(int(target),h,int(use),reason,signer,i))
else:
    st.subheader('Audit & reconciliation')
    if st.button('Reconcile contract and reference model'): st.json(s.verify())
    st.dataframe(s.store.intents(s.namespace),hide_index=True)
    evidence=s.export(); query=st.text_input('Search event or transaction')
    st.dataframe([e for e in evidence['events'] if query.lower() in dumps(e).lower()],hide_index=True)
    st.download_button('Download redacted JSON',dumps(evidence),'cev-evidence.json','application/json')
    st.download_button('Download invoice CSV',pd.DataFrame(state['invoices']).to_csv(index=False),'invoices.csv','text/csv')
    st.subheader('Historical rules')
    st.dataframe([s.c.functions.getRule(v).call() for v in range(1,state['community'][7]+1)])
