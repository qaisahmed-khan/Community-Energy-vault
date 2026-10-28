from streamlit.testing.v1 import AppTest
from cev.chain import Chain
from cev.config import ROOT

def app(): return AppTest.from_file(str(ROOT/'app/Home.py'),default_timeout=60).run()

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
