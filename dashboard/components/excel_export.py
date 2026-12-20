"""Create downloadable Excel workbooks from the current filtered results."""
from io import BytesIO

import pandas as pd
import streamlit as st
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


@st.cache_data(max_entries=12, show_spinner=False)
def excel_bytes(frame):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Results", index=False)
        sheet = writer.sheets["Results"]
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            header = column[0]
            header.font = Font(color="FFFFFF", bold=True)
            header.fill = PatternFill("solid", fgColor="17674E")
            width = max(len(str(cell.value or "")) for cell in column[:100])
            sheet.column_dimensions[get_column_letter(header.column)].width = min(42, width + 3)
            for cell in column[1:]:
                if cell.data_type == "f":
                    cell.data_type = "s"
    return output.getvalue()
