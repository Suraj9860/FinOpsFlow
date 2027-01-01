from pathlib import Path
import duckdb
import streamlit as st
from common.smart_periods import PRESETS, resolve_dates, reset_state, period_label, previous_dates

DB = Path(__file__).resolve().parents[1] / 'database/finopsflow.duckdb'

def selected_import():
    return st.session_state.get('imported_billing050') if st.session_state.get('active_dataset050')=='Imported' else None

def provenance():
    return 'User-imported billing (unverified source)' if selected_import() is not None else 'Synthetic development billing'

@st.cache_data(ttl=300, max_entries=256)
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
            for key in ('imported_billing050','pending_import050','active_dataset050','switch_to_import050','finops049_actions','finops048_insight_reports','finops053_management_reports'):
                st.session_state.pop(key,None)
            st.rerun()

def init_filters(container):
    selected=selected_import()
    rev=selected['revision'] if selected else DB.stat().st_mtime_ns
    tag=str(rev)
    currencies=query('SELECT DISTINCT BillingCurrency FROM billing ORDER BY 1',revision=rev).iloc[:,0].tolist()
    st.session_state['scope050']=None
    if not currencies:
        return
    currency_key='currency050_'+tag
    with container.popover('Billing filters',width='stretch'):
        currency=st.selectbox('Currency',currencies,key=currency_key)
        providers=query('SELECT DISTINCT ProviderName FROM billing WHERE BillingCurrency=? ORDER BY 1',(currency,),rev).iloc[:,0].tolist()
        provider_key='providers050_'+tag+currency
        if provider_key in st.session_state:
            old=st.session_state[provider_key]
            valid=[p for p in old if p in providers]
            if old!=valid:
                st.session_state[provider_key]=valid
        chosen=st.multiselect('Providers',providers,default=providers,key=provider_key)
        def reset_button():
            st.button('Reset billing filters',key='reset052_'+tag,
                      on_click=reset_state,args=(st.session_state,tag,tuple(currencies),currencies[0]),
                      help='Reset currency, providers, dates and resource drill-downs; keep dataset and analytical assumptions.')
        if not chosen:
            st.caption('Choose at least one provider.')
            reset_button()
            return
        placeholders=','.join('?' for _ in chosen)
        bounds=query('SELECT min(ChargePeriodStart) AS lo, max(ChargePeriodStart) AS hi FROM billing '
                     'WHERE BillingCurrency=? AND ProviderName IN ('+placeholders+')',
                     (currency,*chosen),rev).iloc[0]
        lo,hi=bounds.lo.date(),bounds.hi.date()
        # Keyed independently by dataset revision and currency; all pages share them.
        date_key='dates052_'+tag+'_'+currency
        preset_key='preset052_'+tag+'_'+currency
        active=st.session_state.get(preset_key,PRESETS[0])
        if active not in PRESETS:
            active=PRESETS[0]
            st.session_state[preset_key]=active
        old_dates=tuple(st.session_state.get(date_key,(lo,hi)) or ())
        adjusted=resolve_dates(active,old_dates,lo,hi)
        if date_key in st.session_state and old_dates!=adjusted:
            st.session_state[date_key]=adjusted

        def apply_preset():
            active=st.session_state[preset_key]
            if active!='Custom dates':
                st.session_state[date_key]=resolve_dates(active,(),lo,hi)

        def manual_dates():
            st.session_state[preset_key]='Custom dates'

        st.selectbox('Date preset',PRESETS,key=preset_key,on_change=apply_preset)
        dates=st.date_input('Billing period',value=adjusted,min_value=lo,max_value=hi,
                            key=date_key,on_change=manual_dates)
        st.caption(f'Presets end at latest observed billing day: {hi:%d %b %Y}.')
        if isinstance(dates,(tuple,list)) and len(dates)==2 and dates[0]<=dates[1]:
            st.caption('Prior comparison: '+period_label(*previous_dates(*dates)))
        reset_button()
    if not isinstance(dates,(tuple,list)) or len(dates)!=2 or dates[0]>dates[1]:
        return
    where=' WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN ('+placeholders+')'
    st.session_state['scope050']=(where,(currency,*dates,*chosen),rev,currency)
    container.caption(period_label(*dates)+' · '+currency)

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
