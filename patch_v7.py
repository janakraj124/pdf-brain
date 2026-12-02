# patch_v7.py - chat_tab.py ma: voice 21 bhasha, friendly error, fallback model, Gemini voice
import re
import shutil
import py_compile

F = "chat_tab.py"
with open(F, encoding="utf-8") as fh:
    text = fh.read()

if "import chat_extras" in text:
    print("PAHILAI THIYO: patch pahilai lagisakeko chha")
    raise SystemExit

shutil.copy(F, F + ".bak11")


def indent(body, ind):
    return "".join((ind + ln) if ln.strip() else ln for ln in body.splitlines(True))


def sub_block(pattern, fn, label):
    global text
    ms = list(re.finditer(pattern, text, re.M))
    if len(ms) != 1:
        print("MILENA (%d thau):" % len(ms), label)
        return
    m = ms[0]
    text = text[: m.start()] + fn(m) + text[m.end() :]
    print("OK:", label)


# 1. import
sub_block(
    r"^import image_gen\n",
    lambda m: "import image_gen\nimport time\nimport chat_extras as X\n",
    "import",
)

# 2. env
sub_block(
    r"^MODEL = os\.getenv\(.*\)\n",
    lambda m: m.group(0)
    + 'TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "").strip()\n'
    + 'TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Kore").strip() or "Kore"\n',
    "env",
)

# 3. quota bachaune: prashna dohoryaune call chhoto prashna ma matra
OLD = "if len(msgs) < 3 or len(question) > 160:"
NEW = "if len(msgs) < 3 or len(question.split()) > 8 or len(question) > 160:"
if NEW in text:
    print("PAHILAI THIYO: rewrite limit")
elif text.count(OLD) == 1:
    text = text.replace(OLD, NEW, 1)
    print("OK: rewrite limit")
else:
    print("MILENA: rewrite limit")

# 4. generation loop: fallback model + friendly error
LOOP = r"""web_found = []
contents = _build_contents(chat)
started = False
failure = None
for mdl in X.models(MODEL):
    try:
        for chunk in _client().models.generate_content_stream(
            model=mdl, contents=contents, config=config
        ):
            if web:
                web_found += _web_sources(chunk)
            if chunk.text:
                started = True
                yield chunk.text
        failure = None
        break
    except Exception as err:
        failure = err
        if started or not X.is_retryable(err):
            break
        time.sleep(1.2)
if failure is not None:
    yield ("\n\n" if started else "") + "\u274c " + X.friendly_error(failure, lang)
    return
"""
sub_block(
    r"^([ ]+)web_found = \[\]\n"
    r"[ ]+for chunk in _client\(\)\.models\.generate_content_stream\(\n"
    r"[ ]+model=MODEL, contents=_build_contents\(chat\), config=config\n"
    r"[ ]+\):\n"
    r"[ ]+if web:\n"
    r"[ ]+web_found \+= _web_sources\(chunk\)\n"
    r"[ ]+if chunk\.text:\n"
    r"[ ]+yield chunk\.text\n",
    lambda m: indent(LOOP, m.group(1)),
    "generation loop",
)

# 5. except block
sub_block(
    r'^([ ]+)yield f".*Error: \{str\(e\)\[:300\]\}"\n',
    lambda m: m.group(1) + 'yield "\\u274c " + X.friendly_error(e, lang)\n',
    "error message",
)

# 6. helpers (render_chat_tab ko aagadi)
HELPERS = """@st.cache_data(show_spinner=False, max_entries=16)
def _gtts(text, model, voice):
    return X.gemini_tts(_client(), model, text, voice)


def _store_audio(key, wav):
    d = st.session_state.setdefault("dc_audio", {})
    d[key] = wav
    while len(d) > 4:
        d.pop(next(iter(d)))


"""
if text.count("def render_chat_tab(") == 1:
    text = text.replace("def render_chat_tab(", HELPERS + "def render_chat_tab(", 1)
    print("OK: helpers")
else:
    print("MILENA: helpers")

# 7. sidebar: gati slider
SLIDER = """st.select_slider(
    "🔊 " + tr("listen", lang),
    options=[0.7, 0.85, 1.0, 1.2, 1.5],
    value=1.0,
    key="dc_tts_rate",
    format_func=lambda v: f"{v}×",
)
st.caption("🎙️ Gemini voice: ON" if TTS_MODEL else "🎙️ GEMINI_TTS_MODEL → .env")
"""
sub_block(
    r'^([ ]+)st\.toggle\(.*key="dc_fu"\)\n',
    lambda m: m.group(0) + indent(SLIDER, m.group(1)),
    "speed slider",
)

# 8. antim 4 jawaf ma matra 🔊
sub_block(
    r"^([ ]+)for i, m in enumerate\(msgs\):\n",
    lambda m: m.group(1)
    + 'tts_ok = set([k for k, mm in enumerate(msgs) if mm["role"] == "assistant"][-4:])\n'
    + m.group(0),
    "tts_ok",
)

# 9. columns
OLDC = "f1, f2, f3, f4, _sp = st.columns([1, 1, 1, 1, 6])"
NEWC = "f1, f2, f3, f4, f5, _sp = st.columns([1, 1, 1, 1, 1, 5])"
if NEWC in text:
    print("PAHILAI THIYO: columns")
elif text.count(OLDC) == 1:
    text = text.replace(OLDC, NEWC, 1)
    print("OK: columns")
else:
    print("MILENA: columns")

# 10. 🔊 block (auto-language) + 🎙️ Gemini voice
TTS = """if (
    i in tts_ok
    and not m.get("files")
    and str(m["content"]).strip()
):
    with f4:
        components.html(
            X.tts_html(
                m["content"], lang, tr("listen", lang), ss.get("dc_tts_rate", 1.0)
            ),
            height=44,
        )
    if TTS_MODEL and f5.button(
        "🎙️", key=f"dc_gtts_{cid}_{i}", help="Natural voice (Gemini)"
    ):
        got = False
        with st.spinner("🎙️"):
            try:
                _store_audio(
                    f"{cid}_{i}",
                    _gtts(X.speech_text(m["content"], 1500), TTS_MODEL, TTS_VOICE),
                )
                got = True
            except Exception as err3:
                st.warning("🎙️ " + X.friendly_error(err3, lang))
        if got:
            st.rerun()
au = ss.get("dc_audio", {}).get(f"{cid}_{i}")
if au:
    st.audio(au, format="audio/wav")
"""
sub_block(
    r'^([ ]+)if not m\.get\("files"\) and str\(m\["content"\]\)\.strip\(\):\n'
    r"[ ]+with f4:\n"
    r"[ ]+components\.html\(\n"
    r'[ ]+_tts_html\(m\["content"\], lang, tr\("listen", lang\)\),\n'
    r"[ ]+height=44,\n"
    r"[ ]+\)\n",
    lambda m: indent(TTS, m.group(1)),
    "listen button",
)

with open(F, "w", encoding="utf-8") as fh:
    fh.write(text)
try:
    py_compile.compile(F, doraise=True)
    print("SYNTAX OK")
except Exception as e:
    print("SYNTAX ERROR:", e)
    shutil.copy(F + ".bak11", F)
    print("Purano file farkiyo")
