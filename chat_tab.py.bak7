# chat_tab.py — Powerful Chat Tab v4 (Updated & Beautified)
# Gemini + streaming + history + PDF mode + attachments(saved) + voice + web search
# + pin + folders + shared memory + long-chat summary + edit + stop + delete confirm
# + DIRECT IMAGE GENERATION (text->image, image edit, styles, aspect, multi-image)

import os
import re
import json
import uuid
import html
import shutil
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

from translations import TRANSLATIONS
import image_gen

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
TRIGGER = 30  # yo bhanda dherai message bhayepachi purano sarangsh banaune
KEEP = 14  # sarangsh pachi pani yati message pura rakhne
FILE_MSGS = 3  # antim yati message ko file model lai pathaune
MAX_FILE_BYTES = 18 * 1024 * 1024
MAX_FACTS = 60
FILE_TYPES = ["pdf", "png", "jpg", "jpeg", "webp", "txt", "md"]

SECRET_RE = re.compile(
    r"(AIza[0-9A-Za-z_\-]{10,}|sk-[A-Za-z0-9_\-]{10,}|gsk_[A-Za-z0-9]{10,}|password\s*[:=])",
    re.I,
)

DEFAULTS = {
    "new_chat": "New chat",
    "chat_welcome": "How can I help you today?",
    "chat_hint": "Ask anything, attach a file, speak, or create images with /image.",
    "chat_input": "Message... (📎 attach, 🎤 speak, /image draw)",
    "messages": "messages",
    "no_chat": "No chats yet.",
}

LANG_NAMES = {
    "en": "English",
    "ne": "Nepali",
    "hi": "Hindi",
    "zh": "Chinese",
    "es": "Spanish",
    "fr": "French",
    "ar": "Arabic",
    "ja": "Japanese",
    "ko": "Korean",
    "de": "German",
    "pt": "Portuguese",
    "ru": "Russian",
    "it": "Italian",
    "tr": "Turkish",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "th": "Thai",
    "nl": "Dutch",
    "pl": "Polish",
    "sv": "Swedish",
    "tl": "Filipino",
}

MODES = {
    "smart": "🧠 Smart (AI + PDF)",
    "general": "🌐 General AI",
    "pdf": "📄 PDF only",
}

STYLES = {
    "normal": ("⚖️ Normal", "Give a clear, well-structured answer."),
    "short": ("⚡ Short", "Be very concise: at most a few sentences or bullets."),
    "detailed": (
        "📚 Detailed",
        "Be thorough: explain step by step, give examples and complete code.",
    ),
}

SUGGESTIONS = [
    ("💡", "Give me 5 powerful app ideas with Python"),
    ("🐍", "Write a Python Flask login system with code"),
    ("📝", "Summarize my uploaded documents"),
    ("🌍", "Explain AI like I'm 10 years old"),
    ("🎨", "/image a snowy Himalayan village at sunrise, cinematic"),
    ("🖼️", "/image a friendly robot teaching kids in Kathmandu"),
]

# 🌟 Modern Glassmorphism & Animated CSS
CSS = """
<style>
@keyframes messageSlide {
    from { opacity: 0; transform: translateY(12px) scale(0.99); }
    to { opacity: 1; transform: translateY(0) scale(1); }
}

.dc-hero {
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 18px 22px;
    background: linear-gradient(135deg, #6366f1 0%, #4f46e5 50%, #4338ca 100%);
    color: #fff;
    border-radius: 20px;
    margin-bottom: 16px;
    box-shadow: 0 10px 25px -5px rgba(99, 102, 241, 0.4);
    border: 1px solid rgba(255, 255, 255, 0.15);
}
.dc-hero .ic {
    font-size: 2.2em;
    background: rgba(255, 255, 255, 0.15);
    padding: 8px 12px;
    border-radius: 14px;
    backdrop-filter: blur(8px);
}
.dc-hero .tt {
    font-weight: 700;
    font-size: 1.2em;
    letter-spacing: -0.01em;
    line-height: 1.3;
}
.dc-hero .sub {
    font-size: 0.8em;
    opacity: 0.9;
    margin-top: 6px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
}
.dc-badge {
    display: inline-flex;
    align-items: center;
    padding: 3px 10px;
    border-radius: 20px;
    background: rgba(255, 255, 255, 0.2);
    font-size: 0.72em;
    font-weight: 500;
    backdrop-filter: blur(4px);
    border: 1px solid rgba(255, 255, 255, 0.1);
}
.dc-empty {
    text-align: center;
    padding: 50px 20px;
    animation: messageSlide 0.4s ease-out;
}
.dc-empty h2 {
    color: #818cf8;
    font-weight: 700;
    margin-bottom: 8px;
    font-size: 1.5em;
}
.dc-empty p {
    color: #94a3b8;
    font-size: 0.95em;
}
div[data-testid="stChatMessage"] {
    border-radius: 18px !important;
    padding: 12px 16px !important;
    margin-bottom: 12px !important;
    border: 1px solid rgba(255, 255, 255, 0.06) !important;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15) !important;
    animation: messageSlide 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.15); border-radius: 10px; }
::-webkit-scrollbar-thumb:hover { background: rgba(255, 255, 255, 0.3); }
</style>
"""


def t(key, lang=None):
    if lang is None:
        lang = st.session_state.get("ui_lang", "en")
    T = TRANSLATIONS.get(lang, TRANSLATIONS.get("en", {}))
    val = T.get(key)
    return val if val else DEFAULTS.get(key, key)


def _safe(user):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", str(user))


def _path(user):
    return os.path.join("data", f"chats_{_safe(user)}.json")


def _mem_path(user):
    return os.path.join("data", f"chat_memory_{_safe(user)}.json")


def _files_dir(user, cid):
    return os.path.join("data", "files", _safe(user), cid)


def _load_json(p, default):
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def _save_json(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def _save(user, chats):
    _save_json(_path(user), chats)


def _now():
    return datetime.now().isoformat()


def _norm(chat):
    chat.setdefault("title", "")
    chat.setdefault("messages", [])
    chat.setdefault("created_at", _now())
    chat.setdefault("updated_at", chat["created_at"])
    chat.setdefault("pinned", False)
    chat.setdefault("folder", "")
    chat.setdefault("summary", "")
    chat.setdefault("sum_upto", 0)
    return chat


def _new_chat(user, chats, folder=""):
    cid = uuid.uuid4().hex[:10]
    chats[cid] = _norm({"folder": folder})
    st.session_state.dc_active = cid
    _save(user, chats)


def _title(chat, lang):
    return chat["title"] or t("new_chat", lang)


def _stamp(chat):
    return chat.get("updated_at") or chat.get("created_at") or ""


def _trim(chat, keep_n):
    del chat["messages"][keep_n:]
    if chat.get("sum_upto", 0) >= keep_n:
        chat["summary"] = ""
        chat["sum_upto"] = 0


def _save_files(user, cid, atts):
    d = _files_dir(user, cid)
    os.makedirs(d, exist_ok=True)
    out = []
    for name, mime, data in atts:
        safe = re.sub(r"[^a-zA-Z0-9._-]", "_", name)[:60] or "file"
        p = os.path.join(d, f"{uuid.uuid4().hex[:8]}_{safe}")
        with open(p, "wb") as f:
            f.write(data)
        out.append({"name": name, "mime": mime, "path": p})
    return out


def _remember(user, text):
    text = " ".join(str(text).split())[:300]
    if not text:
        return "Empty."
    if SECRET_RE.search(text):
        return "⚠️ Looks like a key/password — not saved."
    facts = st.session_state.dc_facts
    if any(f["text"].lower() == text.lower() for f in facts):
        return "Already saved."
    if len(facts) >= MAX_FACTS:
        return "Memory full — delete some first."
    facts.append({"id": uuid.uuid4().hex[:8], "text": text, "created": _now()})
    _save_json(_mem_path(user), facts)
    return "🧠 Saved to memory."


@st.cache_resource
def _client():
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def _needs_summary(chat):
    return len(chat["messages"]) - chat.get("sum_upto", 0) > TRIGGER


def _summarize(prev, old):
    transcript = "\n".join(
        f"{'User' if m['role'] == 'user' else 'AI'}: {m['content'][:1500]}" for m in old
    )
    prompt = (
        "Summarize this conversation in at most 250 words. Keep facts, decisions, "
        "names, code/file names, user preferences and open tasks. Same language as "
        "the conversation.\n\n"
        f"Previous summary:\n{prev or '(none)'}\n\nNew messages:\n{transcript}"
    )
    try:
        r = _client().models.generate_content(model=MODEL, contents=prompt)
        return (r.text or "").strip()
    except Exception:
        return ""


def _maybe_summarize(chat):
    msgs = chat["messages"]
    cut = len(msgs) - KEEP
    while cut < len(msgs) and msgs[cut]["role"] != "user":
        cut += 1
    start = chat.get("sum_upto", 0)
    if cut >= len(msgs) or cut <= start:
        return
    new = _summarize(chat.get("summary", ""), msgs[start:cut])
    if new:
        chat["summary"] = new
        chat["sum_upto"] = cut


def _build_contents(chat):
    msgs = chat["messages"]
    window = msgs[chat.get("sum_upto", 0) :]
    with_files = [
        i for i, m in enumerate(window) if m.get("files") and m["role"] == "user"
    ][-FILE_MSGS:]
    budget = MAX_FILE_BYTES

    out = []
    for i, m in enumerate(window):
        role = "user" if m["role"] == "user" else "model"
        parts = [types.Part(text=m["content"])]
        for f in m.get("files") or []:
            if m["role"] != "user":
                parts.append(types.Part(text="(AI generated an image here)"))
                continue
            if i not in with_files:
                parts.append(types.Part(text=f"(earlier attachment: {f['name']})"))
                continue
            try:
                with open(f["path"], "rb") as fh:
                    data = fh.read()
            except Exception:
                parts.append(types.Part(text=f"(attachment missing: {f['name']})"))
                continue
            if len(data) > budget:
                parts.append(types.Part(text=f"(attachment too large: {f['name']})"))
                continue
            budget -= len(data)
            mime = f.get("mime") or "application/octet-stream"
            if mime.startswith("text/") or f["name"].lower().endswith((".txt", ".md")):
                txt = data.decode("utf-8", errors="ignore")[:30000]
                parts.append(types.Part(text=f"[File: {f['name']}]\n{txt}"))
            else:
                parts.append(types.Part.from_bytes(data=data, mime_type=mime))
        if out and out[-1].role == role:
            out[-1].parts.extend(parts)
        else:
            out.append(types.Content(role=role, parts=parts))
    return out


def _pdf_chunks(question, username):
    try:
        from user_vector_store import user_search
        from user_manager import get_user_stats

        stats = get_user_stats(username)
        if stats["pdf_count"] == 0:
            from vector_store import hybrid_search

            results = hybrid_search(question, n=10, top_n=6)
            return [(r["text"], r["source"]) for r in results]
        docs, metas = user_search(username, question, n=6)
        return [(d, m["source"]) for d, m in zip(docs, metas)]
    except Exception:
        return []


def _web_sources(chunk):
    found = []
    try:
        gm = chunk.candidates[0].grounding_metadata
        for g in gm.grounding_chunks or []:
            if g.web and g.web.uri:
                found.append((g.web.title or g.web.uri, g.web.uri))
    except Exception:
        pass
    return found


def stream_answer(
    chat,
    username,
    lang="en",
    mode="smart",
    memory_ctx=None,
    web=False,
    style="normal",
    facts=None,
):
    try:
        question = chat["messages"][-1]["content"]
        lang_name = LANG_NAMES.get(lang, "English")

        system = (
            "You are a smart, helpful, honest AI assistant, like DeepSeek or ChatGPT. "
            "Answer any question: coding, writing, analysis, ideas, math, daily life. "
            "Use clear Markdown: headings, bullet points, tables, and fenced code "
            "blocks with a language tag. For code requests, give complete working "
            "code with a short step-by-step explanation. "
            f"{STYLES.get(style, STYLES['normal'])[1]} "
            f"Reply in the same language the user writes in. If unclear, use {lang_name}. "
            "The user may attach files or voice messages; they appear in the conversation. "
            "This app can also generate images: if the user wants a picture, tell them "
            "to type /image followed by a description (or turn on Image mode)."
        )

        if facts:
            fact_txt = "\n".join(f"- {f['text']}" for f in facts)[:2000]
            system += (
                "\n\nFacts the user chose to save (shared memory, apply when relevant):\n"
                + fact_txt
            )
        if memory_ctx:
            system += f"\n\nKnown info about the user:\n{str(memory_ctx)[:1500]}"
        if chat.get("summary"):
            system += (
                "\n\nSummary of the earlier part of this conversation "
                "(older messages are no longer shown):\n" + chat["summary"]
            )

        chunks = []
        if mode in ("smart", "pdf"):
            chunks = _pdf_chunks(question, username)

        if mode == "pdf":
            if not chunks:
                yield "⚠️ No PDF uploaded, or information not found in your documents."
                return
            system += (
                "\n\nSTRICT MODE: Answer ONLY from the document excerpts below. "
                "If the answer is not there, say so honestly."
            )

        if chunks:
            ctx = "\n\n---\n\n".join(f"[Source: {s}]\n{d}" for d, s in chunks)
            if mode == "smart":
                system += (
                    "\n\nThe user has uploaded documents. Excerpts are below. "
                    "If they are relevant, use them and mention the source file name. "
                    "If they are NOT relevant, ignore them and answer from your own "
                    "knowledge. Never say 'not found in the document' for a general "
                    "question."
                )
            system += f"\n\n=== DOCUMENT EXCERPTS ===\n{ctx}"

        tools = [types.Tool(google_search=types.GoogleSearch())] if web else None
        config = types.GenerateContentConfig(
            system_instruction=system, temperature=0.7, tools=tools
        )

        web_found = []
        for chunk in _client().models.generate_content_stream(
            model=MODEL, contents=_build_contents(chat), config=config
        ):
            if web:
                web_found += _web_sources(chunk)
            if chunk.text:
                yield chunk.text

        if mode == "pdf" and chunks:
            names = sorted({s for _, s in chunks})
            yield "\n\n📚 **Sources:** " + " ".join(f"`{n}`" for n in names)

        if web_found:
            seen, lines = set(), []
            for title, uri in web_found:
                if uri not in seen:
                    seen.add(uri)
                    lines.append(f"- [{title}]({uri})")
            yield "\n\n🌐 **Web sources:**\n" + "\n".join(lines[:6])

    except Exception as e:
        yield f"❌ Error: {str(e)[:300]}"


def stream_pdf_answer(question, username="user", target_lang="ne", extra_context=None):
    fake = _norm({"messages": [{"role": "user", "content": question}]})
    yield from stream_answer(fake, username, target_lang, "pdf", extra_context)


def _track(gen, cid, n):
    buf = ""
    for c in gen:
        buf += c
        st.session_state["dc_partial"] = {"cid": cid, "n": n, "text": buf}
        yield c


def _export_md(chat, lang):
    lines = [f"# {_title(chat, lang)}", ""]
    for m in chat["messages"]:
        who = "🧑 You" if m["role"] == "user" else "🤖 AI"
        lines += [f"**{who}:**", "", m["content"]]
        for f in m.get("files") or []:
            lines.append(f"📎 {f['name']}")
        lines += ["", "---", ""]
    return "\n".join(lines)


def _read_input(placeholder):
    kwargs = dict(key="dc_input", accept_file="multiple", file_type=FILE_TYPES)
    try:
        v = st.chat_input(placeholder, accept_audio=True, **kwargs)
    except TypeError:
        try:
            v = st.chat_input(placeholder, **kwargs)
        except TypeError:
            v = st.chat_input(placeholder, key="dc_input")

    if not v:
        return None, []
    if isinstance(v, str):
        return v.strip(), []

    text = (getattr(v, "text", "") or "").strip()
    files = getattr(v, "files", None) or []
    audio = getattr(v, "audio", None)

    atts = []
    for f in files:
        atts.append((f.name, f.type or "application/octet-stream", f.getvalue()))
    if audio is not None:
        atts.append(("voice.wav", "audio/wav", audio.getvalue()))
        if not text:
            text = "🎤 Voice message — listen and reply."
    if not text and atts:
        text = "Please analyze the attached file(s)."
    return text, atts


def _render_files(files):
    for f in files or []:
        p = f.get("path", "")
        if not os.path.exists(p):
            st.caption(f"📎 {f['name']} (file removed)")
            continue
        mime = f.get("mime", "")
        if mime.startswith("image/"):
            st.image(p, width=320, caption=f["name"])
            with open(p, "rb") as fh:
                st.download_button(
                    "⬇️ Download",
                    data=fh.read(),
                    file_name=f["name"],
                    mime=mime,
                    key=f"dl_{abs(hash(p))}",
                )
        elif mime.startswith("audio/"):
            st.audio(p)
        else:
            st.caption(f"📎 {f['name']}")


def _image_turn(username, chats, chat, cid, ss):
    last = chat["messages"][-1]
    ip = image_gen.detect(last["content"], ss.get("dc_imgmode", False))
    if not ip:
        return False

    refs = [
        f for f in last.get("files") or [] if f.get("mime", "").startswith("image/")
    ]
    with st.chat_message("assistant"):
        with st.spinner("🎨 Creating image..."):
            res = image_gen.generate(
                _client(),
                ip,
                aspect=ss.get("dc_aspect", "1:1"),
                art=ss.get("dc_art", "auto"),
                n=ss.get("dc_n", 1),
                enhance=ss.get("dc_enh", True),
                refs=refs,
                text_model=MODEL,
            )
        if res["error"]:
            st.error(res["error"])
            st.caption("⚠️ Failed. Click 🔁 Retry.")
            return True

    atts = [
        (f"image_{k + 1}.png", mime, data)
        for k, (data, mime) in enumerate(res["images"])
    ]
    body = f"🎨 **{len(atts)} image(s) generated**\n\n*Prompt:* {res['prompt']}"
    if res["note"]:
        body += f"\n\n{res['note']}"
    chat["messages"].append(
        {
            "role": "assistant",
            "content": body,
            "files": _save_files(username, cid, atts),
        }
    )
    chat["updated_at"] = _now()
    _save(username, chats)
    st.rerun()
    return True


def render_chat_tab(username, lang="ne", memory_ctx=None):
    ss = st.session_state
    ss.setdefault("ui_lang", lang)  # भाषा कन्फिगर गरिएको
    st.markdown(CSS, unsafe_allow_html=True)

    if ss.get("dc_owner") != username:
        ss.dc_owner = username
        ss.dc_chats = _load_json(_path(username), {})
        ss.dc_facts = _load_json(_mem_path(username), [])
        ss.dc_active = None
    chats = ss.dc_chats
    for c in chats.values():
        _norm(c)

    part = ss.pop("dc_partial", None)
    if part and part["cid"] in chats:
        pc = chats[part["cid"]]
        pm = pc["messages"]
        if (
            len(pm) == part["n"]
            and pm
            and pm[-1]["role"] == "user"
            and part["text"].strip()
        ):
            pm.append(
                {"role": "assistant", "content": part["text"] + "\n\n⏹ *(stopped)*"}
            )
            pc["updated_at"] = _now()
            _save(username, chats)

    if ss.get("dc_active") not in chats:
        if chats:
            ss.dc_active = max(chats, key=lambda c: _stamp(chats[c]))
        else:
            _new_chat(username, chats)

    ss.setdefault("dc_mode", "smart")
    ss.setdefault("dc_style", "normal")
    ss.setdefault("dc_ff", "all")

    left, right = st.columns([1.2, 3])

    with left:
        cur_folder = ss.dc_ff[2:] if str(ss.dc_ff).startswith("f:") else ""
        if st.button(
            f"➕ {t('new_chat', lang)}",
            use_container_width=True,
            key="dc_new",
            type="primary",
        ):
            _new_chat(username, chats, cur_folder)
            st.rerun()

        ss.dc_mode = st.radio(
            "Mode",
            list(MODES.keys()),
            format_func=lambda k: MODES[k],
            index=list(MODES.keys()).index(ss.dc_mode),
            key="dc_mode_radio",
        )
        ss.dc_style = st.selectbox(
            "Style",
            list(STYLES.keys()),
            format_func=lambda k: STYLES[k][0],
            index=list(STYLES.keys()).index(ss.dc_style),
            key="dc_style_sel",
        )
        st.toggle("🌐 Web search", key="dc_web")

        with st.expander("🎨 Image generation"):
            st.toggle("Image mode (every message → image)", key="dc_imgmode")
            st.selectbox(
                "Aspect",
                list(image_gen.ASPECTS),
                key="dc_aspect",
                format_func=lambda k: image_gen.ASPECTS[k],
            )
            st.selectbox(
                "Art style",
                list(image_gen.ART_STYLES),
                key="dc_art",
                format_func=lambda k: image_gen.ART_STYLES[k][0],
            )
            st.slider("How many images", 1, 4, 1, key="dc_n")
            st.checkbox("✨ Auto-improve my prompt", value=True, key="dc_enh")
            st.caption("Tip: `/image a temple at sunrise` · attach a photo to edit it.")

        facts = ss.dc_facts
        with st.expander(f"🧠 Memory ({len(facts)})"):
            st.caption(
                "Shared across all chats. Only what you save is stored. "
                "Don't save passwords or API keys."
            )
            for f in list(facts):
                m1, m2 = st.columns([6, 1])
                m1.caption(f"• {f['text']}")
                if m2.button("✕", key=f"dc_memdel_{f['id']}"):
                    facts[:] = [x for x in facts if x["id"] != f["id"]]
                    _save_json(_mem_path(username), facts)
                    st.rerun()
            with st.form("dc_mem_form", clear_on_submit=True):
                nt = st.text_input(
                    "Add",
                    placeholder="e.g. I build Flutter + Python apps",
                    label_visibility="collapsed",
                )
                if st.form_submit_button("➕ Add") and nt.strip():
                    msg = _remember(username, nt)
                    st.toast(msg)
                    st.rerun()

        st.markdown("---")

        folders = sorted({c.get("folder", "") for c in chats.values()} - {""})
        ff_opts = ["all", "pinned"] + [f"f:{x}" for x in folders]
        if ss.dc_ff not in ff_opts:
            ss.dc_ff = "all"

        def _ff_label(v):
            if v == "all":
                return "📂 All chats"
            if v == "pinned":
                return "📌 Pinned"
            return "🗂️ " + v[2:]

        ss.dc_ff = st.selectbox(
            "Folder",
            ff_opts,
            format_func=_ff_label,
            index=ff_opts.index(ss.dc_ff),
            key="dc_ff_sel",
            label_visibility="collapsed",
        )

        q = st.text_input(
            "🔎",
            placeholder="Search chats...",
            key="dc_search",
            label_visibility="collapsed",
        )

        ordered = sorted(
            chats.items(),
            key=lambda x: (x[1].get("pinned", False), _stamp(x[1])),
            reverse=True,
        )

        shown = 0
        for cid, c in ordered:
            if ss.dc_ff == "pinned" and not c.get("pinned"):
                continue
            if ss.dc_ff.startswith("f:") and c.get("folder") != ss.dc_ff[2:]:
                continue
            label = _title(c, lang)
            if q:
                hay = (
                    label.lower()
                    + " "
                    + " ".join(m["content"].lower() for m in c["messages"])
                )
                if q.lower() not in hay:
                    continue
            shown += 1
            active = cid == ss.dc_active
            short = (label[:20] + "…") if len(label) > 20 else label
            icon = "🟢" if active else "💬"
            c1, c2, c3 = st.columns([6, 1.3, 1.3])
            with c1:
                if st.button(
                    f"{icon} {short}",
                    key=f"dc_pick_{cid}",
                    use_container_width=True,
                    type="primary" if active else "secondary",
                ):
                    ss.dc_active = cid
                    st.rerun()
            with c2:
                if st.button(
                    "📌" if not c.get("pinned") else "📍",
                    key=f"dc_pin_{cid}",
                    help="Unpin" if c.get("pinned") else "Pin to top",
                ):
                    c["pinned"] = not c.get("pinned", False)
                    _save(username, chats)
                    st.rerun()
            with c3:
                with st.popover("🗑️"):
                    st.write("Delete this chat?")
                    if st.button("Yes, delete", key=f"dc_delok_{cid}", type="primary"):
                        del chats[cid]
                        shutil.rmtree(_files_dir(username, cid), ignore_errors=True)
                        if ss.dc_active == cid:
                            ss.dc_active = None
                        _save(username, chats)
                        st.rerun()
        if shown == 0:
            st.caption(t("no_chat", lang))

    with right:
        cid = ss.dc_active
        chat = chats[cid]
        msgs = chat["messages"]
        need_gen = False

        req = ss.pop("dc_edit_req", None)
        if req and req["cid"] == cid:
            i = req["i"]
            if 0 <= i < len(msgs) and msgs[i]["role"] == "user" and req["text"]:
                msgs[i]["content"] = req["text"]
                _trim(chat, i + 1)
                chat["updated_at"] = _now()
                _save(username, chats)
                need_gen = True

        web_on = ss.get("dc_web", False)
        badges = (
            f'<span class="dc-badge">{len(msgs)} {t("messages", lang)}</span>'
            f'<span class="dc-badge">{MODES[ss.dc_mode]}</span>'
            f'<span class="dc-badge">{STYLES[ss.dc_style][0]}</span>'
        )
        if web_on:
            badges += '<span class="dc-badge">🌐 Web</span>'
        if ss.get("dc_imgmode"):
            badges += '<span class="dc-badge">🎨 Image mode</span>'
        if chat.get("pinned"):
            badges += '<span class="dc-badge">📌 Pinned</span>'
        if chat.get("folder"):
            badges += f'<span class="dc-badge">🗂️ {html.escape(chat["folder"])}</span>'
        if chat.get("summary"):
            badges += '<span class="dc-badge">📜 Long chat summarized</span>'
        st.markdown(
            f"""<div class="dc-hero"><div class="ic">🧠</div><div>
            <div class="tt">{html.escape(_title(chat, lang))}</div>
            <div class="sub">{badges}</div></div></div>""",
            unsafe_allow_html=True,
        )

        container = st.container(height=500)
        bar = st.container()
        text, atts = _read_input(t("chat_input", lang))

        if not text and ss.get("dc_pending"):
            text, atts = ss.pop("dc_pending"), []

        with bar:
            b1, b2, b3, b4 = st.columns(4)
            if msgs and msgs[-1]["role"] == "assistant":
                if b1.button("🔄 Regenerate", key="dc_regen", use_container_width=True):
                    _trim(chat, len(msgs) - 1)
                    need_gen = True
            elif msgs and msgs[-1]["role"] == "user":
                if b1.button("🔁 Retry", key="dc_retry", use_container_width=True):
                    need_gen = True
            if msgs:
                b2.download_button(
                    "⬇️ Export",
                    data=_export_md(chat, lang),
                    file_name="chat.md",
                    mime="text/markdown",
                    key="dc_export",
                    use_container_width=True,
                )
                with b3.popover("🧹 Clear", use_container_width=True):
                    st.write("Clear all messages in this chat?")
                    if st.button("Yes, clear", key="dc_clear_ok", type="primary"):
                        chat["messages"] = []
                        chat["title"] = ""
                        chat["summary"] = ""
                        chat["sum_upto"] = 0
                        shutil.rmtree(_files_dir(username, cid), ignore_errors=True)
                        _save(username, chats)
                        st.rerun()
            with b4.popover("⚙️ Options", use_container_width=True):
                new_name = st.text_input(
                    "Title", value=chat["title"], key=f"dc_ren_{cid}"
                )
                fl = sorted({c.get("folder", "") for c in chats.values()} - {""})
                opts = ["(none)"] + fl
                curf = chat.get("folder") or "(none)"
                sel = st.selectbox(
                    "Folder",
                    opts,
                    index=opts.index(curf) if curf in opts else 0,
                    key=f"dc_fold_{cid}",
                )
                newf = st.text_input("…or new folder", key=f"dc_newf_{cid}")
                pin = st.checkbox(
                    "📌 Pin to top",
                    value=chat.get("pinned", False),
                    key=f"dc_pinc_{cid}",
                )
                if st.button("Save", key=f"dc_optsave_{cid}", type="primary"):
                    chat["title"] = new_name.strip()
                    nf = newf.strip()
                    chat["folder"] = nf if nf else ("" if sel == "(none)" else sel)
                    chat["pinned"] = pin
                    _save(username, chats)
                    st.rerun()

        if text:
            msg = {"role": "user", "content": text}
            if atts:
                msg["files"] = _save_files(username, cid, atts)
            msgs.append(msg)
            if not chat["title"]:
                chat["title"] = text[:40] + ("..." if len(text) > 40 else "")
            chat["updated_at"] = _now()
            _save(username, chats)
            need_gen = True

        with container:
            if not msgs:
                st.markdown(
                    f"""<div class="dc-empty"><div style="font-size:3.2em">💬</div>
                    <h2>{t('chat_welcome', lang)}</h2><p>{t('chat_hint', lang)}</p></div>""",
                    unsafe_allow_html=True,
                )
                cols = st.columns(2)
                for i, (ic, s) in enumerate(SUGGESTIONS):
                    if cols[i % 2].button(
                        f"{ic} {s}", key=f"dc_sug_{i}", use_container_width=True
                    ):
                        ss.dc_pending = s
                        st.rerun()

            for i, m in enumerate(msgs):
                with st.chat_message("user" if m["role"] == "user" else "assistant"):
                    st.markdown(m["content"])
                    _render_files(m.get("files"))
                    if m["role"] == "user":
                        a1, a2, _sp = st.columns([1, 1, 6])
                        with a1.popover("✏️"):
                            nt = st.text_area(
                                "Edit message",
                                value=m["content"],
                                key=f"dc_edit_{cid}_{i}",
                                height=120,
                            )
                            if st.button(
                                "Save & resend",
                                key=f"dc_editsave_{cid}_{i}",
                                type="primary",
                            ):
                                ss.dc_edit_req = {
                                    "cid": cid,
                                    "i": i,
                                    "text": nt.strip(),
                                }
                                st.rerun()
                        if a2.button(
                            "💾",
                            key=f"dc_rem_{cid}_{i}",
                            help="Save this to shared memory",
                        ):
                            st.toast(_remember(username, m["content"]))

            if (
                need_gen
                and msgs
                and msgs[-1]["role"] == "user"
                and not _image_turn(username, chats, chat, cid, ss)
            ):
                if _needs_summary(chat):
                    with st.spinner("📜 Summarizing older messages..."):
                        _maybe_summarize(chat)
                    _save(username, chats)

                with bar:
                    st.button(
                        "⏹ Stop",
                        key="dc_stop",
                        type="primary",
                        use_container_width=True,
                    )

                with st.chat_message("assistant"):
                    answer = st.write_stream(
                        _track(
                            stream_answer(
                                chat,
                                username,
                                lang,
                                ss.dc_mode,
                                memory_ctx,
                                web_on,
                                ss.dc_style,
                                ss.dc_facts,
                            ),
                            cid,
                            len(msgs),
                        )
                    )
                ss.pop("dc_partial", None)
                if answer and not str(answer).startswith("❌"):
                    msgs.append({"role": "assistant", "content": answer})
                    chat["updated_at"] = _now()
                    _save(username, chats)
                    st.rerun()
                else:
                    st.caption("⚠️ Failed. Click 🔁 Retry.")
