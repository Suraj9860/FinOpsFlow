"""On-demand resource investigation within the existing Cloud Cost Analysis page."""
import streamlit as st
from common.export_safety import safe_csv
from common.interactive_analytics import (DIMENSIONS,ORDERS,rank_categories,category_details,
    chart_categories,rank_figure,scope_key)
from common.presentation import chart,money
from common.sql_analytics import aggregate, query

DRIVERS={
    "Providers":"Compare the selected provider's service mix, commitments, usage and rates.",
    "Services":"Review usage, resource sizes, pricing and commitment eligibility with the service owner.",
    "Regions":"Review workloads, regional pricing and transfer patterns; validate operational constraints.",
    "Departments":"Review ownership, budgets and service consumption with the business-unit owner.",
    "Resources":"Review utilization and configuration with the resource owner before proposing changes.",
    "Charge categories":"Reconcile the charge classification, credits and invoice terms with finance.",
}


def cost_columns(currency,dimension="Category"):
    return {"category":st.column_config.TextColumn(dimension),
        "billed":st.column_config.NumberColumn(f"Billed ({currency})",format="%.2f"),
        "effective":st.column_config.NumberColumn(f"Effective ({currency})",format="%.2f"),
        "records":st.column_config.NumberColumn("Charge rows",format="%d")}


@st.fragment
def render_cost_explorer(ctx,measure):
    """Widget interactions rerun this section, not the full dashboard."""
    currency=ctx[3]
    context_id=scope_key(ctx,measure)
    st.subheader("Interactive Cost Explorer")
    st.caption("Explore one cost dimension at a time. This investigation uses the current billing and resource filters without changing them.")
    a,b,c=st.columns([1.2,1.15,.75])
    label=a.selectbox("Explore costs by",list(DIMENSIONS),index=1,key="explore054_dim_"+context_id)
    order=b.selectbox("Rank by",ORDERS,key="explore054_rank_"+context_id)
    limit=c.selectbox("Top categories",[10,20,50],key="explore054_limit_"+context_id)
    dimension=DIMENSIONS[label]
    data=aggregate(dimension,ctx)
    if data.empty:
        st.info("No matching billing records for this dimension.")
        return
    ranked,top=rank_categories(data,measure,order,limit)
    chart_id=scope_key(ctx,measure,dimension,order,limit,tuple(top.category))
    st.caption(f"Showing {len(top):,} of {len(ranked):,} categories · signed amounts include credits. Select a bar to inspect it, or use the category menu (a menu choice takes precedence).")
    event=chart(rank_figure(top,measure,currency,label),max(320,min(850,len(top)*25+100)),
                key="explore054_chart_"+chart_id,on_select="rerun",selection_mode="points")
    picked=chart_categories(event,top.category.astype(str)) if event is not None else ()
    options=[None,*top.category.astype(str).tolist()]
    manual=st.selectbox("Inspect category",options,format_func=lambda x:"Use chart selection / no selection" if x is None else x,
                        key="explore054_category_"+chart_id)
    selected=(manual,) if manual is not None else picked
    st.dataframe(top,hide_index=True,width="stretch",column_config=cost_columns(currency,label))
    st.download_button("Export full category ranking",safe_csv(ranked),f"{dimension}_cost.csv","text/csv",
                       key="explore054_export_"+chart_id,on_click="ignore")
    if not selected:
        return
    selection=ranked[ranked.category.astype(str).isin(selected)]
    details,detail=category_details(ctx,query,dimension,selected)
    details=details.sort_values(measure,ascending=False)
    with st.container(border=True):
        st.markdown("#### Selected category investigation")
        # Use plain text for imported labels rather than interpreting markdown.
        st.text(", ".join(selected))
        slots=st.columns(3)
        slots[0].metric(f"Net {measure} cost",money(selection[measure].sum(),currency))
        slots[1].metric("Charge rows",f"{int(selection.records.sum()):,}")
        slots[2].metric("Detail groups",f"{len(details):,}")
        st.info(DRIVERS[label]+" High spending alone does not establish waste or verified savings.")
        st.dataframe(details.head(50),hide_index=True,width="stretch",
            column_config={**cost_columns(currency),"provider":"Provider","detail":"Region" if detail=="RegionName" else "Service"})
        if len(details)>50:st.caption("Showing the first 50 groups. The CSV includes all groups.")
        st.download_button("Export selected category detail",safe_csv(details),"selected_category_detail.csv","text/csv",
            key="explore054_detail_"+chart_id,on_click="ignore")
