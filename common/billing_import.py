"""Session-isolated, validated billing imports into the existing daily schema."""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO
import re
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

FIELDS = ('ChargePeriodStart','ProviderName','ServiceName','RegionName','ResourceId','BillingCurrency','BilledCost','EffectiveCost','ChargeCategory','BusinessUnit')
REQUIRED = ('ChargePeriodStart','ProviderName','ServiceName','BillingCurrency','BilledCost','EffectiveCost')
ALIASES = {'ProviderName':('ProviderName','Provider'), 'RegionName':('RegionName','RegionId')}
MAX_ROWS = 300_000
MAX_BYTES = 25*1024*1024
SCHEMA = pa.schema([(c,pa.date32() if c=='ChargePeriodStart' else pa.decimal128(20,2) if c in ('BilledCost','EffectiveCost') else pa.string()) for c in FIELDS])

def read_file(data, name):
    if not data or len(data)>MAX_BYTES:
        raise ValueError("Choose a nonempty CSV or Parquet file up to 25 MB.")
    if name.lower().endswith('.csv'):
        df=pd.read_csv(BytesIO(data),dtype=str,keep_default_na=False,nrows=MAX_ROWS+1,encoding='utf-8-sig')
    elif name.lower().endswith('.parquet'):
        pf=pq.ParquetFile(BytesIO(data))
        if pf.metadata.num_rows>MAX_ROWS: raise ValueError("Import limit is 300,000 rows.")
        if sum(pf.metadata.row_group(i).total_byte_size for i in range(pf.metadata.num_row_groups)) > 250*1024*1024:
            raise ValueError("Uncompressed Parquet exceeds the 250 MB limit.")
        df=pf.read().to_pandas()
    else: raise ValueError("Only CSV and Parquet are supported.")
    if df.empty or len(df)>MAX_ROWS: raise ValueError("Import must contain 1–300,000 rows.")
    return df

def mapping_defaults(columns):
    return {c: next((a for a in ALIASES.get(c,(c,)) if a in columns), None) for c in FIELDS}

def parse_date(x):
    if x is None or pd.isna(x): raise ValueError("missing date")
    if isinstance(x,date) and not isinstance(x,datetime): return x
    if isinstance(x,datetime):
        return (x.astimezone(timezone.utc) if x.tzinfo else x).date()
    s=str(x).strip()
    if not re.match(r'^\d{4}-\d{2}-\d{2}(?:$|[T ])',s):
        raise ValueError("use ISO dates (YYYY-MM-DD) or ISO timestamps")
    d=pd.Timestamp(s)
    if pd.isna(d): raise ValueError("missing date")
    return (d.tz_convert('UTC') if d.tzinfo else d).date()

def parse_money(x):
    try:
        d=Decimal(str(x).strip())
        if not d.is_finite() or abs(d)>=Decimal('1000000000000000000') or d!=d.quantize(Decimal('0.01')):
            raise ValueError("cost must have finite cent precision (maximum 18 integer digits)")
        return d.quantize(Decimal('0.01'))
    except InvalidOperation: raise ValueError("invalid monetary value") from None

def clean_text(x,required=False):
    if not pd.api.types.is_scalar(x): raise ValueError("expected a scalar text field")
    s='' if x is None or pd.isna(x) else str(x).strip()
    if not s and required: raise ValueError("required text is blank")
    if len(s)>1024: raise ValueError("text field exceeds 1,024 characters")
    return s or 'Unknown'

def normalize(df, mapping):
    if df.empty or len(df)>MAX_ROWS: raise ValueError("Import must contain 1–300,000 rows.")
    missing=[c for c in REQUIRED if mapping.get(c) not in df.columns]
    if missing: raise ValueError("Map required fields: "+', '.join(missing))
    selected=[mapping.get(c) for c in FIELDS if mapping.get(c) is not None]
    if len(set(selected))!=len(selected): raise ValueError("Map each source column only once.")
    if not set(selected).issubset(df.columns): raise ValueError("Unknown mapped column.")
    cols={c:[] for c in FIELDS}; filled={c:0 for c in FIELDS if c not in REQUIRED}
    index={c:df.columns.get_loc(mapping[c]) for c in FIELDS if mapping.get(c) is not None}
    for i,row in enumerate(df.itertuples(index=False,name=None),2):
        for c in FIELDS:
            x=row[index[c]] if c in index else None
            try:
                if c=='ChargePeriodStart': v=parse_date(x)
                elif c in ('BilledCost','EffectiveCost'): v=parse_money(x)
                else:
                    v=clean_text(x,c in REQUIRED)
                    if c=='BillingCurrency':
                        v=v.upper()
                        if not re.fullmatch(r'[A-Z]{3}',v): raise ValueError("currency must be a three-letter code")
                    if c in filled and v=='Unknown': filled[c]+=1
                cols[c].append(v)
            except (ValueError,TypeError,OverflowError) as exc:
                raise ValueError(f"Row {i}, {c}: {exc}") from None
    table=pa.Table.from_pydict(cols,schema=SCHEMA)
    frame=table.to_pandas()
    duplicates=int(frame.duplicated().sum())
    totals={}
    for currency, group in frame.groupby('BillingCurrency'):
        billed=sum(group.BilledCost,Decimal(0)); effective=sum(group.EffectiveCost,Decimal(0))
        if sum(abs(x) for x in group.BilledCost)>Decimal('90000000000000000') or sum(abs(x) for x in group.EffectiveCost)>Decimal('90000000000000000'):
            raise ValueError("Currency total exceeds safe integer-cent aggregation limits.")
        totals[currency]={'rows':len(group),'billed':str(billed),'effective':str(effective)}
    return table, {'rows':len(frame),'duplicate_rows':duplicates,'unknown_fields':filled,'totals':totals}

def render_import():
    import streamlit as st
    import hashlib
    from uuid import uuid4
    st.subheader("Billing Data Hub")
    st.caption("Import a normalized/FOCUS-inspired billing subset or manually map AWS, Azure or GCP export columns. This is not a full provider export adapter or FOCUS compliance certification.")
    st.warning("Only upload billing data you are authorized to process. Use local CMD for confidential exports, not a public Streamlit deployment. Imports stay in this browser session's server memory, not the demo warehouse; server restarts discard them.")
    source=st.file_uploader("CSV or Parquet (up to 25 MB / 300k rows)", type=['csv','parquet'],key='billing_upload050_'+str(st.session_state.get('upload_epoch050',0)))
    if source is None: return
    data=source.getvalue(); fingerprint=hashlib.sha256(data).hexdigest()[:16]
    try: df=read_file(data,source.name)
    except Exception as e: st.error(f"Cannot read file: {e}"); return
    st.caption(f"{len(df):,} source rows · {len(df.columns)} columns. Daily grouping uses the charge start timestamp (UTC when offset is supplied); long charge periods are not prorated.")
    defaults=mapping_defaults(df.columns); options=[None,*df.columns.tolist()]
    with st.form('import_map_'+fingerprint):
        selections={}
        columns=st.columns(2)
        for i,c in enumerate(FIELDS):
            selections[c]=columns[i%2].selectbox(c+(' *' if c in REQUIRED else ''),options,index=options.index(defaults[c]),format_func=lambda x: "Not mapped" if x is None else str(x))
        st.caption("Both cost fields are required. No currency conversion or cost rounding. Sub-cent files require pre-aggregation to cents. Blank optional dimensions become Unknown. Exact duplicate normalized rows are reported, not removed.")
        submitted=st.form_submit_button("Validate and prepare import",type='primary')
    if submitted:
        try:
            table,summary=normalize(df,selections)
            st.session_state['pending_import050']=(fingerprint,table,summary)
        except Exception as e:
            st.session_state.pop('pending_import050',None); st.error(str(e)); return
    pending=st.session_state.get('pending_import050')
    if pending is None or pending[0]!=fingerprint: return
    _,table,summary=pending
    st.success(f"Validation passed: {summary['rows']:,} rows; required fields valid.")
    st.write("Exact duplicate normalized rows:",summary['duplicate_rows'])
    st.dataframe(pd.DataFrame.from_dict(summary['totals'],orient='index').rename_axis('Currency'))
    with st.expander("Optional fields populated as Unknown"): st.json(summary['unknown_fields'])
    confirm=st.checkbox("I have reviewed duplicates and mapping. Keep all charge rows.",key='import_confirm_'+fingerprint)
    if st.button("Activate imported dataset",disabled=not confirm,type='primary'):
        st.session_state['imported_billing050']={'table':table,'summary':summary,'revision':'import:'+uuid4().hex,'name':source.name}
        st.session_state['switch_to_import050']=True
        st.session_state.pop('pending_import050',None)
        st.rerun()
