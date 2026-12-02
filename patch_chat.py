# patch_chat.py - chat_tab.py ma Edit 2-6 aafai garne
import re
import shutil
import py_compile

F = "chat_tab.py"
shutil.copy(F, F + ".bak8")
with open(F, encoding="utf-8") as fh:
    text = fh.read()


def rep(old, new, label):
    global text
    if new in text:
        print("PAHILAI THIYO:", label)
        return
    n = text.count(old)
    if n != 1:
        print("MILENA (%d thau):" % n, label)
        return
    text = text.replace(old, new)
    print("OK:", label)


# ---- import (Step 4) ----
if "from chat_ui_langs import" in text:
    print("PAHILAI THIYO: import")
else:
    rep(
        "from translations import TRANSLATIONS\n",
        "from translations import TRANSLATIONS\nfrom chat_ui_langs import L, _esc, _W\n_st = st\n",
        "import",
    )

# ---- Edit 2 ----
rep(
    "return val if val else DEFAULTS.get(key, key)",
    "return val if val else L(DEFAULTS.get(key, key), lang)",
    "Edit 2: t()",
)

# ---- Edit 3 ----
rep(
    'def render_chat_tab(username, lang="ne", memory_ctx=None):\n    ss = st.session_state\n',
    'def render_chat_tab(username, lang="ne", memory_ctx=None):\n    st = _W(_st, lang)\n    ss = st.session_state\n',
    "Edit 3: st wrapper",
)

# ---- Edit 4 ----
rep(
    "format_func=lambda k: MODES[k],",
    "format_func=lambda k: L(MODES[k], lang),",
    "Edit 4a: mode",
)
rep(
    "format_func=lambda k: STYLES[k][0],",
    "format_func=lambda k: L(STYLES[k][0], lang),",
    "Edit 4b: style",
)
rep(
    'st.expander(f"🧠 Memory ({len(facts)})")',
    "st.expander(f\"{L('🧠 Memory', lang)} ({len(facts)})\")",
    "Edit 4c: memory",
)
rep(
    "format_func=_ff_label,",
    "format_func=lambda v: L(_ff_label(v), lang),",
    "Edit 4d: folder",
)
rep(
    """f'<span class="dc-badge">{MODES[ss.dc_mode]}</span>'""",
    """f'<span class="dc-badge">{L(MODES[ss.dc_mode], lang)}</span>'""",
    "Edit 4e: badge mode",
)
rep(
    """f'<span class="dc-badge">{STYLES[ss.dc_style][0]}</span>'""",
    """f'<span class="dc-badge">{L(STYLES[ss.dc_style][0], lang)}</span>'""",
    "Edit 4f: badge style",
)
rep(
    """badges += '<span class="dc-badge">🌐 Web</span>'""",
    """badges += f'<span class="dc-badge">{L("🌐 Web", lang)}</span>'""",
    "Edit 4g: web badge",
)
rep(
    """badges += '<span class="dc-badge">📌 Pinned</span>'""",
    """badges += f'<span class="dc-badge">{L("📌 Pinned", lang)}</span>'""",
    "Edit 4h: pinned badge",
)
rep(
    """badges += '<span class="dc-badge">📜 Long chat summarized</span>'""",
    """badges += f'<span class="dc-badge">{L("📜 Long chat summarized", lang)}</span>'""",
    "Edit 4i: summary badge",
)
rep(
    '_read_input(t("chat_input", lang))',
    '_read_input(L("Message... (📎 attach, 🎤 speak)", lang))',
    "Edit 4j: input placeholder",
)
rep(
    'cols[i % 2].button(f"{ic} {s}",',
    'cols[i % 2].button(f"{ic} {L(s, lang)}",',
    "Edit 4k: suggestion label",
)
rep("ss.dc_pending = s\n", "ss.dc_pending = L(s, lang)\n", "Edit 4l: suggestion text")

# ---- Edit 5: $ bug ----
rep(
    'st.markdown(m["content"])',
    'st.markdown(_esc(m["content"]))',
    "Edit 5a: message markdown",
)

NEW_TRACK = r'''def _track(gen, cid, n):
    """Stop ko lagi aadha jawaf rakhne; display ma $ escape garne, saved text ma haina."""
    buf = ""
    for c in gen:
        in_code = buf.count("```") % 2 == 1
        buf += c
        st.session_state["dc_partial"] = {"cid": cid, "n": n, "text": buf}
        yield c if in_code else re.sub(r"(?<!\\)\$", r"\\$", c)'''

if "in_code" in text:
    print("PAHILAI THIYO: Edit 5b: _track")
else:
    m = re.search(r"def _track\(gen, cid, n\):.*?(?=\n\n\ndef )", text, re.S)
    if m:
        text = text[: m.start()] + NEW_TRACK + text[m.end() :]
        print("OK: Edit 5b: _track")
    else:
        print("MILENA: Edit 5b: _track")

rep("answer = st.write_stream(", "streamed = st.write_stream(", "Edit 5c-1: streamed")

if 'streamed or ""' in text:
    print("PAHILAI THIYO: Edit 5c-2: answer")
else:
    pat = re.compile(
        r'^( *)ss\.pop\("dc_partial", None\)\n( *)if answer and not str\(answer\)\.startswith\("❌"\):',
        re.M,
    )

    def _fix(m):
        a, b = m.group(1), m.group(2)
        return (
            a
            + 'answer = (ss.get("dc_partial") or {}).get("text") or str(streamed or "")\n'
            + a
            + 'ss.pop("dc_partial", None)\n'
            + b
            + 'if answer and not str(answer).startswith("❌"):'
        )

    text, cnt = pat.subn(_fix, text)
    print("OK: Edit 5c-2: answer" if cnt == 1 else "MILENA: Edit 5c-2: answer")

# ---- Edit 6: ASCII chart ----
rep(
    '"The user may attach files or voice messages; they appear in the conversation."',
    '"The user may attach files or voice messages; they appear in the conversation. "\n'
    '            "Never draw ASCII/text charts. If a chart is requested, give the data as a "\n'
    '            "Markdown table plus a short Python (matplotlib or plotly) snippet, or suggest "\n'
    '            "the Table + Chart tab."',
    "Edit 6: ASCII chart rule",
)

# ---- save + syntax check ----
with open(F, "w", encoding="utf-8") as fh:
    fh.write(text)
try:
    py_compile.compile(F, doraise=True)
    print("SYNTAX OK")
except Exception as e:
    print("SYNTAX ERROR:", e)
    shutil.copy(F + ".bak8", F)
    print("Purano file farkiyo (chat_tab.py.bak8 bata)")
