from streamlit.testing.v1 import AppTest
from cev.chain import Chain
from cev.config import ROOT

def app(advanced=True):
    a=AppTest.from_file(str(ROOT/'app/Home.py'),default_timeout=60).run()
    if advanced: a.sidebar.radio(key='view').set_value('Advanced tools').run()
    return a

def test_all_pages_and_signer():
    Chain().deploy(True)
    a=app(); assert not a.exception
    a.sidebar.selectbox(key='signer').select(0).run(); assert not a.exception
    for page in ['Energy & simulation','Household','Payments','Annual close','Governance','Audit & exports','Overview']:
        a.sidebar.radio(key='page').set_value(page).run(); assert not a.exception

def test_invalid_and_valid_monthly_action():
    Chain().deploy(True)
    a=app(); a.sidebar.radio(key='page').set_value('Energy & simulation').run()
    a.text_area[0].set_value('[true,1,1,1,1,1,1,1,1,1]')
    next(b for b in a.button if b.label=='Validate and settle').click().run()
    assert len(a.error)>0 and not a.exception
    a.text_area[0].set_value('[80000,90000,100000,110000,120000,100000,100000,100000,100000,100000]')
    next(b for b in a.button if b.label=='Validate and settle').click().run()
    assert len(a.success)>0 and not a.exception
    assert Chain().contract.functions.nextPeriod().call()==1

def test_simple_controls_to_paid_year():
    Chain().deploy(True)
    a=app(False);assert not a.exception
    a.selectbox(key='usage_preset').select('Clear payout example').run()
    next(b for b in a.button if b.label=='Generate household readings').click().run()
    assert not a.exception
    assert a.session_state['simple_steps']=='2. Monthly settlement'
    next(b for b in a.button if b.label=='Settle January').click().run()
    assert not a.exception
    assert Chain().contract.functions.getYear(2027).call()[1]==1
    next(b for b in a.button if b.label=='Settle all remaining months').click().run()
    assert not a.exception
    assert a.session_state['simple_steps']=='3. Yearly payouts'
    assert Chain().contract.functions.vaultCents().call()==7200
    next(b for b in a.button if b.label=='Finish year and pay households').click().run()
    assert not a.exception
    assert a.selectbox(key='demo_year').value==2027
    assert a.session_state['simple_steps']=='3. Yearly payouts'
    figures={m.label:m.value for m in a.metric}
    assert figures['Money to share']=='€72.00'
    assert figures['Total positive credits']=='360'
    assert figures['Value of one credit']=='€0.20'
    assert Chain().contract.functions.vaultCents().call()==0
    assert any('2027 is complete' in s.value for s in a.success)
