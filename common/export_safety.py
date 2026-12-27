"""Spreadsheet-safe UI downloads with selected-data provenance."""
def safe_csv(frame):
    from common.sql_analytics import provenance
    def cell(v):
        return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
    out=frame.copy()
    if 'data_provenance' not in out.columns: out['data_provenance']=provenance()
    for column in out.columns: out[column]=out[column].map(cell)
    return out.to_csv(index=False)
