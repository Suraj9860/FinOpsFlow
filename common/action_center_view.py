import pandas as pd
import streamlit as st
from common.action_center import generate, update_action, STATUSES

def render_action_center(ctx):

    st.subheader('FinOps Action Center')
    st.caption('Selected billing | Investigation priorities, not verified savings. Actions are generated independently of dashboard visits using the central default policies.')
    st.info('Action ownership, notes and history are session-only. Export before closing the session. Effective cost, direct-cost-weighted allocation, robust 3.5 threshold, increases only; simulated telemetry for Demo. No real savings or budget exposure totals are inferred.')
    with st.spinner('Generating review actions...'):
        rows, errors=generate(ctx)
    for page,error in errors.items(): st.warning(f'{page}: analysis unavailable ({error})')
    if not rows: st.warning('No actions available for this selection.'); return
    state=st.session_state.setdefault('finops049_actions',{})
    for row in rows:
        entry=state.get(row['action_id'],{})
        row.update(status=entry.get('status','Open'),owner=entry.get('owner',''),note=entry.get('note',''))
    a,b,c=st.columns(3)
    a.metric('Total actions',len(rows)); b.metric('High priority open',sum(r['priority']=='High' and r['status'] in STATUSES[:2] for r in rows)); c.metric('Resolved',sum(r['status']=='Resolved' for r in rows))
    st.caption('Priority is a review-category rule, not a quantified risk score. High: flagged deviations; low: unavailable comparisons or scenarios and no flags; medium: other reviews.')
    pages=st.multiselect('Dashboard',sorted({r['dashboard'] for r in rows}))
    priorities=st.multiselect('Priority',['High','Medium','Low'])
    statuses=st.multiselect('Status',STATUSES)
    visible=[r for r in rows if (not pages or r['dashboard'] in pages) and (not priorities or r['priority'] in priorities) and (not statuses or r['status'] in statuses)]
    visible.sort(key=lambda r: ['High','Medium','Low'].index(r['priority']))
    if visible:
        st.dataframe(pd.DataFrame(visible)[['dashboard','finding','priority','status','owner','recommended_action']],hide_index=True)
        options={r['action_id']:r for r in visible}
        key=st.selectbox('Review action',list(options),format_func=lambda k: options[k]['dashboard']+' / '+options[k]['finding'])
        row=options[key]; st.write(row['business_insight']); st.write(row['recommended_action']); st.write(row['business_impact'])
        with st.form('action_'+key):
            status=st.selectbox('Status',STATUSES,index=STATUSES.index(row['status']))
            owner=st.text_input('Owner / team',row['owner']); note=st.text_area('Resolution notes',row['note'])
            if st.form_submit_button('Save action'):
                st.session_state['finops049_actions']=update_action(state,key,status,owner,note); st.rerun()
        with st.expander('Action history'):
            st.write(state.get(key,{}).get('history',[]))
    else: st.info('No actions match these filters.')
    def safe(v):
        s=str(v); return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s
    export=pd.DataFrame(rows).apply(lambda col: col.map(safe))
    st.download_button('Export all current-scope actions',export.to_csv(index=False).encode('utf-8-sig'),'finopsflow_actions.csv','text/csv')
