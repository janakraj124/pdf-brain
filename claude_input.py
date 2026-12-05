# claude_input.py - Claude app jasto chat input (pill, round buttons, accent send)
import streamlit as st
import streamlit.components.v1 as components

_CSS = """
<style>
div[data-testid="stChatInput"] {
  border-radius: 28px !important;
  border: 1px solid rgba(128, 128, 128, .35) !important;
  background-color: var(--cc-bg, #ffffff) !important;
  background-image: linear-gradient(rgba(128, 128, 128, .10), rgba(128, 128, 128, .10)) !important;
  box-shadow: 0 6px 24px rgba(0, 0, 0, .14) !important;
  padding: 5px 8px !important;
  transition: border-color .2s ease, box-shadow .2s ease;
}
div[data-testid="stChatInput"]:focus-within {
  border-color: #d97757 !important;
  box-shadow: 0 8px 30px rgba(217, 119, 87, .28) !important;
}
div[data-testid="stChatInput"] > div {
  background: transparent !important;
  border: 0 !important;
  box-shadow: none !important;
}
div[data-testid="stChatInput"] textarea {
  font-size: 16px !important;
  line-height: 1.5 !important;
  background: transparent !important;
  border: 0 !important;
  box-shadow: none !important;
  padding-top: 9px !important;
}
div[data-testid="stChatInput"] textarea::placeholder { opacity: .62; }

/* sabai gola buttons (+, mic) */
div[data-testid="stChatInput"] button {
  width: 36px !important; height: 36px !important; min-width: 36px !important;
  border-radius: 50% !important;
  background: rgba(128, 128, 128, .20) !important;
  border: 0 !important; color: inherit !important;
  display: inline-flex !important; align-items: center; justify-content: center;
  padding: 0 !important;
  transition: transform .15s ease, background .15s ease;
}
div[data-testid="stChatInput"] button:hover {
  background: rgba(128, 128, 128, .34) !important;
  transform: scale(1.07);
}
div[data-testid="stChatInput"] button svg { width: 20px; height: 20px; }

/* send button: accent rang */
div[data-testid="stChatInput"] button.cc-send {
  background: #d97757 !important; color: #fff !important;
}
div[data-testid="stChatInput"] button.cc-send:hover { background: #c4623f !important; }
div[data-testid="stChatInput"] button.cc-send:disabled {
  background: rgba(128, 128, 128, .30) !important;
  color: rgba(255, 255, 255, .75) !important; opacity: 1 !important;
  transform: none;
}

/* "+" (file attach) */
div[data-testid="stChatInput"] button.cc-plus svg { display: none !important; }
div[data-testid="stChatInput"] button.cc-plus::before {
  content: "+"; font-size: 26px; font-weight: 300; line-height: 1; margin-top: -2px;
}

@media (max-width: 640px) {
  div[data-testid="stChatInput"] { border-radius: 24px !important; padding: 4px 6px !important; }
  div[data-testid="stChatInput"] button {
    width: 38px !important; height: 38px !important; min-width: 38px !important;
  }
}
</style>
"""

_FS = """
<style>
div[data-testid="stChatInput"] { width: min(820px, calc(100vw - 2rem)) !important; }
</style>
"""

_JS = """
<script>
try {
  var w = window.parent, d = w.document;
  function bgc() {
    try {
      var a = d.querySelector('.stApp') || d.body;
      var c = w.getComputedStyle(a).backgroundColor;
      if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') d.documentElement.style.setProperty('--cc-bg', c);
    } catch (e) {}
  }
  function tag() {
    bgc();
    d.querySelectorAll('div[data-testid="stChatInput"]').forEach(function (box) {
      var ta = box.querySelector('textarea');
      var btns = Array.prototype.slice.call(box.querySelectorAll('button'));
      if (!btns.length) return;
      var s = box.querySelector('[data-testid="stChatInputSubmitButton"]');
      var send = (s && s.tagName === 'BUTTON') ? s : ((s && s.querySelector('button')) || btns[btns.length - 1]);
      btns.forEach(function (b) {
        b.classList.remove('cc-send', 'cc-plus');
        if (b === send) { b.classList.add('cc-send'); return; }
        var lab = ((b.getAttribute('aria-label') || '') + ' ' + (b.getAttribute('data-testid') || '') + ' ' + (b.title || '')).toLowerCase();
        var before = ta && (b.compareDocumentPosition(ta) & 4);
        if (before && /file|upload|attach|plus/.test(lab)) b.classList.add('cc-plus');
      });
    });
  }
  var pend = false;
  function sched() {
    if (pend) return;
    pend = true;
    w.requestAnimationFrame(function () { pend = false; tag(); });
  }
  tag();
  if (w.__ccObs) { try { w.__ccObs.disconnect(); } catch (e) {} }
  w.__ccObs = new w.MutationObserver(sched);
  w.__ccObs.observe(d.body, { childList: true, subtree: true });
} catch (e) {}
</script>
"""


_FADE_M = """
<style>
@media (max-width: 768px) {
  .stApp::after {
    content: ""; position: fixed; left: 0; right: 0; bottom: 0; height: 92px;
    background: linear-gradient(to top, var(--cc-bg, #ffffff) 62%, transparent);
    pointer-events: none; z-index: 99990;
  }
}
</style>
"""

_FADE_FS = """
<style>
.stApp::after {
  content: ""; position: fixed; left: 0; right: 0; bottom: 0; height: 92px;
  background: linear-gradient(to top, var(--cc-bg, #ffffff) 62%, transparent);
  pointer-events: none; z-index: 99990;
}
</style>
"""


def apply(fs=False):
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown(_FADE_FS if fs else _FADE_M, unsafe_allow_html=True)
    if fs:
        st.markdown(_FS, unsafe_allow_html=True)
    components.html(_JS, height=0)
