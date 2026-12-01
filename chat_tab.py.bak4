# chat_tab.py — DeepSeek-style Chat Tab (Gemini + streaming + history + PDF mode)

import os
import re
import json
import uuid
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

from translations import TRANSLATIONS

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_HISTORY = 20  # model lai pathaune antim messages ko sankhya

DEFAULTS = {
    "new_chat": "New chat",
    "chat_welcome": "How can I help you today?",
    "chat_hint": "Ask anything. Switch to PDF mode to chat with your documents.",
    "chat_input": "Message...",
    "thinking": "Thinking...",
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


def t(key, lang=None):
    if lang is None:
        lang = st.session_state.get("ui_lang", "en")
    T = TRANSLATIONS.get(lang, TRANSLATIONS.get("en", {}))
    val = T.get(key)
    return val if val else DEFAULTS.get(key, key)


# ============================================================
# Storage: data/chats_<user>.json
# ============================================================
def _path(user):
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", str(user))
    return os.path.join("data", f"chats_{safe}.json")


def _load(user):
    p = _path(user)
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def _save(user, chats):
    os.makedirs("data", exist_ok=True)
    p = _path(user)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(chats, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)  # atomic: file aadha lekhieko avastha ma bigrindaina


def _new_chat(user, chats):
    cid = uuid.uuid4().hex[:10]
    chats[cid] = {
        "title": "",
        "messages": [],
        "created_at": datetime.now().isoformat(),
    }
    st.session_state.dc_active = cid
    _save(user, chats)


def _title(chat, lang):
    return chat["title"] or t("new_chat", lang)


# ============================================================
# AI helpers
# ============================================================
@st.cache_resource
def _client():
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def _to_contents(messages):
    out = []
    for m in messages[-MAX_HISTORY:]:
        role = "user" if m["role"] == "user" else "model"
        out.append(types.Content(role=role, parts=[types.Part(text=m["content"])]))
    return out


def _pdf_chunks(question, username):
    """[(text, source), ...] return garchha. Kei bhayena bhane []."""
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


def stream_answer(messages, username, lang="en", mode="smart", memory_ctx=None):
    """Streaming jawaf. messages = pura conversation (antim ma user ko sawal)."""
    try:
        question = messages[-1]["content"]
        lang_name = LANG_NAMES.get(lang, "English")

        system = (
            "You are a smart, helpful, honest AI assistant, like DeepSeek or ChatGPT. "
            "Answer any question: coding, writing, analysis, ideas, math, daily life. "
            "Use clear Markdown: headings, bullet points, tables, and fenced code "
            "blocks with a language tag. For code requests, give complete working "
            "code with short step-by-step explanation. "
            f"Reply in the same language the user writes in. If unclear, use {lang_name}."
        )

        if memory_ctx:
            system += f"\n\nKnown info about the user:\n{str(memory_ctx)[:1500]}"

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
                    "If they are relevant to the question, use them and mention the "
                    "source file name. If they are NOT relevant, ignore them and "
                    "answer from your own knowledge. Never say 'not found in the "
                    "document' for a general question."
                )
            system += f"\n\n=== DOCUMENT EXCERPTS ===\n{ctx}"

        config = types.GenerateContentConfig(system_instruction=system, temperature=0.7)

        for chunk in _client().models.generate_content_stream(
            model=MODEL, contents=_to_contents(messages), config=config
        ):
            if chunk.text:
                yield chunk.text

        if mode == "pdf" and chunks:
            names = sorted({s for _, s in chunks})
            yield "\n\n📚 **Sources:** " + " ".join(f"`{n}`" for n in names)

    except Exception as e:
        yield f"❌ Error: {str(e)[:300]}"


# purano code le yo naam import garcha bhane nabigrios bhanera
def stream_pdf_answer(question, username="user", target_lang="ne", extra_context=None):
    yield from stream_answer(
        [{"role": "user", "content": question}],
        username,
        target_lang,
        "pdf",
        extra_context,
    )


def _export_md(chat, lang):
    lines = [f"# {_title(chat, lang)}", ""]
    for m in chat["messages"]:
        who = "🧑 You" if m["role"] == "user" else "🤖 AI"
        lines += [f"**{who}:**", "", m["content"], "", "---", ""]
    return "\n".join(lines)


# ============================================================
# Main UI
# ============================================================
def render_chat_tab(username, lang="ne", memory_ctx=None):
    ss = st.session_state

    # ---- load (user badlida reload) ----
    if ss.get("dc_owner") != username:
        ss.dc_owner = username
        ss.dc_chats = _load(username)
        ss.dc_active = None
    chats = ss.dc_chats

    if ss.get("dc_active") not in chats:
        if chats:
            ss.dc_active = max(chats, key=lambda c: chats[c]["created_at"])
        else:
            _new_chat(username, chats)

    if "dc_mode" not in ss:
        ss.dc_mode = "smart"

    left, right = st.columns([1, 3])

    # ========== LEFT: chat list + mode ==========
    with left:
        if st.button(
            f"➕ {t('new_chat', lang)}", use_container_width=True, key="dc_new"
        ):
            _new_chat(username, chats)
            st.rerun()

        ss.dc_mode = st.radio(
            "Mode",
            list(MODES.keys()),
            format_func=lambda k: MODES[k],
            index=list(MODES.keys()).index(ss.dc_mode),
            key="dc_mode_radio",
        )
        st.markdown("---")

        for cid, c in sorted(
            chats.items(), key=lambda x: x[1]["created_at"], reverse=True
        ):
            active = cid == ss.dc_active
            label = _title(c, lang)
            label = (label[:26] + "…") if len(label) > 26 else label
            c1, c2 = st.columns([5, 1])
            with c1:
                if st.button(
                    f"{'🟢' if active else '💬'} {label}",
                    key=f"dc_pick_{cid}",
                    use_container_width=True,
                    type="primary" if active else "secondary",
                ):
                    ss.dc_active = cid
                    st.rerun()
            with c2:
                if st.button("🗑️", key=f"dc_del_{cid}"):
                    del chats[cid]
                    if ss.dc_active == cid:
                        ss.dc_active = None
                    _save(username, chats)
                    st.rerun()

    # ========== RIGHT: conversation ==========
    with right:
        chat = chats[ss.dc_active]
        msgs = chat["messages"]

        st.subheader(f"🧠 {_title(chat, lang)}")
        st.caption(f"{len(msgs)} {t('messages', lang)} • {MODES[ss.dc_mode]}")

        container = st.container(height=520)  # position reserve
        bar = st.container()  # buttons
        user_input = st.chat_input(t("chat_input", lang), key="dc_input")

        need_gen = False

        # ---- action buttons ----
        with bar:
            b1, b2, b3 = st.columns([1, 1, 1])
            if msgs and msgs[-1]["role"] == "assistant":
                if b1.button("🔄 Regenerate", key="dc_regen", use_container_width=True):
                    msgs.pop()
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
                if b3.button("🧹 Clear", key="dc_clear", use_container_width=True):
                    chat["messages"] = []
                    chat["title"] = ""
                    _save(username, chats)
                    st.rerun()

        # ---- new input ----
        if user_input:
            msgs.append({"role": "user", "content": user_input})
            if not chat["title"]:
                chat["title"] = user_input[:40] + (
                    "..." if len(user_input) > 40 else ""
                )
            _save(username, chats)
            need_gen = True

        # ---- render messages + stream ----
        with container:
            if not msgs:
                st.markdown(f"### 💬 {t('chat_welcome', lang)}")
                st.caption(t("chat_hint", lang))

            for m in msgs:
                with st.chat_message("user" if m["role"] == "user" else "assistant"):
                    st.markdown(m["content"])

            if need_gen and msgs and msgs[-1]["role"] == "user":
                with st.chat_message("assistant"):
                    answer = st.write_stream(
                        stream_answer(msgs, username, lang, ss.dc_mode, memory_ctx)
                    )
                if answer and not str(answer).startswith("❌"):
                    msgs.append({"role": "assistant", "content": answer})
                    _save(username, chats)
                    st.rerun()
                else:
                    st.caption("⚠️ Failed. Click 🔁 Retry.")
