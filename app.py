import io
import google.generativeai as genai
from PIL import Image
import streamlit as st

try:
  import pillow_heif

  pillow_heif.register_heif_opener()
  HEIC_SUPPORTED = True
except ImportError:
  HEIC_SUPPORTED = False

st.set_page_config(
    page_title="M&Q Document Checker (100% Precision Engine)", layout="wide"
)
st.title("📋 M&Q Engineering Document Checker")
st.write(
    "Upload Engineering Drawings and Inspection Sheets from Camera, Gallery, or"
    " PDF for fast cross-verification."
)

if not HEIC_SUPPORTED:
  st.info(
      "💡 Add `pillow-heif` to `requirements.txt` so gallery `.heic`/`.heif`"
      " photos open without error."
  )

api_key = st.sidebar.text_input("Enter Gemini API Key", type="password")
if api_key:
  genai.configure(api_key=api_key)
else:
  st.warning("Please enter your Gemini API Key in the sidebar to proceed.")

# type=None allows gallery images with missing/uppercase extensions or varied formats
uploaded_files = st.file_uploader(
    "Choose Drawing & Inspection Sheet Pictures/Files (Camera or Gallery)",
    type=None,
    accept_multiple_files=True,
)

SYSTEM_PROMPT = """
Aap ek expert M&Q Engineering Document Checker hain. Drawing Sketch aur Inspection Sheet/Table ko compare kar ke exact discrepancies report karein.

RULES:
1. LABELED ONLY: Drawing ke kisi bhi view ke jis size/callout ka label/name/annotation ho (D1, D4, D5, L1, TL, RA, DG1, H, PCD, etc.), usay inspection sheet se match karein. Sketch views ke jin sizes ka label/name/annotation na ho aur wo inspection sheet mein na hon, unhein ignore karein.
2. TOLERANCE CLASS (CASE-SENSITIVE): Tolerance classes (e9, E9, h8, H7, p9, P9, j6, k6, ya koi bhi class) ka letter, case (small/capital), aur number 100% exact match hona chahiye. Farak ho to MISMATCH likhein.
3. TL SIZE & FACE: Total length (jaise TL=3670 / TL_3670) aur Face annotations (Face "A" / "B") ka exact farak clear batayein.
4. FIT & TEXT NOTES: Dimensions ke sath text/notes (jaise "SHRINK FIT" vs "Shrink Fit As Per Shell Bore") lafz-ba-lafz check kar ke farak highlight karein.
5. HANDWRITING & DATES: Pen se likhi handwriting, dates (jaise 01/09/26), signatures, ya Urdu/English manual notes ko alag section mein likhein.
6. CONFIDENCE %: Overall confidence % aur har row ke status mein confidence % dein. Agar blurry/unclear ho to "⚠️ DOUBTFUL (X%)" likh kar wajah batayein.

OUTPUT FORMAT:
**Overall Verification Confidence Score: X%**
| S.No | Parameter / Label | Drawing Size & Specs | Inspection Sheet Size & Specs | Match Status (Confidence %) |
### Discrepancies & Observations
### Uncertain / Doubtful Inspections
### Handwritten Notes & Manual Corrections
"""

CANDIDATE_MODELS = [
    "gemini-flash-latest",
    "gemini-2.5-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
]


def get_working_model(content_inputs):
  last_error = None
  gen_config = genai.types.GenerationConfig(temperature=0.0)
  for model_name in CANDIDATE_MODELS:
    try:
      model = genai.GenerativeModel(model_name)
      response = model.generate_content(
          content_inputs, generation_config=gen_config
      )
      return response, model_name
    except Exception as e:
      last_error = e
      continue
  raise last_error


def is_pdf_file(uploaded_file):
  mime = (uploaded_file.type or "").lower()
  name = (uploaded_file.name or "").lower()
  return mime == "application/pdf" or name.endswith(".pdf")


def load_image_from_upload(uploaded_file, file_bytes):
  image = Image.open(io.BytesIO(file_bytes))
  if image.mode not in ("RGB", "L"):
    image = image.convert("RGB")
  image.thumbnail((1280, 1280))
  return image


if st.button("Run Verification Check"):
  if not api_key:
    st.error("API Key missing! Please input API key first in the sidebar.")
  elif not uploaded_files:
    st.error("Please upload at least one image or document file.")
  else:
    with st.spinner("Optimizing files & running verification..."):
      try:
        content_inputs = [SYSTEM_PROMPT]
        st.subheader("Uploaded Pictures / Documents Preview:")
        cols = st.columns(min(len(uploaded_files), 4))
        valid_items = 0

        for idx, uploaded_file in enumerate(uploaded_files):
          file_bytes = uploaded_file.getvalue()
          display_name = uploaded_file.name or f"File_{idx+1}"

          if is_pdf_file(uploaded_file):
            content_inputs.append(
                {"mime_type": "application/pdf", "data": file_bytes}
            )
            valid_items += 1
            with cols[idx % 4]:
              st.info(f"📄 PDF Document {idx+1}: {display_name}")
          else:
            try:
              image = load_image_from_upload(uploaded_file, file_bytes)
              content_inputs.append(image)
              valid_items += 1
              with cols[idx % 4]:
                st.image(
                    image,
                    caption=f"Image {idx+1}: {display_name}",
                    use_container_width=True,
                )
            except Exception as img_err:
              st.error(
                  f"Unsupported or unreadable file '{display_name}':"
                  f" {str(img_err)}"
              )

        if valid_items == 0:
          st.error("Koi valid image ya PDF file process nahi ho saki.")
        else:
          response, model_used = get_working_model(content_inputs)
          st.markdown("---")
          st.success(f"Verification Completed! (Model: {model_used})")
          st.markdown(response.text)

      except Exception as e:
        st.error(f"Error during processing: {str(e)}")
