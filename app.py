import io
import json
import docx
import google.generativeai as genai
import pandas as pd
from PIL import Image
import streamlit as st

st.set_page_config(
    page_title="M&Q Multi-Format Audit AI System", layout="centered"
)

st.title("🛡️ M&Q Audit & Verification System")
st.caption(
    "Manufacturing & Quality Plan Inspector (PDF, Word, Excel, Images"
    " Support)"
)

# User API Key Input
api_key = st.text_input("🔑 Enter Gemini API Key", type="password")


def extract_file_data(uploaded_file):
  """Helper function to convert uploaded files into readable format for AI"""
  file_type = uploaded_file.name.split(".")[-1].lower()

  if file_type in ["jpg", "jpeg", "png"]:
    img = Image.open(uploaded_file)
    return img

  elif file_type == "pdf":
    pdf_bytes = uploaded_file.read()
    return {"mime_type": "application/pdf", "data": pdf_bytes}

  elif file_type in ["xlsx", "xls"]:
    df = pd.read_excel(uploaded_file)
    excel_text = (
        f"Excel Document Content ({uploaded_file.name}):\n" + df.to_string()
    )
    return excel_text

  elif file_type in ["docx", "doc"]:
    doc = docx.Document(uploaded_file)
    full_text = []
    for para in doc.paragraphs:
      if para.text:
        full_text.append(para.text)
    for table in doc.tables:
      for row in table.rows:
        row_data = [cell.text.strip() for cell in row.cells]
        full_text.append(" | ".join(row_data))
    doc_text = f"Word Document Content ({uploaded_file.name}):\n" + "\n".join(
        full_text
    )
    return doc_text

  return None


if api_key:
  genai.configure(api_key=api_key)
  model = genai.GenerativeModel("gemini-1.5-flash")

  st.subheader("📄 Upload Audit Documents")

  uploaded_mq = st.file_uploader(
      "Upload M&Q Document (Sketch / Requirement Sizes / Operations)",
      type=["pdf", "png", "jpg", "jpeg", "docx", "xlsx", "xls"],
      key="mq_file",
  )

  master_drawing = st.file_uploader(
      "Optional: Master Engineering Drawing / File",
      type=["pdf", "png", "jpg", "jpeg", "docx", "xlsx", "xls"],
      key="master_file",
  )

  if st.button("🔍 Run Full M&Q Audit", type="primary"):
    if uploaded_mq:
      with st.spinner(
          "AI is processing documents, checking typos, dimensions, and"
          " tolerances..."
      ):
        try:
          mq_content = extract_file_data(uploaded_mq)

          prompt_text = """
                    You are an Expert Mechanical Quality & Process Auditor. 
                    Perform a comprehensive audit on the uploaded M&Q document (which may contain sketches, requirement size tables, or operation sheets).
                    
                    Tasks:
                    1. Check the M&Q sketch pages/section against the M&Q operations table / requirement size pages/section.
                    2. Identify any typing errors (typos), dimensional mismatches, or tolerance discrepancies between the sketch annotations and the required size tables.
                    3. If a Master Drawing / Reference file is provided, cross-verify all sizes and tolerances against it as well (Ensure exact match of dimensions and tolerances).
                    
                    Output ONLY a raw JSON array of objects with the exact keys:
                    [
                      {
                        "feature": "L4 (Step Length / Tolerance)",
                        "drawing_val": "772 ±0.1 mm",
                        "sketch_val": "772 mm",
                        "ops_table_val": "722 mm",
                        "status": "FAIL",
                        "remarks": "Typo in Operations table (722 mm instead of 772 mm). Tolerance missing."
                      }
                    ]
                    Do NOT wrap in markdown codeblocks. Output raw JSON only.
                    """

          contents = [mq_content, prompt_text]

          if master_drawing:
            master_content = extract_file_data(master_drawing)
            contents.append(master_content)

          response = model.generate_content(contents)
          clean_res = (
              response.text.replace("```json", "").replace("```", "").strip()
          )
          audit_data = json.loads(clean_res)

          st.subheader("📊 M&Q Audit Results")
          for item in audit_data:
            if item["status"] == "FAIL":
              st.error(
                  f"❌ **{item['feature']} — ERROR DETECTED!**\n\nDrawing:"
                  f" **{item.get('drawing_val', 'N/A')}** | Sketch:"
                  f" **{item.get('sketch_val', 'N/A')}** | Operations Table:"
                  f" **{item.get('ops_table_val', 'N/A')}**\n\n*Remarks:* "
                  f" {item.get('remarks', '')}"
              )
            else:
              st.success(
                  f"✅ **{item['feature']}**: {item.get('sketch_val', '')}"
                  " (Passed / Matched)"
              )

          # Download Excel Report
          df_out = pd.DataFrame(audit_data)
          buffer = io.BytesIO()
          with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df_out.to_excel(writer, index=False, sheet_name="MQ_Audit_Report")

          st.download_button(
              label="📥 Download M&Q Audit Excel Report",
              data=buffer.getvalue(),
              file_name="MNQ_Audit_Report.xlsx",
              mime=(
                  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              ),
          )

        except Exception as e:
          st.error(
              f"Audit Execution Error: {e}. Please ensure the uploaded file is"
              " clear and readable."
          )
    else:
      st.warning("Please upload the M&Q document to start the audit.")
else:
  st.info("Please enter your Gemini API Key above to unlock.")
