import io
import json
import docx
from google import genai
from google.genai import types
import pandas as pd
from PIL import Image
import streamlit as st

st.set_page_config(page_title="M&Q 2-Page Audit", layout="centered")
st.title("⚡ M&Q 2-Page Fast Audit")

api_key = st.text_input("🔑 Gemini API Key", type="password")


def to_part(f):
  ext = f.name.split(".")[-1].lower()
  f.seek(0)
  if ext in ["png", "jpg", "jpeg"]:
    img = Image.open(f).convert("RGB")
    w, h = img.size
    if max(w, h) > 1280:
      s = 1280 / max(w, h)
      img = img.resize((int(w * s), int(h * s)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")
  if ext == "pdf":
    return types.Part.from_bytes(data=f.read(), mime_type="application/pdf")
  if ext in ["xlsx", "xls"]:
    sheets = pd.read_excel(f, sheet_name=None)
    return "\n".join(
        f"[{k}]\n{v.dropna(how='all').to_string(index=False)}"
        for k, v in sheets.items()
    )
  if ext in ["docx", "doc"]:
    d = docx.Document(f)
    p = [x.text.strip() for x in d.paragraphs if x.text.strip()]
    t = [
        " | ".join(c.text.strip() for c in r.cells if c.text.strip())
        for tb in d.tables
        for r in tb.rows
    ]
    return "\n".join(p + t)
  return None


if api_key:
  client = genai.Client(api_key=api_key)
  mq_file = st.file_uploader(
      "Upload 2-Page File (PDF, Image, Word, Excel)",
      type=["pdf", "png", "jpg", "jpeg", "docx", "xlsx", "xls"],
  )

  if st.button("⚡ Run Fast Audit", type="primary"):
    if not mq_file:
      st.warning("Please upload the 2-page file.")
    else:
      with st.spinner("Checking 2 pages..."):
        try:
          prompt = (
              "Audit these 2 pages fast. Compare sketch sizes/tolerances with"
              " required/inspection sizes. Ignore unlabeled, unnamed, unannotated"
              " sketch dimensions across all views if omitted from the sheet."
              " Check tolerance class match regardless of case (e.g. e9 =="
              " E9). Include accuracy_pct (0-100) and short remarks (<10"
              " words). Output raw JSON list only: "
              '[{"feature":"","sketch_val":"","sheet_val":"","status":"PASS/FAIL","accuracy_pct":95,"remarks":""}]'
          )
          res = client.models.generate_content(
              model="gemini-2.5-flash",
              contents=[to_part(mq_file), prompt],
              config=types.GenerateContentConfig(temperature=0.1),
          )
          txt = res.text.strip()
          if txt.startswith("```"):
            txt = txt.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
          data = json.loads(txt)

          for item in data:
            acc = item.get("accuracy_pct", "N/A")
            if item.get("status") == "FAIL":
              st.error(
                  f"❌ **{item.get('feature','')}** ({acc}%) | Sketch:"
                  f" **{item.get('sketch_val','')}** vs Sheet:"
                  f" **{item.get('sheet_val','')}** — {item.get('remarks','')}"
              )
            else:
              st.success(
                  f"✅ **{item.get('feature','')}** ({acc}%):"
                  f" {item.get('sketch_val','')}"
              )

          out = io.BytesIO()
          with pd.ExcelWriter(out, engine="openpyxl") as w:
            pd.DataFrame(data).to_excel(w, index=False, sheet_name="Audit")
          st.download_button(
              "📥 Download Excel",
              out.getvalue(),
              "2Page_Audit.xlsx",
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
          )
        except Exception as e:
          st.error(f"Error: {e}")
