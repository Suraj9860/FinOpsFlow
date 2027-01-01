import streamlit as st
from common.premium_theme import palette

COLORS = {'AWS':'#ff9a12','Azure':'#079aff','GCP':'#10d694'}
SERIES = ['#26baff','#a485ff','#19d3a2','#ffb140','#ed71c5','#7bbdf6']

def money(value, currency):
    return f'{currency} {value:,.2f}'

def compact(value, currency):
    for scale,suffix in [(10**9,'B'),(10**6,'M'),(10**3,'K')]:
        if abs(value)>=scale:
            return f'{currency} {value/scale:,.2f}{suffix}'
    return money(value,currency)

def metric(col,label,value,currency):
    col.metric(label,compact(value,currency),help=money(value,currency))

def chart(fig,height=340,**kwargs):
    p=palette()
    fig.update_layout(height=height,margin=dict(l=55,r=19,t=47,b=39),
                      paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
                      font=dict(color=p['text'],size=12,family="Arial, sans-serif"),
                      title_font_size=17,title_x=.025,title_xanchor="left",legend_title_text='',colorway=SERIES,
                      hoverlabel=dict(bgcolor=p['surface'],font_color=p['text'],bordercolor=p['border']))
    fig.update_xaxes(gridcolor=p['grid'],zerolinecolor=p['grid'],automargin=True)
    fig.update_yaxes(gridcolor=p['grid'],zerolinecolor=p['grid'],automargin=True)
    config={'displaylogo':False,'responsive':True,
            'modeBarButtonsToRemove':['lasso2d','select2d'] if kwargs.get('on_select') is None else ['lasso2d']}
    fig.update_layout(hoverlabel=dict(namelength=-1),legend=dict(font=dict(size=11)))
    return st.plotly_chart(fig, width="stretch",theme=None, config=config,**kwargs)
