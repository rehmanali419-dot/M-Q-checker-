import io
import json
import docx
from google import genai
from google.genai import types
import pandas as pd
from PIL import Image, ImageEnhance
import streamlit as st

st.set_page_config(page_title="M&Q Sketch & Sizes Audit", layout="centered")
st.title("⚡ M&Q Sketch & Sizes Verification")

api_key = st.text_input("🔑 Gemini API Key", type="password")

if "sketch_bytes" not in st.session_state:
  st.session_state.sketch_bytes = None
if "sketch_name" not in st.session_state:
  st.session_state.sketch_name = None
if "sketch_src_id" not in st.session_state:
  st.session_state.sketch_src_id = None

if "sizes_bytes" not in st.session_state:
  st.session_state.sizes_bytes = None
if "sizes_name" not in st.session_state:
  st.session_state.sizes_name = None
if "sizes_src_id" not in st.session_state:
  st.session_state.sizes_src_id = None


def prepare_image_bytes(raw_bytes: bytes, max_side: int = 1600) -> bytes:
  img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
  img = ImageEnhance.Contrast(img).enhance(1.18)
  img = ImageEnhance.Sharpness(img).enhance(1.18)
  w, h = img.size
  if max(w, h) > max_side:
    scale = max_side / float(max(w, h))
    img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
  buf = io.BytesIO()
  img.save(buf, format="JPEG", quality=90)
  return buf.getvalue()


def file_to_part(raw_bytes: bytes, filename: str):
  ext = filename.split(".")[-1].lower() if "." in filename else "jpg"
  if ext in ["png", "jpg", "jpeg"]:
    clean_jpg = prepare_image_bytes(raw_bytes)
    return types.Part.from_bytes(data=clean_jpg, mime_type="image/jpeg")
  if ext == "pdf":
    return types.Part.from_bytes(data=raw_bytes, mime_type="application/pdf")
  if ext in ["xlsx", "xls"]:
    sheets = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=None)
    return "\n".join(
        f"[{k}]\n{v.dropna(how='all').to_string(index=False)}"
        for k, v in sheets.items()
    )
  if ext in ["docx", "doc"]:
    d = docx.Document(io.BytesIO(raw_bytes))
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

  st.subheader("1️⃣ Sketch Picture")
  sk_cam = st.camera_input("📸 Direct Camera (Sketch)", key="sk_cam_direct")
  sk_gal = st.file_uploader(
      "🖼️ Ya Gallery / File se Sketch chunein",
      type=["png", "jpg", "jpeg", "pdf", "docx", "xlsx", "xls"],
      key="sk_gal_direct",
  )

  if sk_cam is not None:
    cam_data = sk_cam.getvalue()
    cam_tag = ("cam", len(cam_data), cam_data[:32])
    if st.session_state.sketch_src_id != cam_tag:
      st.session_state.sketch_bytes = cam_data
      st.session_state.sketch_name = "sketch_direct_cam.jpg"
      st.session_state.sketch_src_id = cam_tag

  if sk_gal is not None:
    gal_data = sk_gal.getvalue()
    gal_tag = ("gal", sk_gal.name, len(gal_data))
    if st.session_state.sketch_src_id != gal_tag:
      st.session_state.sketch_bytes = gal_data
      st.session_state.sketch_name = sk_gal.name
      st.session_state.sketch_src_id = gal_tag

  st.divider()

  st.subheader("2️⃣ Sizes Verification Picture")
  sz_cam = st.camera_input(
      "📸 Direct Camera (Sizes Verification)", key="sz_cam_direct"
  )
  sz_gal = st.file_uploader(
      "🖼️ Ya Gallery / File se Sizes Verification chunein",
      type=["png", "jpg", "jpeg", "pdf", "docx", "xlsx", "xls"],
      key="sz_gal_direct",
  )

  if sz_cam is not None:
    sz_cam_data = sz_cam.getvalue()
    sz_cam_tag = ("cam", len(sz_cam_data), sz_cam_data[:32])
    if st.session_state.sizes_src_id != sz_cam_tag:
      st.session_state.sizes_bytes = sz_cam_data
      st.session_state.sizes_name = "sizes_direct_cam.jpg"
      st.session_state.sizes_src_id = sz_cam_tag

  if sz_gal is not None:
    sz_gal_data = sz_gal.getvalue()
    sz_gal_tag = ("gal", sz_gal.name, len(sz_gal_data))
    if st.session_state.sizes_src_id != sz_gal_tag:
      st.session_state.sizes_bytes = sz_gal_data
      st.session_state.sizes_name = sz_gal.name
      st.session_state.sizes_src_id = sz_gal_tag

  if st.session_state.sketch_bytes or st.session_state.sizes_bytes:
    st.subheader("🖼️ Active Pictures Preview")
    col1, col2 = st.columns(2)
    with col1:
      if st.session_state.sketch_bytes:
        try:
          st.image(
              Image.open(io.BytesIO(st.session_state.sketch_bytes)),
              caption=f"Sketch: {st.session_state.sketch_name}",
              use_container_width=True,
          )
        except Exception:
          st.caption(f"Sketch File: {st.session_state.sketch_name}")
      else:
        st.info("Sketch abhi add nahi hua")

    with col2:
      if st.session_state.sizes_bytes:
        try:
          st.image(
              Image.open(io.BytesIO(st.session_state.sizes_bytes)),
              caption=f"Sizes Sheet: {st.session_state.sizes_name}",
              use_container_width=True,
          )
        except Exception:
          st.caption(f"Sizes File: {st.session_state.sizes_name}")
      else:
        st.info("Sizes Verification abhi add nahi hua")

    if st.button("🗑️ Clear Both Pictures"):
      st.session_state.sketch_bytes = None
      st.session_state.sketch_name = None
      st.session_state.sketch_src_id = None
      st.session_state.sizes_bytes = None
      st.session_state.sizes_name = None
      st.session_state.sizes_src_id = None
      st.rerun()

  if st.button("⚡ Run Audit", type="primary"):
    if not st.session_state.sketch_bytes or not st.session_state.sizes_bytes:
      st.warning("Dono pictures (Sketch aur Sizes Verification) add karein.")
    else:
      with st.spinner("Verifying Sketch vs Sizes..."):
        try:
          parts = []
          sk_part = file_to_part(
              st.session_state.sketch_bytes, st.session_state.sketch_name
          )
          sz_part = file_to_part(
              st.session_state.sizes_bytes, st.session_state.sizes_name
          )
          if sk_part:
            parts.append(sk_part)
          if sz_part:
            parts.append(sz_part)

          prompt = (
              "Compare the M&Q sketch picture with the sizes verification "
              "picture. "
              "Rules: "
              "1) For ALL drawing sketch views, if a dimension has NO label, name, "
              "or annotation and is omitted from the sizes/inspection sheet, ignore it. "
              "2) Verify tolerance classes (such as e9 vs E9) match regardless of "
              "uppercase or lowercase. "
              "3) Check typos, dimension mismatches, and tolerance mismatches. "
              "4) Include accuracy_pct (0-100) showing confidence for each item, "
              "and short remarks. "
              "Return a JSON array of objects with keys: feature, sketch_val, "
              "sheet_val, status, accuracy_pct, remarks."
          )

          res = client.models.generate_content(
              model="gemini-2.5-flash",
              contents=parts + [prompt],
              config=types.GenerateContentConfig(
                  temperature=0.1,
                  response_mime_type="application/json",
                  thinking_config=types.ThinkingConfig(thinking_budget=0),
              ),
          )

          data = json.loads(res.text)
          if isinstance(data, dict):
            data = data.get("results") or data.get("items") or [data]

          st.subheader("📊 Audit Results")
          for item in data:
            acc = item.get("accuracy_pct", "N/A")
            if str(item.get("status", "")).upper() == "FAIL":
              st.error(
                  f"❌ **{item.get('feature', '')}** (Accuracy: **{acc}%**) | "
                  f"Sketch: **{item.get('sketch_val', '')}** vs Sheet: "
                  f"**{item.get('sheet_val', '')}** — {item.get('remarks', '')}"
              )
            else:
              st.success(
                  f"✅ **{item.get('feature', '')}** (Accuracy: **{acc}%**): "
                  f"{item.get('sketch_val', '')}"
              )

          out = io.BytesIO()
          with pd.ExcelWriter(out, engine="openpyxl") as w:
            pd.DataFrame(data).to_excel(w, index=False, sheet_name="Audit")
          st.download_button(
              "📥 Download Excel Report",
              out.getvalue(),
              "MQ_Audit_Report.xlsx",
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
          )
        except Exception as e:
          st.error(f"Error: {e}")
