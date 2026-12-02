# patch_app.py - Chat tab ko naam t("chat_tab") bata translate garne
import re
import shutil
import py_compile

F = "app.py"
shutil.copy(F, F + ".bak10")
with open(F, encoding="utf-8") as fh:
    text = fh.read()

pat = re.compile(r'^([ \t]*)"[^"\w]*Chat",(?=[ \t]*$)', re.M)
for m in pat.finditer(text):
    ln = text.count("\n", 0, m.start()) + 1
    print("line", ln, ":", m.group(0).strip().encode("ascii", "replace").decode())

text, n = pat.subn(r'\g<1>t("chat_tab"),', text)
print(n, "thau badliyo (2 hunuparchha: admin ra user)")

if n:
    with open(F, "w", encoding="utf-8") as fh:
        fh.write(text)
    try:
        py_compile.compile(F, doraise=True)
        print("SYNTAX OK")
    except Exception as e:
        print("SYNTAX ERROR:", e)
        shutil.copy(F + ".bak10", F)
        print("Purano file farkiyo")
else:
    print("MILENA: tab ko naam fela paryena")
