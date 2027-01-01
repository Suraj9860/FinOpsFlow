"""FinOpsFlow visual identity. Theme uses Streamlit controls plus scoped CSS."""
from datetime import date
from pathlib import Path
from html import escape
import base64
import streamlit as st

LOGO = Path(__file__).resolve().parents[1] / "assets/finopsflow.svg"
QUOTES = (
    "Turn cloud costs into business value.",
    "Measure what matters. Optimize what counts.",
    "Great decisions begin with great data.",
    "Build smarter. Spend wiser. Grow stronger.",
    "Every dollar optimized today creates opportunities tomorrow.",
    "Make efficiency a habit, not a one-time event.",
    "Data earns its value when it guides action.",
    "Focus on outcomes, not just expenditure.",
    "Visibility is the first step toward accountability.",
    "Small improvements compound into lasting value.",
    "Spend with purpose. Learn with curiosity.",
    "Good stewardship makes innovation sustainable.",
)

ACCENTS = {
    "Executive Overview":"#25b8ff", "Cloud Cost Analysis":"#6fbbff",
    "Unit Economics":"#9c91ff", "Cost Allocation":"#c18aff",
    "Anomaly Detection":"#ffb84a", "Cost Optimization":"#31d5a2",
}
DARK = dict(bg="#050d20", surface="#101b34", panel="#14213d", border="#34466c", text="#f2f5fc", muted="#aebbd1", grid="#293b5c", sidebar="#060e21", shadow="#02071360")
LIGHT = dict(bg="#f3f6fd", surface="#ffffff", panel="#eaf0fa", border="#b7c6e0", text="#13223e", muted="#475c7a", grid="#d4deed", sidebar="#eef3fc", shadow="#8192b32a")

def palette():
    return LIGHT if st.session_state.get("appearance050") == "Light" else DARK

def quote_for(day):
    return QUOTES[day.toordinal() % len(QUOTES)]

def apply_theme():
    p = palette()
    css = ":root{" + ";".join(f"--fo-{key}:{val}" for key,val in p.items()) + "}"
    css += ":root{--fo-rise:#fda4af;--fo-fall:#5eead4;--fo-neutral:#70c8ff;}" if p is DARK else ":root{--fo-rise:#ac2139;--fo-fall:#087b64;--fo-neutral:#075b99;}"
    st.markdown("<style>"+css+"""
    [data-testid="stAppViewContainer"], [data-testid="stApp"] {
      background:radial-gradient(ellipse at 72% -10%, #3657a51b 0%, transparent 44%),var(--fo-bg);
      color:var(--fo-text);
    }
    [data-testid="stHeader"] {background:var(--fo-bg);height:2.2rem;}
    [data-testid="stHeader"] button {color:var(--fo-muted);}
    [data-testid="stSidebar"] {
      background:radial-gradient(ellipse at 95% 0%, #5251b02c,transparent 24%),
      radial-gradient(ellipse at 8% 95%,#803df437,transparent 26%),var(--fo-sidebar);
      border-right:1px solid var(--fo-border);
    }
    [data-testid="stSidebarContent"] {background:transparent;}
    [data-testid="stSidebarHeader"] {padding:.15rem .5rem;min-height:1.5rem;height:1.5rem;}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"]:has(>.st-key-nav_current),[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.25rem;}
    [data-testid="stSidebar"] .stPageLink {margin:0;}
    [data-testid="stSidebar"] .stElementContainer:has(.fo-brand) {margin-bottom:0;}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.45rem;}
    [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding:.35rem .8rem .75rem;}
    [data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {
      display:flex;align-items:center;border-radius:9px;padding:.45rem .55rem;
      color:var(--fo-text);font-size:15px;border:1px solid transparent;transition:background .15s ease;
    }
    [data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {
      background:#1474c72a;border-color:#187bbe7c;
    }
    [data-testid="stSidebar"] .st-key-nav_current a[data-testid="stPageLink-NavLink"],[data-testid="stSidebar"] a[aria-current="page"] {
      background:linear-gradient(100deg,#0069cc8f,#1d63b545);
      border:1px solid #1799f0b8;color:var(--fo-text);
    }
    [data-testid="stPageLink-NavLink"] span[data-testid="stIconMaterial"] {color:#70baff;}
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] span{color:var(--fo-text);}
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] p{font-size:15px!important;font-weight:500;}
    .st-key-nav_Unit_Economics [data-testid="stIconMaterial"] {color:#9897fa!important;}
    .st-key-nav_Cost_Allocation [data-testid="stIconMaterial"] {color:#c18aff!important;}
    .st-key-nav_Anomaly_Detection [data-testid="stIconMaterial"] {color:#ffbe4a!important;}
    .st-key-nav_Cost_Optimization [data-testid="stIconMaterial"] {color:#31d5a2!important;}
    .block-container {padding:3.35rem 1.4rem 3rem;max-width:1640px;}
    h1,h2,h3,h4,[data-testid="stMarkdownContainer"] p,
    [data-testid="stWidgetLabel"] p,[data-testid="stHeadingWithActionElements"] {color:var(--fo-text);}
    h1,h2,h3 {letter-spacing:-.025em;}
    h1 {font-size:clamp(1.7rem,2.5vw,2.45rem)!important;padding:0 0 .1rem!important;}
    h2 {font-size:1.45rem!important;}h3 {font-size:1.18rem!important;}
    [data-testid="stCaptionContainer"] p {color:var(--fo-muted)!important;font-size:.82rem;}
    [data-testid="stMetric"] {
      min-height:112px;background:linear-gradient(145deg,#1f70db19,var(--fo-surface));
      border:1px solid var(--fo-border);border-radius:13px;padding:14px;
      box-shadow:0 8px 22px var(--fo-shadow);
    }
    [data-testid="stMetricValue"] {font-size:clamp(1.1rem,1.8vw,1.75rem);color:var(--fo-text);}
    [data-testid="stMetricLabel"] p {color:var(--fo-muted);}
    [data-testid="stPlotlyChart"] {
      background:linear-gradient(150deg,#4765b31c,var(--fo-surface));
      border:1px solid var(--fo-border);border-radius:15px;padding:5px;
      box-shadow:0 8px 20px var(--fo-shadow);overflow:hidden;
    }
    [data-testid="stDataFrame"] {border:1px solid var(--fo-border);border-radius:10px;overflow:hidden;}
    [data-testid="stDataFrame"] {box-shadow:0 5px 14px var(--fo-shadow);}
    [data-testid="stSelectbox"] [data-baseweb="select"]>div,
    [data-testid="stMultiSelect"] [data-baseweb="select"]>div {border-radius:9px;min-height:42px;}
    [data-baseweb="tag"] {background:#2477b84a!important;color:var(--fo-text)!important;border:1px solid #267bb8;}
    [data-baseweb="tag"] span {color:var(--fo-text)!important;}
    [data-baseweb="popover"] [role="listbox"] {background:var(--fo-surface)!important;color:var(--fo-text)!important;}
    [data-baseweb="popover"] [role="option"] {color:var(--fo-text)!important;}
    [data-baseweb="popover"] [role="option"]:hover {background:var(--fo-panel)!important;}
    [data-testid="stButton"] button:focus-visible,[data-testid="stDownloadButton"] button:focus-visible,
    [data-testid="stPopoverButton"]:focus-visible {outline:2px solid #25b8ff;outline-offset:2px;}
    [data-testid="stTabs"] [role="tablist"] {gap:8px;border-bottom:1px solid var(--fo-border);}
    [data-testid="stTabs"] button[role="tab"] {color:var(--fo-muted);font-weight:550;}
    [data-testid="stTabs"] button[aria-selected="true"] {color:var(--fo-text);}

    [data-testid="stVerticalBlockBorderWrapper"]>div,[data-testid="stExpander"] details{
      border-color:var(--fo-border);border-radius:12px;
    }
    [data-testid="stExpander"] details {background:var(--fo-surface);color:var(--fo-text);}
    [data-testid="stExpander"] summary p{color:var(--fo-text);}
    [data-testid="stPopoverBody"] {min-width:min(350px,calc(100vw - 32px));max-width:calc(100vw - 32px);
      background:var(--fo-surface)!important;color:var(--fo-text);border-color:var(--fo-border);}
    [data-testid="stPopoverButton"] {border-radius:10px;border-color:var(--fo-border);background:var(--fo-panel);color:var(--fo-text);}
    [data-testid="stButton"] button,[data-testid="stDownloadButton"] button,
    [data-testid="stFormSubmitButton"] button {
      border-radius:9px;border-color:var(--fo-border);color:var(--fo-text);
      background:var(--fo-panel);
    }
    [data-testid="stButton"] button[kind="primary"] {background:#046ebd;color:white;}
    [data-testid="stButton"] button:hover,[data-testid="stDownloadButton"] button:hover {border-color:#28b8ff;}
    [data-baseweb="input"],[data-baseweb="select"]>div,[data-baseweb="textarea"] {
      background:var(--fo-surface)!important;color:var(--fo-text)!important;border-color:var(--fo-border)!important;
    }
    [data-baseweb="input"] input,[data-baseweb="textarea"] textarea,
    [data-baseweb="select"] [data-testid="stMarkdownContainer"] p,
    [data-baseweb="select"] div[aria-selected], [data-baseweb="select"] input {color:var(--fo-text)!important;}
    [data-testid="stSelectbox"] [data-baseweb="select"] div {color:var(--fo-text);}
    [data-testid="stRadio"] label p,[data-testid="stCheckbox"] label p,[data-testid="stCaptionContainer"] p{color:var(--fo-muted);}
    [data-testid="stExpander"] summary svg,[data-testid="stSelectbox"] svg{fill:var(--fo-muted);}
    [data-testid="stDateInput"] svg{fill:var(--fo-muted);}
    
    [data-testid="stRadio"] label,[data-testid="stCheckbox"] label {color:var(--fo-text);}
    [data-testid="stFileUploaderDropzone"] {background:var(--fo-surface);border:1px dashed var(--fo-border);}
    .fo-brand{text-align:center;padding:0 0 12px;margin-bottom:4px;}
    .st-key-dashboard_cover_charts{padding-top:1rem;}
    .st-key-dashboard_cover_insights{padding-bottom:1rem;}
    .fo-logo{width:115px;display:block;margin:0 auto 3px;}
    .fo-wordmark{font-size:2rem;letter-spacing:-.065em;font-weight:800;line-height:1.2;color:var(--fo-text);}
    .fo-wordmark span{color:#179cf5;}
    .fo-sub{color:var(--fo-muted);font-size:.77rem;margin-top:3px;}
    .fo-thought{border:1px solid #7f70d8;border-radius:15px;padding:14px 10px;margin:8px 0;background:radial-gradient(ellipse at 100% 100%,#803ce84d,transparent 70%),var(--fo-surface);text-align:center;}
    .fo-thought strong{color:#dfa018;font-size:.85rem;}
    .fo-thought em{display:block;color:var(--fo-text);font-size:.92rem;margin:9px 0 10px;}
    .fo-thought small{font-size:.72rem;color:var(--fo-muted);border-top:1px solid var(--fo-border);padding-top:7px;display:block;}
    .fo-footer{border-top:1px solid var(--fo-border);padding:10px 0;color:var(--fo-muted);font-size:.72rem;text-align:center;}
    .fo-footer b{color:#1cb1f4;}
    .fo-kpi {min-height:164px;border:1px solid var(--fo-border);border-radius:15px;
      padding:14px 15px 12px;box-shadow:0 8px 20px var(--fo-shadow);
      background:radial-gradient(ellipse at 0 100%,var(--accent-soft),transparent 88%),linear-gradient(145deg,var(--fo-panel),var(--fo-surface));}
    .fo-kpi.blue{--accent:#179cff;--accent-soft:#079bff43;border-color:#2873c0;}
    .fo-kpi.green{--accent:#0cbda0;--accent-soft:#00bc8b3b;border-color:#087b83;}
    .fo-kpi.purple{--accent:#a15aff;--accent-soft:#8b36fc43;border-color:#7853b8;}
    .fo-kpi.amber{--accent:#f6a52f;--accent-soft:#ffa73538;border-color:#936749;}
    .fo-kpi-top>div:last-child{min-width:0;}
    .fo-kpi-top{display:flex;align-items:center;gap:11px;min-height:68px;}
    .fo-kpi-icon{display:grid;place-items:center;background:var(--accent-soft);
      border:1px solid var(--accent);width:43px;height:43px;flex:0 0 43px;border-radius:50%;color:var(--accent);font-size:1.35rem;}
    .fo-kpi-label{overflow-wrap:anywhere;font-size:.9rem;color:var(--fo-muted);line-height:1.25;}
    .fo-kpi-value{font-size:clamp(1.15rem,2.0vw,2.2rem);font-weight:750;color:var(--fo-text);letter-spacing:-.045em;line-height:1.3;overflow-wrap:anywhere;}
    .fo-kpi-note{font-size:.8rem;color:var(--fo-text);line-height:1.25;margin-top:6px;}
    .fo-kpi-delta{display:block;margin-top:7px;font-size:.76rem;font-weight:650;line-height:1.25;color:var(--fo-muted);}
    .fo-kpi-delta.up-cost{color:var(--fo-rise);} .fo-kpi-delta.down-cost{color:var(--fo-fall);}
    .fo-kpi-delta.neutral{color:var(--fo-neutral);}
    .fo-kpi-delta.muted{font-weight:500;}
    .fo-panel-title{font-weight:700;color:var(--fo-text);font-size:1rem;margin:0 0 9px;}
    .fo-insight{display:flex;gap:11px;align-items:flex-start;padding:8px 0;border-top:1px solid var(--fo-border);color:var(--fo-text);font-size:.86rem;line-height:1.42;}
    .fo-insight b{display:block;margin:0 0 3px;color:var(--fo-text);}
    .fo-insight-icon{display:grid;place-items:center;flex:0 0 34px;height:34px;background:#1776d231;border-radius:9px;color:#35bdff;font-size:1.1rem;}
    .fo-panel{border:1px solid var(--fo-border);padding:15px;border-radius:15px;background:linear-gradient(140deg,#4568b422,var(--fo-surface));height:100%;}
    .fo-rec{border-radius:9px;background:var(--fo-panel);padding:9px 12px;margin:7px 0;font-size:.8rem;color:var(--fo-text);}
    .fo-rec-tag{color:#168bc7;font-weight:650;font-size:.7rem;display:block;margin-bottom:3px;}
    @media(max-width:950px){.block-container{padding:3rem 1rem;}.fo-kpi{height:auto;min-height:155px;}.fo-kpi-top{gap:7px;}.fo-kpi-icon{width:34px;height:34px;flex-basis:34px;}}
    @media(prefers-reduced-motion:reduce){*{transition:none!important;}}
    </style>""", unsafe_allow_html=True)

def brand_header():
    img = base64.b64encode(LOGO.read_bytes()).decode('ascii')
    st.sidebar.markdown(f'<div class="fo-brand"><img class="fo-logo" src="data:image/svg+xml;base64,{img}" alt="FinOpsFlow cloud and growth logo"><div class="fo-wordmark">FinOps<span>Flow</span></div><div class="fo-sub">Cloud Financial Intelligence</div></div>', unsafe_allow_html=True)

def sidebar_footer():
    st.sidebar.markdown(f'<div class="fo-thought"><strong>✦ Thought of the Day</strong><em>“{escape(quote_for(date.today()))}”</em><small>The FinOps Mindset</small></div>', unsafe_allow_html=True)
    st.sidebar.radio("Appearance", ["Dark","Light"], key="appearance050", horizontal=True)
    st.sidebar.markdown('<div class="fo-footer">Designed &amp; Developed by<br><b>Suraj Molawade</b><br><br>FinOpsFlow © 2026</div>', unsafe_allow_html=True)

def page_header(title, subtitle):
    st.title(title)
    st.caption(subtitle)

ICONS={
    "blue":'<path d="M7 18a5 5 0 1 1 .6-10 7 7 0 0 1 13 3A3.5 3.5 0 0 1 20.5 18Z"/>',
    "green":'<ellipse cx="12" cy="5.5" rx="8" ry="3.5"/><path d="M4 5.5V18c0 2 3.6 4 8 4s8-2 8-4V5.5M4 12c0 2 3.6 3.5 8 3.5s8-1.5 8-3.5"/>',
    "purple":'<circle cx="11" cy="13" r="9"/><circle cx="11" cy="13" r="5"/><path d="m11 13 10-10m-5 1 5-1-1 5"/>',
    "amber":'<path d="m12 3 10 18H2Z"/><path d="M12 9v5m0 3h.01"/>',
}
def kpi(col, title, value, note, tone, glyph, comparison=None):
    icon='<svg viewBox="0 0 24 24" width="27" height="27" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+ICONS[tone]+'</svg>'
    comparison_html=""
    if comparison is not None:
        kind=comparison.tone if comparison.tone in ("up-cost","down-cost","neutral","muted") else "muted"
        comparison_html=f'<span class="fo-kpi-delta {kind}" title="{escape(comparison.detail,quote=True)}">{escape(comparison.text)}</span>'
    col.markdown(f'<div class="fo-kpi {tone}"><div class="fo-kpi-top"><div class="fo-kpi-icon" aria-hidden="true">{icon}</div><div><div class="fo-kpi-label">{escape(str(title))}</div><div class="fo-kpi-value">{escape(str(value))}</div></div></div><div class="fo-kpi-note">{escape(str(note))}</div>{comparison_html}</div>',unsafe_allow_html=True)

def insight_panels(left, right, findings):
    insights=''.join(f'<div class="fo-insight"><span class="fo-insight-icon" aria-hidden="true">{icon}</span><div><b>{escape(r["finding"])}</b>{escape(r["business_insight"])}</div></div>' for icon,r in zip(("↗","◈","◎"),findings[:3]))
    recs=''.join(f'<div class="fo-rec"><span class="fo-rec-tag">{escape(r["finding"])}</span>{escape(r["recommended_action"])}</div>' for r in findings[:3])
    left.markdown('<div class="fo-panel"><div class="fo-panel-title">✦ Key Business Insights</div>'+insights+'</div>',unsafe_allow_html=True)
    right.markdown('<div class="fo-panel"><div class="fo-panel-title">↗ Top Recommendations</div>'+recs+'</div>',unsafe_allow_html=True)
