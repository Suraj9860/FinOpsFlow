"""Reusable Streamlit and Plotly design system for FinOpsFlow."""

from html import escape
from typing import Optional

import plotly.graph_objects as go
import streamlit as st


COLORS = {
    "background": "#0B1120",
    "sidebar": "#111827",
    "card": "#172235",
    "secondary": "#1E293B",
    "primary": "#3B82F6",
    "cyan": "#22D3EE",
    "text": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "success": "#22C55E",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "border": "#263449",
}
CHART_COLORS = (
    COLORS["primary"],
    COLORS["cyan"],
    COLORS["success"],
    COLORS["warning"],
    COLORS["danger"],
)
LIGHT_COLORS = {
    "background": "#F3F6FB",
    "sidebar": "#FFFFFF",
    "card": "#FFFFFF",
    "secondary": "#EEF4FA",
    "primary": "#2563EB",
    "cyan": "#06B6D4",
    "text": "#0F172A",
    "text_secondary": "#64748B",
    "success": "#15803D",
    "warning": "#B45309",
    "danger": "#B91C1C",
    "border": "#D8E2EF",
}
LIGHT_CHART_COLORS = (
    LIGHT_COLORS["primary"],
    LIGHT_COLORS["cyan"],
    "#14B8A6",
    "#60A5FA",
    "#0F766E",
)
DASHBOARD_THEMES = ("Arctic Light", "Midnight Dark", "Aurora")


def apply_dashboard_theme() -> None:
    """Apply the theme selected in the FinOpsFlow sidebar."""
    theme = st.session_state.get("dashboard_theme", "Arctic Light")
    if theme == "Midnight Dark":
        apply_theme()
    elif theme == "Aurora":
        apply_theme()
        st.markdown(
            """
            <style>
            :root {
                --primary-color: #8B5CF6;
                --finops-primary: #8B5CF6;
                --finops-cyan: #38BDF8;
            }
            .stApp, [data-testid="stAppViewContainer"] {
                background:
                    radial-gradient(circle at 82% 8%, rgba(139, 92, 246, 0.15), transparent 24rem),
                    radial-gradient(circle at 12% 92%, rgba(56, 189, 248, 0.10), transparent 28rem),
                    #090E1C;
            }
            [data-testid="stSidebar"] {
                background: linear-gradient(180deg, rgba(17, 24, 39, 0.96), rgba(12, 18, 38, 0.98));
                border-right-color: rgba(139, 92, 246, 0.32);
            }
            [data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] {
                background: linear-gradient(90deg, rgba(139, 92, 246, 0.24), rgba(56, 189, 248, 0.10));
                border-color: rgba(139, 92, 246, 0.52);
                box-shadow: inset 3px 0 0 #A78BFA;
            }
            [data-testid="stMetric"], [data-testid="stDataFrame"] {
                border-color: rgba(139, 92, 246, 0.20) !important;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
    else:
        apply_light_theme()


def style_dashboard_plotly_chart(figure: go.Figure) -> go.Figure:
    """Use the Plotly palette that matches the active dashboard theme."""
    theme = st.session_state.get("dashboard_theme", "Arctic Light")
    if theme in ("Midnight Dark", "Aurora"):
        return style_plotly_chart(figure)
    return style_light_plotly_chart(figure)


def apply_theme() -> None:
    """Apply the shared dark enterprise theme to the current Streamlit page."""
    st.markdown(
        """
        <style>
        :root {
            color-scheme: dark;
            --primary-color: #3B82F6;
            --finops-background: #0B1120;
            --finops-sidebar: #111827;
            --finops-card: #172235;
            --finops-secondary: #1E293B;
            --finops-primary: #3B82F6;
            --finops-cyan: #22D3EE;
            --finops-text: #F8FAFC;
            --finops-text-secondary: #94A3B8;
            --finops-border: #263449;
        }
        html, body, [class*="stApp"] {
            font-family: Inter, ui-sans-serif, system-ui, -apple-system,
                         BlinkMacSystemFont, "Segoe UI", sans-serif;
        }
        .stApp, [data-testid="stAppViewContainer"] {
            background: #0B1120;
            color: #F8FAFC;
        }
        [data-testid="stHeader"] {
            background: rgba(11, 17, 32, 0.88);
            border-bottom: 1px solid rgba(38, 52, 73, 0.65);
        }
        [data-testid="stSidebar"] {
            width: 17rem !important;
            min-width: 17rem !important;
            max-width: 17rem !important;
            background: linear-gradient(180deg, #111827 0%, #0E1728 100%);
            border-right: 1px solid #263449;
        }
        [data-testid="stSidebar"] > div {
            width: 17rem !important;
            min-width: 17rem !important;
        }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stSidebar"] label {
            color: #94A3B8;
        }
        [data-testid="stSidebar"] h2 {
            margin: 0.25rem 0 0.3rem;
            color: #F8FAFC;
            font-size: 1.25rem;
            font-weight: 720;
            letter-spacing: -0.035em;
        }
        [data-testid="stSidebar"] [role="radiogroup"] {
            gap: 0.25rem;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"] {
            box-sizing: border-box;
            width: 100%;
            min-height: 2.55rem;
            margin: 0.1rem 0;
            padding: 0.45rem 0.65rem;
            border: 1px solid transparent;
            border-radius: 0.7rem;
            cursor: pointer;
            transition: background 150ms ease, border-color 150ms ease,
                        color 150ms ease;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover {
            background: rgba(30, 41, 59, 0.78);
            border-color: #263449;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] {
            background: rgba(59, 130, 246, 0.15);
            border-color: rgba(59, 130, 246, 0.38);
            box-shadow: inset 3px 0 0 #3B82F6;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {
            background: #0F172A !important;
            border-color: #475569 !important;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {
            background: #3B82F6 !important;
            border-color: #3B82F6 !important;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p {
            margin: 0;
            color: #CBD5E1;
            font-size: 0.9rem;
            font-weight: 560;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] [data-testid="stMarkdownContainer"] p {
            color: #F8FAFC;
            font-weight: 650;
        }
        .block-container {
            max-width: 1600px;
            padding: 1.8rem clamp(1.25rem, 2.4vw, 2.5rem) 3rem;
        }
        h1, h2, h3, h4 {
            color: #F8FAFC;
            letter-spacing: -0.025em;
        }
        .stMain h1 {
            margin: 0.2rem 0 0.45rem;
            font-size: clamp(2.15rem, 3.2vw, 2.75rem);
            font-weight: 760;
            line-height: 1.08;
            letter-spacing: -0.045em;
        }
        p, label, small {color: #CBD5E1;}
        a {color: #22D3EE;}
        hr {border-color: #263449;}
        [data-testid="stCaptionContainer"] p {
            color: #94A3B8;
            line-height: 1.45;
        }

        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div,
        [data-testid="stDateInput"] input,
        [data-testid="stTextInput"] input,
        [data-testid="stNumberInput"] input,
        [data-testid="stTextArea"] textarea {
            color: #F8FAFC !important;
            background: #172235 !important;
            border-color: #263449 !important;
            border-radius: 10px !important;
        }
        [data-baseweb="select"] > div:focus-within,
        [data-testid="stDateInput"] input:focus,
        [data-testid="stTextInput"] input:focus {
            border-color: #3B82F6 !important;
            box-shadow: 0 0 0 1px #3B82F6 !important;
        }
        [data-baseweb="tag"] {
            color: #DBEAFE !important;
            background: rgba(59, 130, 246, 0.2) !important;
            border: 1px solid rgba(59, 130, 246, 0.35) !important;
        }
        [data-testid="stMultiSelect"] [data-tag] {
            box-sizing: border-box;
            color: #DBEAFE !important;
            background: rgba(59, 130, 246, 0.18) !important;
            border: 1px solid rgba(59, 130, 246, 0.36) !important;
            border-radius: 999px !important;
        }
        [data-testid="stMultiSelect"] [data-tag] button {
            color: #BFDBFE !important;
        }
        [data-testid="stMultiSelectTagsContainer"] {
            scrollbar-width: thin;
        }
        [data-baseweb="popover"], [data-baseweb="menu"] {
            color: #F8FAFC;
            background: #1E293B;
            border: 1px solid #263449;
        }
        [role="radiogroup"] label, [role="checkbox"] label {
            color: #E2E8F0;
        }
        input[type="radio"], input[type="checkbox"] {
            accent-color: #3B82F6;
        }
        .stButton button, [data-testid="stDownloadButton"] button {
            color: #F8FAFC;
            background: #1E293B;
            border: 1px solid #263449;
            border-radius: 10px;
            transition: border-color 150ms ease, background 150ms ease,
                        transform 150ms ease;
        }
        .stButton button:hover, [data-testid="stDownloadButton"] button:hover {
            color: #F8FAFC;
            background: #263449;
            border-color: #3B82F6;
            transform: translateY(-1px);
        }
        [data-testid="stDataFrame"],
        [data-testid="stTable"] {
            background: #172235;
            border: 1px solid #263449;
            border-radius: 14px;
            overflow: hidden;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(23, 34, 53, 0.52);
            border: 1px solid #263449;
            border-radius: 16px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
        }
        [data-testid="stAlert"] {
            color: #F8FAFC;
            background: #172235;
            border: 1px solid #263449;
            border-radius: 12px;
        }
        [data-testid="stTooltipIcon"] {color: #94A3B8;}
        .finops-section-header {
            display: flex;
            align-items: baseline;
            flex-wrap: wrap;
            gap: 0.65rem;
            margin: 1rem 0 0.75rem;
            padding: 0 0 0.6rem;
            border-bottom: 1px solid #263449;
        }
        .finops-section-header h3 {
            margin: 0;
            color: #F8FAFC;
            font-size: 1.08rem;
            line-height: 1.4;
            font-weight: 650;
        }
        .finops-section-header p {
            margin: 0;
            color: #94A3B8;
            font-size: 0.88rem;
        }
        .st-key-finops-kpis,
        .st-key-finops-unit-filters,
        .st-key-finops-allocation-filters,
        .st-key-finops-charts {
            width: 100%;
            container-type: inline-size;
        }
        .st-key-finops-kpis [data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            align-items: stretch;
            gap: 0.8rem !important;
        }
        .st-key-finops-kpis [data-testid="stColumn"],
        .st-key-finops-unit-filters [data-testid="stColumn"],
        .st-key-finops-allocation-filters [data-testid="stColumn"],
        .st-key-finops-charts [data-testid="stColumn"] {
            box-sizing: border-box;
            width: auto !important;
            min-width: 0 !important;
            flex: none !important;
        }
        .st-key-finops-unit-filters [data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            align-items: end;
            gap: 0.85rem !important;
        }
        .st-key-finops-allocation-filters [data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            align-items: end;
            gap: 0.85rem !important;
        }
        .st-key-finops-charts [data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            align-items: stretch;
            gap: 1.15rem !important;
        }
        .st-key-finops-charts [data-testid="stPlotlyChart"] {
            overflow: hidden;
            border: 1px solid rgba(38, 52, 73, 0.72);
            border-radius: 14px;
            background: #172235;
        }
        .st-key-finops-charts [data-testid="stPlotlyChart"] > div {
            border-radius: inherit;
        }
        @container (max-width: 880px) {
            .st-key-finops-unit-filters [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .st-key-finops-allocation-filters [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(3, minmax(0, 1fr));
            }
            .st-key-finops-kpis [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(6, minmax(0, 1fr));
            }
            .st-key-finops-kpis [data-testid="stColumn"] {
                grid-column: span 2;
            }
            .st-key-finops-kpis [data-testid="stColumn"]:nth-child(4) {
                grid-column: 2 / span 2;
            }
            .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5) {
                grid-column: 4 / span 2;
            }
        }
        @container (max-width: 500px) {
            .st-key-finops-unit-filters [data-testid="stHorizontalBlock"] {
                grid-template-columns: minmax(0, 1fr);
            }
            .st-key-finops-allocation-filters [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .st-key-finops-kpis [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .st-key-finops-kpis [data-testid="stColumn"] {
                grid-column: auto;
            }
            .st-key-finops-charts [data-testid="stHorizontalBlock"] {
                grid-template-columns: minmax(0, 1fr);
            }
        }
        @container (max-width: 700px) {
            .st-key-finops-charts [data-testid="stHorizontalBlock"] {
                grid-template-columns: minmax(0, 1fr);
            }
        }
        @media (max-width: 700px) {
            [data-testid="stSidebar"] {
                width: min(82vw, 17rem) !important;
                min-width: min(82vw, 17rem) !important;
                max-width: min(82vw, 17rem) !important;
            }
            [data-testid="stSidebar"] > div {
                width: min(82vw, 17rem) !important;
                min-width: min(82vw, 17rem) !important;
            }
            .block-container {padding: 1.25rem 1rem 2rem;}
            .finops-section-header {align-items: flex-start; flex-direction: column;}
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    style_metric_card()


def apply_light_theme() -> None:
    """Apply the shared white and light-blue theme to the current page."""
    st.markdown(
        """
        <style>
        :root {
            color-scheme: light;
            --primary-color: #2563EB;
            --background-color: #F3F6FB;
            --secondary-background-color: #FFFFFF;
            --text-color: #0F172A;
        }
        html, body, [class*="stApp"] {
            font-family: Inter, ui-sans-serif, system-ui, -apple-system,
                         BlinkMacSystemFont, "Segoe UI", sans-serif;
        }
        .stApp, [data-testid="stAppViewContainer"] {
            color: #0F172A;
            background: #F3F6FB !important;
        }
        [data-testid="stHeader"] {
            background: rgba(243, 246, 251, 0.92);
            border-bottom: 1px solid rgba(216, 226, 239, 0.8);
        }
        [data-testid="stSidebar"] {
            width: 17rem !important;
            min-width: 17rem !important;
            max-width: 17rem !important;
            color: #0F172A;
            background: linear-gradient(180deg, #FFFFFF 0%, #F7FAFF 100%);
            border-right: 1px solid #D8E2EF;
        }
        [data-testid="stSidebar"] > div {
            width: 17rem !important;
            min-width: 17rem !important;
        }
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            color: #0F172A;
        }
        [data-testid="stSidebar"] h2 {
            font-size: 1.25rem;
            font-weight: 720;
            letter-spacing: -0.035em;
        }
        [data-testid="stSidebar"] [role="radiogroup"] {
            gap: 0.25rem;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"] {
            box-sizing: border-box;
            width: 100%;
            min-height: 2.55rem;
            margin: 0.1rem 0;
            padding: 0.45rem 0.65rem;
            color: #334155;
            border: 1px solid transparent;
            border-radius: 0.7rem;
            cursor: pointer;
            transition: background 180ms ease, border-color 180ms ease,
                        color 180ms ease, box-shadow 180ms ease,
                        transform 180ms ease;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover {
            background: #EFF6FF;
            border-color: #DBEAFE;
            transform: translateX(2px);
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] {
            background: #EAF2FF;
            border-color: #BFDBFE;
            box-shadow: inset 3px 0 0 #2563EB;
            transform: translateX(2px);
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {
            background: #FFFFFF !important;
            border-color: #94A3B8 !important;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {
            background: #2563EB !important;
            border-color: #2563EB !important;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p {
            margin: 0;
            color: #475569;
            font-size: 0.9rem;
            font-weight: 560;
        }
        [data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] [data-testid="stMarkdownContainer"] p {
            color: #1D4ED8;
            font-weight: 650;
        }
        .block-container {
            max-width: 1600px;
            padding: 1.8rem clamp(1.25rem, 2.4vw, 2.5rem) 3rem;
        }
        h1, h2, h3, h4 {
            color: #0F172A;
            letter-spacing: -0.025em;
        }
        .stMain h1 {
            margin: 0.2rem 0 0.45rem;
            color: #0F172A;
            font-size: clamp(2.15rem, 3.2vw, 2.75rem);
            font-weight: 760;
            line-height: 1.08;
            letter-spacing: -0.045em;
        }
        p, label, small {color: #334155;}
        a {color: #1D4ED8;}
        hr {border-color: #D8E2EF;}
        [data-testid="stCaptionContainer"] p {
            color: #64748B;
            line-height: 1.45;
        }
        [data-testid="stWidgetLabel"] p {
            color: #475569 !important;
            font-weight: 550;
        }
        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div,
        [data-testid="stDateInput"] input,
        [data-testid="stTextInput"] input,
        [data-testid="stNumberInput"] input,
        [data-testid="stTextArea"] textarea {
            color: #0F172A !important;
            background: #FFFFFF !important;
            border-color: #CBD5E1 !important;
            border-radius: 10px !important;
        }
        [data-testid="stMultiSelect"] .react-aria-ComboBox > [role="group"],
        [data-testid="stDateInput"] [data-testid="stDateInputField"] {
            box-sizing: border-box;
            color: #0F172A !important;
            background: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
        }
        [data-testid="stMultiSelect"] .react-aria-ComboBox > [role="group"]:focus-within,
        [data-testid="stDateInput"] [data-testid="stDateInputField"]:focus-within {
            border-color: #2563EB !important;
            box-shadow: 0 0 0 1px #2563EB !important;
        }
        [data-testid="stMultiSelect"] .react-aria-ComboBox input {
            color: #0F172A !important;
        }
        [data-testid="stDateInput"] [data-testid="stDateInputField"] button {
            color: #64748B !important;
            background: transparent !important;
            border: 0 !important;
        }
        [data-testid="stDateInput"] [data-testid="stDateInputField"] span {
            color: #0F172A !important;
        }
        [data-baseweb="select"] > div:focus-within,
        [data-testid="stDateInput"] input:focus,
        [data-testid="stTextInput"] input:focus {
            border-color: #2563EB !important;
            box-shadow: 0 0 0 1px #2563EB !important;
        }
        [data-testid="stMultiSelect"] [data-tag] {
            box-sizing: border-box;
            color: #1D4ED8 !important;
            background: #EFF6FF !important;
            border: 1px solid #BFDBFE !important;
            border-radius: 999px !important;
            transition: background 160ms ease, border-color 160ms ease,
                        transform 160ms ease;
        }
        [data-testid="stMultiSelect"] [data-tag]:hover {
            background: #DBEAFE !important;
            border-color: #93C5FD !important;
            transform: translateY(-1px);
        }
        [data-testid="stMultiSelect"] [data-tag] button {
            color: #2563EB !important;
        }
        [data-baseweb="popover"], [data-baseweb="menu"] {
            color: #0F172A;
            background: #FFFFFF;
            border: 1px solid #D8E2EF;
        }
        [role="listbox"] {
            color: #0F172A;
            background: #FFFFFF;
            border: 1px solid #D8E2EF;
            border-radius: 10px;
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.12);
        }
        [role="option"] {
            color: #334155;
            transition: color 140ms ease, background 140ms ease;
        }
        [role="option"][aria-selected="true"],
        [role="option"]:hover {
            color: #1D4ED8;
            background: #EFF6FF;
        }
        input[type="radio"], input[type="checkbox"] {
            accent-color: #2563EB;
        }
        .stButton button, [data-testid="stDownloadButton"] button {
            color: #1D4ED8;
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 10px;
            transition: border-color 150ms ease, background 150ms ease,
                        box-shadow 150ms ease;
        }
        .stButton button:hover, [data-testid="stDownloadButton"] button:hover {
            color: #1D4ED8;
            background: #EFF6FF;
            border-color: #93C5FD;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.1);
        }
        [data-testid="stDataFrame"],
        [data-testid="stTable"] {
            background: #FFFFFF;
            border: 1px solid #D8E2EF;
            border-radius: 14px;
            overflow: hidden;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
        }
        [data-testid="stTable"] table {
            width: 100%;
            border-collapse: separate;
            border-spacing: 0;
            color: #0F172A !important;
            background: #FFFFFF !important;
        }
        [data-testid="stTable"] th {
            color: #475569 !important;
            background: #EEF4FA !important;
            border: 1px solid #D8E2EF !important;
            padding: 0.8rem 1rem !important;
            text-align: left;
        }
        [data-testid="stTable"] td {
            color: #0F172A !important;
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            padding: 0.75rem 1rem !important;
        }
        [data-testid="stTable"] tbody tr:nth-child(even) td {
            background: #F8FAFC !important;
        }
        [data-testid="stTable"] tbody tr:hover td {
            background: #EFF6FF !important;
        }
        [data-testid="stDataFrame"] .stDataFrameGlideDataEditor {
            --gdg-bg-cell: #FFFFFF !important;
            --gdg-bg-cell-medium: #F8FAFC !important;
            --gdg-bg-header: #EEF4FA !important;
            --gdg-bg-header-hovered: #EAF2FF !important;
            --gdg-bg-header-has-focus: #DBEAFE !important;
            --gdg-text-dark: #0F172A !important;
            --gdg-text-medium: #334155 !important;
            --gdg-text-light: #64748B !important;
            --gdg-text-header: #475569 !important;
            --gdg-text-header-selected: #1D4ED8 !important;
            --gdg-text-group-header: #475569 !important;
            --gdg-bg-group-header: #EEF4FA !important;
            --gdg-bg-group-header-hovered: #EAF2FF !important;
            --gdg-bg-bubble: #EEF4FA !important;
            --gdg-bg-bubble-selected: #DBEAFE !important;
            --gdg-border-color: #D8E2EF !important;
            --gdg-horizontal-border-color: #E2E8F0 !important;
            --gdg-accent-color: #2563EB !important;
            --gdg-accent-fg: #FFFFFF !important;
            --gdg-accent-light: rgba(37, 99, 235, 0.12) !important;
            --gdg-link-color: #1D4ED8 !important;
            --gdg-resize-indicator-color: #2563EB !important;
        }
        [data-testid="stDataFrame"] [data-testid="stElementToolbar"] {
            background: rgba(255, 255, 255, 0.94);
        }
        [data-testid="stDataFrame"] [data-testid="stBaseButton-elementToolbar"] {
            color: #64748B !important;
            background: #FFFFFF !important;
            border-color: #D8E2EF !important;
        }
        [data-testid="stDataFrame"] [data-testid="stBaseButton-elementToolbar"]:hover {
            color: #1D4ED8 !important;
            background: #EFF6FF !important;
            border-color: #BFDBFE !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF;
            border: 1px solid #D8E2EF;
            border-radius: 16px;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
        }
        [data-testid="stAlert"] {
            color: #0F172A;
            background: #FFFFFF;
            border: 1px solid #D8E2EF;
            border-radius: 12px;
        }
        [data-testid="stTooltipIcon"] {color: #64748B;}
        .finops-section-header {
            display: flex;
            align-items: baseline;
            flex-wrap: wrap;
            gap: 0.65rem;
            margin: 1rem 0 0.75rem;
            padding: 0 0 0.6rem;
            border-bottom: 1px solid #D8E2EF;
        }
        .finops-section-header h3 {
            margin: 0;
            color: #0F172A;
            font-size: 1.08rem;
            line-height: 1.4;
            font-weight: 650;
        }
        .finops-section-header p {
            margin: 0;
            color: #64748B;
            font-size: 0.88rem;
        }
        .st-key-finops-kpis,
        .st-key-finops-unit-filters,
        .st-key-finops-charts {
            width: 100%;
            container-type: inline-size;
        }
        .st-key-finops-kpis [data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            align-items: stretch;
            gap: 0.8rem !important;
        }
        .st-key-finops-kpis [data-testid="stColumn"],
        .st-key-finops-unit-filters [data-testid="stColumn"],
        .st-key-finops-charts [data-testid="stColumn"] {
            box-sizing: border-box;
            width: auto !important;
            min-width: 0 !important;
            flex: none !important;
        }
        .st-key-finops-unit-filters [data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            align-items: end;
            gap: 0.85rem !important;
        }
        .st-key-finops-charts [data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            align-items: stretch;
            gap: 1.15rem !important;
        }
        .st-key-finops-charts [data-testid="stPlotlyChart"] {
            overflow: hidden;
            border: 1px solid #D8E2EF;
            border-radius: 14px;
            background: #FFFFFF;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
        }
        [data-testid="stPlotlyChart"] {
            animation: finops-chart-enter 480ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
        }
        @keyframes finops-chart-enter {
            from {opacity: 0; transform: translateY(10px) scale(0.99);}
            to {opacity: 1; transform: translateY(0) scale(1);}
        }
        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after {
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                scroll-behavior: auto !important;
                transition-duration: 0.01ms !important;
            }
        }
        @container (max-width: 880px) {
            .st-key-finops-unit-filters [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .st-key-finops-kpis [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(6, minmax(0, 1fr));
            }
            .st-key-finops-kpis [data-testid="stColumn"] {
                grid-column: span 2;
            }
            .st-key-finops-kpis [data-testid="stColumn"]:nth-child(4) {
                grid-column: 2 / span 2;
            }
            .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5) {
                grid-column: 4 / span 2;
            }
        }
        @container (max-width: 780px) {
            .st-key-finops-charts [data-testid="stHorizontalBlock"] {
                grid-template-columns: minmax(0, 1fr);
            }
        }
        @container (max-width: 500px) {
            .st-key-finops-unit-filters [data-testid="stHorizontalBlock"] {
                grid-template-columns: minmax(0, 1fr);
            }
            .st-key-finops-kpis [data-testid="stHorizontalBlock"] {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .st-key-finops-kpis [data-testid="stColumn"] {
                grid-column: auto;
            }
        }
        @media (max-width: 700px) {
            [data-testid="stSidebar"] {
                width: min(82vw, 17rem) !important;
                min-width: min(82vw, 17rem) !important;
                max-width: min(82vw, 17rem) !important;
            }
            [data-testid="stSidebar"] > div {
                width: min(82vw, 17rem) !important;
                min-width: min(82vw, 17rem) !important;
            }
            .block-container {padding: 1.25rem 1rem 2rem;}
            .finops-section-header {align-items: flex-start; flex-direction: column;}
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    style_light_metric_card()


def style_light_metric_card() -> None:
    """Style Streamlit metric components as white, responsive KPI cards."""
    st.markdown(
        """
        <style>
        div[data-testid="stMetric"] {
            box-sizing: border-box;
            min-height: 132px;
            height: 100%;
            padding: 17px 17px 15px;
            color: #0F172A;
            background: linear-gradient(145deg, #FFFFFF 0%, #FBFDFF 100%);
            border: 1px solid #D8E2EF;
            border-left: 3px solid #2563EB;
            border-radius: 15px;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.07);
            transition: transform 160ms ease, border-color 160ms ease,
                        box-shadow 160ms ease;
        }
        div[data-testid="stMetric"]:hover {
            transform: translateY(-2px);
            border-color: #93C5FD;
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.1);
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 2) [data-testid="stMetric"] {
            border-left-color: #06B6D4;
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 3) [data-testid="stMetric"] {
            border-left-color: #14B8A6;
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 4) [data-testid="stMetric"] {
            border-left-color: #F59E0B;
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 5) [data-testid="stMetric"] {
            border-left-color: #06B6D4;
        }
        [data-testid="stMetricLabel"] {
            display: flex !important;
            align-items: flex-start !important;
            gap: 0.35rem;
        }
        [data-testid="stMetricLabel"] > div:first-child {
            flex: 1 1 auto;
            min-width: 0;
        }
        [data-testid="stMetricLabel"] > span {
            flex: 0 0 auto;
            margin-top: 0.05rem;
        }
        [data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"] {
            display: block !important;
            overflow: visible !important;
            white-space: normal !important;
        }
        [data-testid="stMetricLabel"] p {
            min-height: 2.75rem;
            margin: 0 0 0.45rem;
            color: #64748B;
            font-size: 0.82rem;
            line-height: 1.35;
            font-weight: 600;
            display: block !important;
            white-space: normal !important;
            overflow: visible !important;
            overflow-wrap: anywhere;
            text-overflow: clip !important;
        }
        div[data-testid="stMetricValue"] {
            color: #0F172A;
            font-size: clamp(1.15rem, 1.75vw, 1.7rem);
            font-weight: 720;
            line-height: 1.2;
            font-variant-numeric: tabular-nums;
        }
        div[data-testid="stMetricDelta"] {
            min-height: 1.1rem;
            margin-top: 0.25rem;
            font-size: 0.76rem;
        }
        @media (max-width: 700px) {
            div[data-testid="stMetric"] {
                min-height: 120px;
                padding: 14px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_metric_card() -> None:
    """Style Streamlit metric components as responsive, rounded KPI cards."""
    st.markdown(
        """
        <style>
        div[data-testid="stMetric"] {
            box-sizing: border-box;
            min-height: 132px;
            height: 100%;
            padding: 17px 17px 15px;
            background: linear-gradient(145deg, #19263B 0%, #172235 72%);
            border: 1px solid #263449;
            border-left: 3px solid #3B82F6;
            border-radius: 15px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.16);
            transition: transform 160ms ease, border-color 160ms ease,
                        box-shadow 160ms ease;
        }
        div[data-testid="stMetric"]:hover {
            transform: translateY(-2px);
            border-color: rgba(59, 130, 246, 0.75);
            box-shadow: 0 12px 28px rgba(0, 0, 0, 0.24);
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 2) [data-testid="stMetric"] {
            border-left-color: #22D3EE;
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 3) [data-testid="stMetric"] {
            border-left-color: #22C55E;
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 4) [data-testid="stMetric"] {
            border-left-color: #F59E0B;
        }
        .st-key-finops-kpis [data-testid="stColumn"]:nth-child(5n + 5) [data-testid="stMetric"] {
            border-left-color: #22D3EE;
        }
        [data-testid="stMetricLabel"] {
            display: flex !important;
            align-items: flex-start !important;
            gap: 0.35rem;
        }
        [data-testid="stMetricLabel"] > div:first-child {
            flex: 1 1 auto;
            min-width: 0;
        }
        [data-testid="stMetricLabel"] > span {
            flex: 0 0 auto;
            margin-top: 0.05rem;
        }
        [data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"] {
            display: block !important;
            overflow: visible !important;
            white-space: normal !important;
        }
        [data-testid="stMetricLabel"] p {
            color: #94A3B8;
            min-height: 2.75rem;
            margin: 0 0 0.45rem;
            font-size: 0.82rem;
            line-height: 1.35;
            font-weight: 600;
            display: block !important;
            white-space: normal !important;
            overflow: visible !important;
            overflow-wrap: anywhere;
            text-overflow: clip !important;
        }
        div[data-testid="stMetricValue"] {
            color: #F8FAFC;
            font-size: clamp(1.15rem, 1.75vw, 1.7rem);
            font-weight: 700;
            line-height: 1.2;
            font-variant-numeric: tabular-nums;
        }
        div[data-testid="stMetricDelta"] {
            min-height: 1.1rem;
            margin-top: 0.25rem;
            font-size: 0.76rem;
        }
        @media (max-width: 700px) {
            div[data-testid="stMetric"] {
                min-height: 120px;
                padding: 14px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_chart(figure: go.Figure) -> go.Figure:
    """Apply FinOpsFlow colors and readable hover, grid, and legend styling."""
    figure.update_layout(
        template="plotly_dark",
        height=340,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        font={
            "family": 'Inter, "Segoe UI", sans-serif',
            "color": COLORS["text"],
            "size": 12,
        },
        colorway=list(CHART_COLORS),
        title_font={"color": COLORS["text"], "size": 16},
        legend={
            "font": {"color": COLORS["text_secondary"]},
            "bgcolor": "rgba(15, 23, 42, 0.78)",
            "bordercolor": COLORS["border"],
            "borderwidth": 0,
        },
        hoverlabel={
            "bgcolor": COLORS["secondary"],
            "bordercolor": COLORS["border"],
            "font": {"color": COLORS["text"], "family": "Inter, sans-serif"},
        },
        margin={"l": 18, "r": 16, "t": 24, "b": 28},
    )
    figure.update_xaxes(
        color=COLORS["text_secondary"],
        gridcolor=COLORS["border"],
        linecolor=COLORS["border"],
        zerolinecolor=COLORS["border"],
        title_font={"color": COLORS["text_secondary"]},
    )
    figure.update_yaxes(
        color=COLORS["text_secondary"],
        gridcolor=COLORS["border"],
        linecolor=COLORS["border"],
        zerolinecolor=COLORS["border"],
        title_font={"color": COLORS["text_secondary"]},
    )
    return figure


def style_light_plotly_chart(figure: go.Figure) -> go.Figure:
    """Apply the shared white, blue, and cyan style to a Plotly chart."""
    figure.update_layout(
        template="plotly_white",
        height=340,
        transition={"duration": 450, "easing": "cubic-in-out"},
        paper_bgcolor=LIGHT_COLORS["card"],
        plot_bgcolor=LIGHT_COLORS["card"],
        font={
            "family": 'Inter, "Segoe UI", sans-serif',
            "color": LIGHT_COLORS["text"],
            "size": 12,
        },
        colorway=list(LIGHT_CHART_COLORS),
        title_font={"color": LIGHT_COLORS["text"], "size": 16},
        legend={
            "font": {"color": "#334155", "size": 12},
            "bgcolor": "rgba(255, 255, 255, 0.92)",
            "bordercolor": LIGHT_COLORS["border"],
            "borderwidth": 1,
        },
        hoverlabel={
            "bgcolor": "#FFFFFF",
            "bordercolor": LIGHT_COLORS["border"],
            "font": {
                "color": LIGHT_COLORS["text"],
                "family": "Inter, sans-serif",
            },
        },
        margin={"l": 48, "r": 24, "t": 28, "b": 44},
    )
    figure.update_xaxes(
        color="#334155",
        gridcolor="#E7EDF5",
        linecolor=LIGHT_COLORS["border"],
        zerolinecolor=LIGHT_COLORS["border"],
        title_font={"color": "#334155", "size": 13},
        automargin=True,
        tickfont={"color": "#334155", "size": 12},
    )
    figure.update_yaxes(
        color="#334155",
        gridcolor="#E7EDF5",
        linecolor=LIGHT_COLORS["border"],
        zerolinecolor=LIGHT_COLORS["border"],
        title_font={"color": "#334155", "size": 13},
        automargin=True,
        tickfont={"color": "#334155", "size": 12},
    )
    return figure


def style_section_header(title: str, description: Optional[str] = None) -> None:
    """Render a consistent section heading with an optional short description."""
    safe_title = escape(title)
    description_html = (
        '<p>{0}</p>'.format(escape(description)) if description else ""
    )
    st.markdown(
        (
            '<div class="finops-section-header"><h3>{0}</h3>{1}</div>'
        ).format(safe_title, description_html),
        unsafe_allow_html=True,
    )


__all__ = [
    "COLORS",
    "CHART_COLORS",
    "LIGHT_COLORS",
    "LIGHT_CHART_COLORS",
    "DASHBOARD_THEMES",
    "apply_dashboard_theme",
    "apply_theme",
    "apply_light_theme",
    "style_metric_card",
    "style_light_metric_card",
    "style_plotly_chart",
    "style_light_plotly_chart",
    "style_dashboard_plotly_chart",
    "style_section_header",
]
