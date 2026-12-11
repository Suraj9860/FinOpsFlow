import streamlit as st
import plotly.express as px
from common.sql_analytics import filters, aggregate

st.title('Cloud Cost Analysis')
st.caption('Synthetic development billing | Net effective costs include credits')
ctx=filters()
currency=ctx[3]
metric=st.radio('Cost measure',['effective','billed'],horizontal=True)
for tab, dimension in zip(st.tabs(['Services','Regions','Departments','Resources','Charge categories']), ['ServiceName','RegionName','BusinessUnit','ResourceId','ChargeCategory']):
    with tab:
        data=aggregate(dimension,ctx).sort_values(metric,ascending=False)
        if data.empty: st.warning('No matching records'); continue
        top=data.head(10)
        st.plotly_chart(px.bar(top,x=metric,y='category',orientation='h',title=f'Top 10 by {metric} cost ({currency})').update_yaxes(autorange='reversed'),use_container_width=True)
        lead=top.iloc[0]
        st.write(f'Highest net {metric} cost: {lead.category} — {currency} {lead[metric]:,.2f}.')
        st.dataframe(data,use_container_width=True,hide_index=True)
        st.download_button('Export summary',data.to_csv(index=False),f'{dimension}_cost.csv','text/csv',key=dimension)
