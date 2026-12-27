from pathlib import Path
import duckdb
import streamlit as st

DB = Path(__file__).resolve().parents[1] / 'database/finopsflow.duckdb'

def selected_import():
    return st.session_state.get('imported_billing050') if st.session_state.get('active_dataset050')=='Imported' else None

def provenance():
    return 'User-imported billing (unverified source)' if selected_import() is not None else 'Synthetic development billing'

@st.cache_data(ttl=300)
def _demo_query(sql, params=(), revision=0):
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute(sql, list(params)).df()

def query(sql, params=(), revision=0):
    selected=selected_import()
    if selected is None:
        if isinstance(revision,str) and revision.startswith('import:'): raise ValueError('Imported dataset is no longer active.')
        return _demo_query(sql,params,revision)
    if revision!=selected['revision']: raise ValueError("Imported dataset revision changed.")
    # All imported analytics run on a fresh in-memory connection; no shared query cache.
    with duckdb.connect(':memory:') as con:
        con.register('billing',selected['table'])
        return con.execute(sql,list(params)).df()

def dataset_controls(container):
    imported=st.session_state.get('imported_billing050')
    choices=['Demo','Imported'] if imported is not None else ['Demo']
    active=st.session_state.get('active_dataset050','Demo')
    if imported is None: active='Demo'
    elif st.session_state.pop('switch_to_import050',False): active='Imported'
    if active not in choices: active='Demo'
    # Dataset selection state is separate from the actual widget key. A new
    # import creates a new choice widget, avoiding stale frontend widget values.
    widget_key='dataset_choice050_'+(imported['revision'] if imported else 'demo')
    selection=container.selectbox('Dataset',choices,index=choices.index(active),key=widget_key,label_visibility='collapsed',
                                  format_func=lambda x:'Demo (Synthetic)' if x=='Demo' else 'Imported billing')
    st.session_state['active_dataset050']=selection
    if imported is not None:
        if container.button('Remove import',help='Remove session-only imported billing and associated saved actions/reports'):
            st.session_state['upload_epoch050']=st.session_state.get('upload_epoch050',0)+1
            for key in ('imported_billing050','pending_import050','active_dataset050','switch_to_import050','finops049_actions','finops048_insight_reports'):
                st.session_state.pop(key,None)
            st.rerun()

def init_filters(container):
    selected=selected_import()
    rev=selected['revision'] if selected else DB.stat().st_mtime_ns
    tag=str(rev)
    bounds=query('SELECT min(ChargePeriodStart) AS lo, max(ChargePeriodStart) AS hi FROM billing',revision=rev).iloc[0]
    currencies=query('SELECT DISTINCT BillingCurrency FROM billing ORDER BY 1',revision=rev).iloc[:,0].tolist()
    if not currencies:
        st.session_state['scope050']=None;return
    with container.expander('Billing filters',expanded=False):
        currency=st.selectbox('Currency',currencies,key='currency050_'+tag)
        providers=query('SELECT DISTINCT ProviderName FROM billing WHERE BillingCurrency=? ORDER BY 1',(currency,),rev).iloc[:,0].tolist()
        chosen=st.multiselect('Providers',providers,default=providers,key='providers050_'+tag+currency)
        lo,hi=bounds.lo.date(),bounds.hi.date()
        dates=st.date_input('Billing period',(lo,hi),min_value=lo,max_value=hi,key='dates050_'+tag)
    if len(dates)!=2 or not chosen:
        st.session_state['scope050']=None;return
    where=' WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN ('+','.join('?' for _ in chosen)+')'
    st.session_state['scope050']=(where,(currency,*dates,*chosen),rev,currency)
    container.caption(f'{dates[0]:%d %b %Y} – {dates[1]:%d %b %Y} · {currency}')

def filters():
    ctx=st.session_state.get('scope050')
    if ctx is None:
        st.warning('Select providers and a complete billing date range in Billing filters.');st.stop()
    return ctx

def aggregate(dimension,context,limit=None):
    allowed={'ProviderName','ServiceName','RegionName','BusinessUnit','ResourceId','ChargeCategory',"date_trunc('month', ChargePeriodStart)",'ChargePeriodStart'}
    if dimension not in allowed: raise ValueError('Unsupported dimension')
    where,params,rev,_=context
    sql=f'SELECT {dimension} AS category, sum(BilledCost) AS billed, sum(EffectiveCost) AS effective, count(*) AS records FROM billing {where} GROUP BY 1 ORDER BY effective DESC'
    if limit is not None: sql+=f' LIMIT {int(limit)}'
    return query(sql,params,rev)
