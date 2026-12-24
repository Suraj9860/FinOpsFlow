"""Upload, clean, validate, and load cloud-cost CSV data."""

import duckdb
import pandas as pd
import streamlit as st

import database
from utils.theme import apply_dashboard_theme, style_section_header


def render() -> None:
    """Render the cloud-cost upload and preprocessing workflow."""
    apply_dashboard_theme()
    st.caption("FINOPS ANALYTICS")
    st.title("Cloud Cost Data Ingestion")
    st.write(
        "Upload a CSV with cloud cost records. The data is validated and cleaned "
        "before it replaces the cloud-cost table in DuckDB."
    )
    st.caption(
        "Required columns: record_id, date, cloud_provider, service, department, "
        "team, project, cost_usd"
    )

    uploaded_file = st.file_uploader(
        "Upload cloud cost CSV",
        type=["csv"],
        key="cloud_cost_csv_upload",
    )
    if uploaded_file is None:
        st.info("Choose a CSV file to preview and validate its records.")
        return

    try:
        uploaded_file.seek(0)
        source_frame = pd.read_csv(uploaded_file)
        cleaned_frame = database.preprocess_cloud_costs(source_frame)
    except (
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
        UnicodeDecodeError,
        ValueError,
    ) as error:
        st.error("The uploaded CSV could not be cleaned and validated.")
        st.code(str(error))
        return

    removed_rows = len(source_frame) - len(cleaned_frame)
    summary = st.columns(3)
    summary[0].metric("Uploaded records", len(source_frame))
    summary[1].metric("Valid records", len(cleaned_frame))
    summary[2].metric("Blank rows removed", removed_rows)

    style_section_header("CLEANED PREVIEW")
    st.dataframe(cleaned_frame.head(100), width="stretch")
    if len(cleaned_frame) > 100:
        st.caption(
            "Showing the first 100 of {:,} validated records.".format(len(cleaned_frame))
        )

    if st.button("Load validated cloud costs", type="primary"):
        try:
            loaded_rows = database.load_cloud_costs_frame(cleaned_frame)
        except (duckdb.Error, OSError, ValueError) as error:
            st.error("The validated cloud costs could not be saved to DuckDB.")
            st.code(str(error))
            return
        st.success(
            "Loaded {:,} cloud-cost records. Open Uploaded Cost Analysis to review them."
            .format(loaded_rows)
        )
