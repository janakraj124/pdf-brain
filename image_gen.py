# image_gen.py — Direct Image Generation for chat_tab.py
# Gemini image model (text->image, image->image edit), style presets,
# aspect ratio, multiple images, prompt enhancement (Nepali -> English).

import os
import re

from google.genai import types
import cf_image as _cf

# Model naam badlinchha bhane .env ma GEMINI_IMAGE_MODEL rakhnus
# (Nano Banana 2 = gemini-3.1-flash-image, Lite = gemini-3.1-flash-lite-image)
IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
FALLBACK_MODELS = [
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-2.5-flash-image",
]


def _model_chain():
    chain = [IMAGE_MODEL] + [m for m in FALLBACK_MODELS if m != IMAGE_MODEL]
    return chain


ASPECTS = {
    "1:1": "⬛ Square (1:1)",
    "16:9": "🖥️ Wide (16:9)",
    "9:16": "📱 Story (9:16)",
    "4:3": "🖼️ Landscape (4:3)",
    "3:4": "🧍 Portrait (3:4)",
}

ART_STYLES = {
    "auto": ("✨ Auto", ""),
    "photo": (
        "📷 Photorealistic",
        "photorealistic, natural lighting, sharp focus, high detail, 35mm photo",
    ),
    "anime": (
        "🎌 Anime",
        "anime style, vibrant colors, clean line art, studio quality",
    ),
    "digital": (
        "🎨 Digital art",
        "digital painting, concept art, rich colors, highly detailed",
    ),
    "3d": (
        "🧊 3D render",
        "3D render, soft studio lighting, smooth materials, octane render",
    ),
    "oil": (
        "🖌️ Oil painting",
        "oil painting, visible brush strokes, classical composition",
    ),
    "sketch": (
        "✏️ Pencil sketch",
        "detailed pencil sketch, graphite shading, paper texture",
    ),
    "logo": (
        "🔷 Logo / flat",
        "minimal flat vector logo, clean shapes, white background",
    ),
}

CMD_RE = re.compile(r"^\s*/(?:image|img|imagine|draw)\s+(.+)", re.I | re.S)

_AUTO_RE = re.compile(
    r"(?:\b(?:generate|create|make|draw|paint|render|design)\s+(?:me\s+)?(?:an?\s+|the\s+)?"
    r"(?:[\w-]+\s+){0,3}?(?:image|picture|photo|logo|poster|illustration|wallpaper|painting)"
    r"\s+(?:of|about|showing|with)\b"
    r"|\b(?:tasbir|tasbeer|photo|image|logo)\s+(?:banau|banaideu|banaidinus|banaidehu)\b"
    r"|(?:तस्बिर|फोटो|चित्र|लोगो)\s*(?:बना|बनाइ|बनाऊ|बनाउ|कोर))",
    re.I | re.S,
)
_CODE_WORDS = re.compile(r"\b(code|python|function|script|api|program|library)\b", re.I)


def detect(text, image_mode=False):
    """Image banaune request ho bhane prompt return garcha, haina bhane None."""
    text = (text or "").strip()
    if not text:
        return None
    m = CMD_RE.match(text)
    if m:
        return m.group(1).strip()
    if image_mode:
        return text
    if _AUTO_RE.search(text) and not _CODE_WORDS.search(text):
        return text
    return None


def enhance_prompt(client, text_model, prompt, art_key):
    """Chhoto/Nepali prompt lai detail English image prompt ma badlane."""
    try:
        r = client.models.generate_content(
            model=text_model,
            contents=(
                "Rewrite the request below as ONE detailed English prompt for an AI image "
                "generator (max 80 words): subject, setting, lighting, mood, composition, "
                "colors. Keep the user's intent exactly; do not add text/watermarks. "
                "Output ONLY the prompt.\n\nRequest: " + prompt
            ),
        )
        out = (r.text or "").strip().strip('"')
        base = out or prompt
    except Exception:
        base = prompt
    style = ART_STYLES.get(art_key, ART_STYLES["auto"])[1]
    return f"{base}. {style}" if style else base


def _extract(resp):
    images, notes = [], []
    for cand in getattr(resp, "candidates", None) or []:
        content = getattr(cand, "content", None)
        for p in getattr(content, "parts", None) or []:
            inline = getattr(p, "inline_data", None)
            if inline and inline.data:
                images.append((inline.data, inline.mime_type or "image/png"))
            elif getattr(p, "text", None):
                notes.append(p.text)
    return images, " ".join(notes).strip()


def generate(
    client,
    prompt,
    aspect="1:1",
    art="auto",
    n=1,
    enhance=True,
    refs=None,
    text_model="gemini-2.5-flash",
):
    """
    refs = [{'path','mime','name'}] (edit garna image attach gareko bhane)
    Returns dict: images[(bytes,mime)], prompt, note, error
    """
    refs = refs or []
    final = enhance_prompt(client, text_model, prompt, art) if enhance else prompt
    if not enhance:
        style = ART_STYLES.get(art, ART_STYLES["auto"])[1]
        if style:
            final = f"{prompt}. {style}"
    if refs:
        final = "Edit/transform the attached image(s) as follows: " + final

    parts = [types.Part(text=final)]
    for f in refs[:3]:
        try:
            with open(f["path"], "rb") as fh:
                parts.append(types.Part.from_bytes(data=fh.read(), mime_type=f["mime"]))
        except Exception:
            pass
    contents = [types.Content(role="user", parts=parts)]

    try:
        cfg = types.GenerateContentConfig(
            response_modalities=["TEXT", "IMAGE"],
            image_config=types.ImageConfig(aspect_ratio=aspect),
        )
    except Exception:  # purano SDK
        cfg = types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"])
        parts[0] = types.Part(text=f"{final}. Aspect ratio {aspect}.")

    images, note, last_err = [], "", ""
    chain = [] if os.getenv("IMAGE_PROVIDER", "").lower() == "cloudflare" else _model_chain()
    if not chain:
        last_err = "429 skipped Gemini (IMAGE_PROVIDER=cloudflare)"
    for _ in range(max(1, min(int(n), 4))):
        done = False
        for k, model in enumerate(chain):
            try:
                resp = client.models.generate_content(
                    model=model, contents=contents, config=cfg
                )
                imgs, txt = _extract(resp)
                images += imgs
                note = txt or note
                chain = chain[k:]  # chalne model nai agadi rakhne
                done = True
                break
            except Exception as e:
                last_err = str(e)[:300]
                low = last_err.lower()
                # model nai chaina/support chaina bhane agadi ko model try garne
                if "not_found" in low or "404" in low or "not supported" in low:
                    continue
                break
        if not done:
            break

    if not images and not refs and _cf.available() and _cf.is_quota_error(last_err):
        try:
            cf_imgs = _cf.generate(final if (enhance or str(prompt).isascii()) else enhance_prompt(client, text_model, prompt, art), n)
            if cf_imgs:
                return {
                    "images": cf_imgs,
                    "prompt": final,
                    "note": "Cloudflare Workers AI",
                    "error": "",
                }
        except Exception as cf_err:
            last_err = (last_err + " | Cloudflare: " + str(cf_err))[:900]

    if not images:
        msg = (
            last_err
            or note
            or "The model returned no image (maybe blocked by safety rules). Try rewording."
        )
        return {"images": [], "prompt": final, "note": note, "error": msg}
    return {"images": images, "prompt": final, "note": note, "error": ""}
