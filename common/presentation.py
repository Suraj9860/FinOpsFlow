import streamlit as st

COLORS = {'AWS':'#FF9900','Azure':'#38BDF8','GCP':'#34D399'}

def money(value, currency):
    return f'{currency} {value:,.2f}'

def compact(value, currency):
    for scale, suffix in [(1e9,'B'),(1e6,'M'),(1e3,'K')]:
        if abs(value)>=scale:
            return f'{currency} {value/scale:,.2f}{suffix}'
    return money(value,currency)

def metric(col, label, value, currency):
    col.metric(label,compact(value,currency),help=money(value,currency))

def chart(fig, height=340):
    fig.update_layout(height=height,margin=dict(l=15,r=15,t=55,b=15),legend_title_text='')
    st.plotly_chart(fig,use_container_width=True)
