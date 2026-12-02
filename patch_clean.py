# patch_clean.py - chat_tab.py ma 2 sudhar:
#  (1) logout -> login pachi clean chat   (2) jawaf ma akshar mix hune kam garne
import re
import shutil
import py_compile

F = "chat_tab.py"
shutil.copy(F, F + ".bak10")
with open(F, encoding="utf-8") as fh:
    text = fh.read()


def sub1(pattern, repl, label):
    """pattern thik 1 thau milyo bhane matra badlne."""
    global text
    ms = list(re.finditer(pattern, text, re.M))
    if len(ms) != 1:
        print("MILENA (%d thau):" % len(ms), label)
        return
    m = ms[0]
    text = text[: m.start()] + m.expand(repl) + text[m.end() :]
    print("OK:", label)


HELPER = '''def _reset_chat_state():
    """Logout/login pachi chat tab clean: dc_* hataune (chat history file ma surakshit)."""
    for k in [k for k in st.session_state.keys() if str(k).startswith("dc_")]:
        try:
            del st.session_state[k]
        except Exception:
            pass


'''

if "_reset_chat_state" in text:
    print("PAHILAI THIYO: clean-start")
else:
    if text.count("def render_chat_tab(") == 1:
        text = text.replace("def render_chat_tab(", HELPER + "def render_chat_tab(", 1)
        print("OK: helper function")
    else:
        print("MILENA: helper function")

    sub1(
        r"^([ ]+)ss = st\.session_state[ ]*\n",
        r"""\g<0>\g<1># logout -> login pachi clean start
\g<1>if ss.get("dc_owner") and "dc_mode_radio" not in ss:
\g<1>    _reset_chat_state()
""",
        "logout detect",
    )

    sub1(
        r"^([ ]+)ss\.dc_active = None\n([ ]+)chats = ss\.dc_chats\n",
        r"""\g<1>ss.dc_active = None
\g<1>ss.dc_start_clean = True
\g<2>chats = ss.dc_chats
""",
        "clean flag",
    )

    sub1(
        r"^([ ]+)for c in chats\.values\(\):\n[ ]+_norm\(c\)\n",
        r"""\g<0>\g<1>if ss.pop("dc_start_clean", False):
\g<1>    empty = [k for k, c in chats.items() if not c["messages"]]
\g<1>    if empty:
\g<1>        ss.dc_active = max(empty, key=lambda k: _stamp(chats[k]))
\g<1>    else:
\g<1>        _new_chat(username, chats)
""",
        "naya khali chat",
    )

if "unrelated scripts" in text:
    print("PAHILAI THIYO: akshar-mix rule")
else:
    sub1(r"temperature=0\.7", "temperature=0.4", "temperature 0.4")
    sub1(
        r'^([ \t]*)"Never draw ASCII/text charts\.',
        r"""\g<1>"Write only in the user's language and its normal script. Never insert "
\g<1>"characters from unrelated scripts into words. "
\g<1>"Never draw ASCII/text charts.""",
        "akshar-mix rule",
    )

with open(F, "w", encoding="utf-8") as fh:
    fh.write(text)
try:
    py_compile.compile(F, doraise=True)
    print("SYNTAX OK")
except Exception as e:
    print("SYNTAX ERROR:", e)
    shutil.copy(F + ".bak10", F)
    print("Purano file farkiyo")
