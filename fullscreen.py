# fullscreen.py v4 - wide layout + full screen mode
# sidebar = left-down drawer (Menu button), pinned chat input, mobile friendly, clean actions
import streamlit as st
import streamlit.components.v1 as components

LABELS = {
    "en": "Full screen",
    "ne": "पूरा स्क्रिन",
    "hi": "फ़ुल स्क्रीन",
    "zh": "全屏",
    "es": "Pantalla completa",
    "fr": "Plein écran",
    "ar": "ملء الشاشة",
    "ja": "全画面",
    "ko": "전체 화면",
    "de": "Vollbild",
    "pt": "Tela cheia",
    "ru": "Полный экран",
    "it": "Schermo intero",
    "tr": "Tam ekran",
    "id": "Layar penuh",
    "vi": "Toàn màn hình",
    "th": "เต็มหน้าจอ",
    "nl": "Volledig scherm",
    "pl": "Pełny ekran",
    "sv": "Helskärm",
    "tl": "Buong screen",
}

MENU = {
    "en": "Menu",
    "ne": "मेनु",
    "hi": "मेनू",
    "zh": "菜单",
    "es": "Menú",
    "fr": "Menu",
    "ar": "القائمة",
    "ja": "メニュー",
    "ko": "메뉴",
    "de": "Menü",
    "pt": "Menu",
    "ru": "Меню",
    "it": "Menu",
    "tr": "Menü",
    "id": "Menu",
    "vi": "Menu",
    "th": "เมนู",
    "nl": "Menu",
    "pl": "Menu",
    "sv": "Meny",
    "tl": "Menu",
}

_BASE = """
<style>
html, body { overflow-x: hidden; }
.block-container {
  max-width: 100% !important;
  padding-left: 2rem !important;
  padding-right: 2rem !important;
}
.st-key-fs_mode { display: flex; justify-content: flex-end; margin-bottom: -0.4rem; }

/* computer: jawaf/sandesh ka action buttons halka, mouse launda spasta */
@media (hover: hover) {
  div[data-testid="stChatMessage"] div[data-testid="stHorizontalBlock"] {
    opacity: .28; transition: opacity .2s ease;
  }
  div[data-testid="stChatMessage"]:hover div[data-testid="stHorizontalBlock"],
  div[data-testid="stChatMessage"] div[data-testid="stHorizontalBlock"]:focus-within {
    opacity: 1;
  }
}

@media (max-width: 768px) {
  .block-container {
    padding-left: .75rem !important; padding-right: .75rem !important;
    padding-bottom: 7rem !important;
  }
  [data-baseweb="tab-list"] { overflow-x: auto !important; flex-wrap: nowrap !important; }
  .stButton button, .stDownloadButton button { min-height: 44px; }

  div[data-testid="stChatInput"] {
    position: fixed !important;
    left: 8px !important; right: 8px !important; width: auto !important;
    bottom: calc(env(safe-area-inset-bottom, 0px) + 8px) !important;
    z-index: 100000 !important;
    box-shadow: 0 8px 26px rgba(0, 0, 0, .28);
    border-radius: 16px;
  }

  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_new) {
    display: flex !important; flex-wrap: wrap !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_new) > div:last-child { order: 1; }
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_new) > div:first-child { order: 2; }

  div[style*="height: 497px"], div[style*="height:497px"] {
    height: 58vh !important; height: 58dvh !important; min-height: 260px;
  }
}

@media (max-width: 640px) {
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_regen):not(:has(.st-key-dc_new)),
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_retry):not(:has(.st-key-dc_new)),
  div[data-testid="stChatMessage"] div[data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important; gap: .25rem !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_regen):not(:has(.st-key-dc_new)) > div,
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_retry):not(:has(.st-key-dc_new)) > div,
  div[data-testid="stChatMessage"] div[data-testid="stHorizontalBlock"] > div {
    min-width: 0 !important; flex: 1 1 0 !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_regen):not(:has(.st-key-dc_new)) button,
  div[data-testid="stHorizontalBlock"]:has(.st-key-dc_retry):not(:has(.st-key-dc_new)) button {
    font-size: .75rem !important; padding: .25rem .35rem !important;
  }
}
</style>
"""

_FULL = """
<style>
/* Streamlit ko aafno chrome lukaune */
header[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stFooter"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"],
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapseButton"] { display: none !important; }

/* sidebar = bayaan ko drawer (Menu thichda khulchha) */
[data-testid="stSidebar"] {
  position: fixed !important;
  top: 0 !important; bottom: 0 !important; left: 0 !important;
  width: min(340px, 88vw) !important; min-width: 0 !important;
  margin-left: 0 !important;
  transform: translateX(-105%) !important;
  visibility: hidden !important;
  z-index: 1000001 !important;
  box-shadow: 10px 0 34px rgba(0, 0, 0, .4);
  transition: transform .25s ease, visibility 0s linear .25s;
}
body.fs-menu [data-testid="stSidebar"] {
  transform: translateX(0) !important;
  visibility: visible !important;
  transition: transform .25s ease, visibility 0s;
}
[data-testid="stSidebar"] > div:first-child { height: 100% !important; overflow-y: auto !important; }

.fs-backdrop {
  display: none; position: fixed; inset: 0; z-index: 1000000;
  background: rgba(0, 0, 0, .45);
}
body.fs-menu .fs-backdrop { display: block; }

.fs-menu-close {
  display: none; position: fixed; z-index: 1000002;
  top: calc(env(safe-area-inset-top, 0px) + 8px);
  left: calc(min(340px, 88vw) - 46px);
  width: 36px; height: 36px; border: 0; border-radius: 50%; cursor: pointer;
  background: rgba(0, 0, 0, .4); color: #fff; font-size: 18px; line-height: 1;
  align-items: center; justify-content: center;
}
body.fs-menu .fs-menu-close { display: flex; }

/* tala bayaan "dock": Menu + Full screen switch */
.fs-menu-btn {
  position: fixed; left: 12px; z-index: 999999;
  bottom: calc(env(safe-area-inset-bottom, 0px) + 138px);
  display: inline-flex; align-items: center; gap: 6px;
  padding: 9px 16px; border: 0; border-radius: 999px; cursor: pointer;
  font: 600 14px/1 system-ui, sans-serif; color: #fff;
  background: linear-gradient(120deg, #6366f1, #8b5cf6);
  box-shadow: 0 8px 22px rgba(79, 70, 229, .45);
}
.fs-menu-btn:hover { filter: brightness(1.08); }

.st-key-fs_mode {
  position: fixed !important;
  top: auto; right: auto; left: 12px;
  bottom: calc(env(safe-area-inset-bottom, 0px) + 88px);
  z-index: 999999;
  margin: 0 !important; width: auto !important;
  padding: 4px 12px; border-radius: 999px;
  background: rgba(79, 70, 229, .95);
  box-shadow: 0 8px 22px rgba(0, 0, 0, .3);
}
.st-key-fs_mode label, .st-key-fs_mode p, .st-key-fs_mode span { color: #fff !important; }

.block-container {
  max-width: 100% !important;
  padding: calc(env(safe-area-inset-top, 0px) + .8rem) 1rem 7.5rem 1rem !important;
}

div[data-testid="stChatInput"] {
  position: fixed !important;
  bottom: calc(env(safe-area-inset-bottom, 0px) + 10px) !important;
  left: 50% !important; right: auto !important;
  transform: translateX(-50%) !important;
  width: min(1100px, calc(100vw - 2rem)) !important;
  z-index: 100000 !important;
  box-shadow: 0 10px 30px rgba(0, 0, 0, .3);
  border-radius: 16px;
}

div[style*="height: 620px"], div[style*="height:620px"] {
  height: calc(100vh - 430px) !important;
  height: calc(100dvh - 430px) !important;
  min-height: 260px;
}
@media (max-width: 640px) {
  .block-container { padding-left: .6rem !important; padding-right: .6rem !important; }
  div[style*="height: 620px"], div[style*="height:620px"] {
    height: calc(100dvh - 380px) !important; min-height: 240px;
  }
}
</style>
"""

_JS = """
<script>
try {
  var w = window.parent, d = w.document;
  if (!w.__fsKit2) {
    w.__fsKit2 = true;
    var openMenu = function () {
      var s = d.querySelector('[data-testid="stSidebar"]');
      if (s && s.getAttribute('aria-expanded') === 'false') {
        var c = d.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button, [data-testid="collapsedControl"] button');
        if (c) c.click();
      }
      d.body.classList.add('fs-menu');
    };
    var closeMenu = function () { d.body.classList.remove('fs-menu'); };
    d.addEventListener('click', function (e) {
      var t = e.target;
      if (!t || !t.closest) return;
      if (t.closest('.fs-menu-btn')) {
        if (d.body.classList.contains('fs-menu')) closeMenu(); else openMenu();
      } else if (t.closest('.fs-menu-close') || t.closest('.fs-backdrop') || t.closest('.st-key-fs_mode')) {
        closeMenu();
      }
    }, true);
    d.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      if (d.body.classList.contains('fs-menu')) { closeMenu(); return; }
      var i = d.querySelector('.st-key-fs_mode input');
      var l = d.querySelector('.st-key-fs_mode label');
      if (i && i.checked && l) l.click();
    });
  }
} catch (e) {}
</script>
"""


def apply():
    ss = st.session_state
    lang = ss.get("ui_lang", "en")
    st.markdown(_BASE, unsafe_allow_html=True)
    if not ss.get("user"):
        return  # login page ma toggle nadekhaune

    _newsess = "fs_mode" not in ss
    if "fs_mode" not in ss:  # refresh pachi pani URL (?fs=1) bata sajhne
        try:
            ss["fs_mode"] = str(st.query_params.get("fs", "")) == "1"
        except Exception:
            ss["fs_mode"] = False

    on = st.toggle("⛶ " + LABELS.get(lang, LABELS["en"]), key="fs_mode")

    try:
        cur = st.query_params.get("fs")
        if on and cur != "1":
            st.query_params["fs"] = "1"
        elif (not on) and cur is not None:
            del st.query_params["fs"]
    except Exception:
        pass

    ss["fs_h"] = (
        620 if on else 497
    )  # chat baksa ko unchai (CSS le screen anusar badlincha)
    if on:
        st.markdown(_FULL, unsafe_allow_html=True)
        label = MENU.get(lang, MENU["en"])
        st.markdown(
            '<div class="fs-backdrop"></div>\n'
            '<button class="fs-menu-btn" type="button">☰ ' + label + "</button>\n"
            '<button class="fs-menu-close" type="button">✕</button>',
            unsafe_allow_html=True,
        )
    components.html(_JS, height=0)
    try:
        import dash_fix
        dash_fix.apply(on, _newsess)
    except Exception:
        pass
    try:
        import claude_input

        claude_input.apply(on)
    except Exception:
        pass
