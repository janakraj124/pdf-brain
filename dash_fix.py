# dash_fix.py v2 - login pachi maathi scroll, sticky tabs, docked chat input, khali thau hataune,
# scroll-to-top, MOBILE: chat column stack, compact hero, + new chat button
import streamlit as st
import streamlit.components.v1 as components

STICKY_TABS = True  # False garda tab patti sticky hudaina
TOP_BUTTON = True  # False garda "maathi" button hudaina
NEW_CHAT_FAB = True  # False garda phone ko "+ new chat" button hudaina

_CSS = r"""
<style>
/* 1. lukeko <style> baksa le chhadeko khali thau hataune */
div[data-testid="stElementContainer"]:has(> div[data-testid="stMarkdown"] > div[data-testid="stMarkdownContainer"] > style:only-child),
div.element-container:has(> div[data-testid="stMarkdown"] > div[data-testid="stMarkdownContainer"] > style:only-child),
div[data-testid="stElementContainer"]:has(> div > div > style:only-child),
div.element-container:has(> div > div > style:only-child) {
  display: none !important;
}
/* zero-height script iframe ko thau */
div[data-testid="stElementContainer"]:has(> iframe[height="0"]),
div[data-testid="stElementContainer"]:has(> div > iframe[height="0"]),
div[data-testid="stElementContainer"]:has(> div > div > iframe[height="0"]),
div.element-container:has(> iframe[height="0"]),
div.element-container:has(> div > iframe[height="0"]) {
  position: absolute !important; width: 0 !important; height: 0 !important;
  overflow: hidden !important; margin: 0 !important; padding: 0 !important;
  opacity: 0 !important; pointer-events: none !important;
}

/* 2. Deploy button */
[data-testid="stAppDeployButton"], [data-testid="stDeployButton"], .stDeployButton {
  display: none !important;
}

/* 3. sticky tab patti */
.dash-tabs {
  position: sticky !important;
  top: var(--dash-top, 0px) !important;
  z-index: 990 !important;
  background: var(--cc-bg, Canvas) !important;
  box-shadow: 0 6px 14px -10px rgba(0, 0, 0, .35);
}

/* 4. computer: chat input sadhai tala, sidebar khulda tyasko chheu ma bichma */
@media (min-width: 769px) {
  .block-container { padding-bottom: 8rem !important; }
  div[data-testid="stChatInput"] {
    position: fixed !important;
    bottom: calc(env(safe-area-inset-bottom, 0px) + 14px) !important;
    left: calc(var(--dash-left, 0px) + (100vw - var(--dash-left, 0px)) / 2) !important;
    right: auto !important;
    transform: translateX(-50%) !important;
    width: min(900px, calc(100vw - var(--dash-left, 0px) - 2.5rem)) !important;
    z-index: 100000 !important;
  }
  .stApp::after {
    content: ""; position: fixed; left: var(--dash-left, 0px); right: 0; bottom: 0; height: 96px;
    background: linear-gradient(to top, var(--cc-bg, Canvas) 60%, transparent);
    pointer-events: none; z-index: 99990;
  }
  div[style*="height: 497px"], div[style*="height:497px"] {
    height: calc(100vh - 360px) !important;
    height: calc(100dvh - 360px) !important;
    min-height: 320px;
  }
}

/* 5. PHONE: chat + controls */
@media (max-width: 768px) {
  .block-container { padding-bottom: 8rem !important; }

  /* duita mukhya column: ekmaathi arko (chat maathi, controls tala) */
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_new) {
    flex-direction: column !important; flex-wrap: nowrap !important; gap: .75rem !important;
  }
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_new) > div {
    width: 100% !important; min-width: 100% !important; max-width: 100% !important;
    flex: 0 0 auto !important;
  }
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_new) > div:last-child { order: 1 !important; }
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_new) > div:first-child { order: 2 !important; }

  /* chhoti patti haru (action buttons, chat list, memory) ekai line ma */
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_regen):not(:has(.st-key-dc_new)),
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_retry):not(:has(.st-key-dc_new)),
  .stApp div[data-testid="stHorizontalBlock"]:has([class*="st-key-dc_pick_"]):not(:has(.st-key-dc_new)),
  .stApp div[data-testid="stHorizontalBlock"]:has([class*="st-key-dc_memdel_"]):not(:has(.st-key-dc_new)),
  .stApp div[data-testid="stChatMessage"] div[data-testid="stHorizontalBlock"] {
    flex-direction: row !important; flex-wrap: nowrap !important; gap: .3rem !important;
  }
  .stApp div[data-testid="stHorizontalBlock"]:has([class*="st-key-dc_pick_"]):not(:has(.st-key-dc_new)) > div,
  .stApp div[data-testid="stHorizontalBlock"]:has([class*="st-key-dc_memdel_"]):not(:has(.st-key-dc_new)) > div {
    min-width: 0 !important;
  }
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_regen):not(:has(.st-key-dc_new)) > div,
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_retry):not(:has(.st-key-dc_new)) > div,
  .stApp div[data-testid="stChatMessage"] div[data-testid="stHorizontalBlock"] > div {
    min-width: 0 !important; flex: 1 1 0 !important; width: auto !important;
  }
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_regen):not(:has(.st-key-dc_new)) button,
  .stApp div[data-testid="stHorizontalBlock"]:has(.st-key-dc_retry):not(:has(.st-key-dc_new)) button {
    font-size: .75rem !important; padding: .25rem .35rem !important;
  }

  /* hero card: saano */
  .dc-hero { padding: 10px 12px !important; gap: 10px !important; margin-bottom: 10px !important; border-radius: 16px !important; }
  .dc-hero .ic { font-size: 1.3em !important; padding: 4px 8px !important; }
  .dc-hero .tt { font-size: 1em !important; }
  .dc-hero .sub { font-size: .7em !important; gap: 4px !important; }
  .dc-badge { padding: 2px 8px !important; }

  /* sandesh bubbles: chhoto padding */
  div[data-testid="stChatMessage"] { padding: 8px 10px !important; margin-bottom: 8px !important; }
}
</style>
"""

_JS = r"""
<script>
try {
  var w = window.parent, d = w.document;
  var SCROLL = __SCROLL__, STICKY = __STICKY__, TOPBTN = __TOPBTN__, FAB = __FAB__;
  function main() {
    return d.querySelector('[data-testid="stMain"]') || d.querySelector('section.main') || d.scrollingElement;
  }

  /* login pachi / naya session ma: maathi scroll + chat input ko autofocus hataune */
  if (SCROLL) {
    var stop = false;
    var halt = function () { stop = true; };
    ['wheel', 'touchstart', 'keydown', 'mousedown'].forEach(function (ev) {
      d.addEventListener(ev, halt, { once: true, capture: true, passive: true });
    });
    var up = function () {
      if (stop) return;
      try {
        var m = main();
        if (m && m.scrollTo) m.scrollTo(0, 0);
        w.scrollTo(0, 0);
        var a = d.activeElement;
        if (a && a.closest && a.closest('[data-testid="stChatInput"]')) a.blur();
      } catch (e) {}
    };
    up();
    [120, 350, 800, 1500, 2500].forEach(function (t) { w.setTimeout(up, t); });
  }

  if (!w.__dashFix2) {
    w.__dashFix2 = true;

    function update() {
      try {
        var left = 0;
        var s = d.querySelector('[data-testid="stSidebar"]');
        if (s && !d.body.classList.contains('fs-menu') && w.innerWidth > 768) {
          var cs = w.getComputedStyle(s), r = s.getBoundingClientRect();
          if (cs.visibility !== 'hidden' && cs.display !== 'none' && r.right > 0 && r.width > 0) left = Math.round(r.right);
        }
        d.documentElement.style.setProperty('--dash-left', left + 'px');

        var first = null;
        var lists = d.querySelectorAll('[data-testid="stMain"] [data-baseweb="tab-list"]');
        for (var i = 0; i < lists.length; i++) {
          var tabs = lists[i].closest('[data-testid="stTabs"]');
          var outer = (tabs && tabs.parentElement) ? tabs.parentElement.closest('[data-testid="stTabs"]') : null;
          if (!outer) { first = lists[i]; break; }
        }
        d.querySelectorAll('.dash-tabs').forEach(function (e) {
          if (e !== first || !STICKY) e.classList.remove('dash-tabs');
        });
        if (first && STICKY) first.classList.add('dash-tabs');

        var top = 0;
        var hdr = d.querySelector('header[data-testid="stHeader"]');
        if (hdr) {
          var hc = w.getComputedStyle(hdr);
          if (hc.display !== 'none' && hc.visibility !== 'hidden') {
            var hr = hdr.getBoundingClientRect();
            if (hr.height > 0 && hr.height < 200) top = Math.max(top, hr.bottom);
          }
        }
        var cand = d.querySelectorAll('.block-container [data-testid="stVerticalBlock"] > *, .block-container [data-testid="stVerticalBlock"] > * > *');
        var n = Math.min(cand.length, 300);
        for (var k = 0; k < n; k++) {
          var el = cand[k];
          if (el.classList.contains('dash-tabs') || el.closest('[data-testid="stTabs"]')) continue;
          var p = w.getComputedStyle(el).position;
          if (p === 'sticky' || p === 'fixed') {
            var rr = el.getBoundingClientRect();
            if (rr.height > 0 && rr.height < 220 && rr.top < 140 && rr.bottom > 0) top = Math.max(top, rr.bottom);
          }
        }
        var m2 = main();
        var base = (m2 && m2.getBoundingClientRect) ? m2.getBoundingClientRect().top : 0;
        d.documentElement.style.setProperty('--dash-top', Math.max(0, Math.round(top - base)) + 'px');
      } catch (e) {}
    }
    update();
    w.setInterval(update, 800);
    w.addEventListener('resize', update);

    d.querySelectorAll('.dash-top-btn, .dash-new-btn').forEach(function (e) { e.remove(); });

    if (TOPBTN) {
      var b = d.createElement('button');
      b.className = 'dash-top-btn'; b.type = 'button'; b.title = 'Top'; b.textContent = '\u2191';
      b.setAttribute('style', 'position:fixed;right:14px;bottom:calc(env(safe-area-inset-bottom,0px) + 86px);width:42px;height:42px;border:0;border-radius:50%;cursor:pointer;font-size:20px;line-height:1;color:#fff;background:linear-gradient(120deg,#6366f1,#8b5cf6);box-shadow:0 8px 22px rgba(79,70,229,.45);z-index:99995;display:none');
      b.onclick = function () {
        var m = main();
        if (m && m.scrollTo) m.scrollTo({ top: 0, behavior: 'smooth' });
        w.scrollTo({ top: 0, behavior: 'smooth' });
      };
      d.body.appendChild(b);
      d.addEventListener('scroll', function () {
        var m = main();
        var y = (m && m.scrollTop) || w.scrollY || 0;
        b.style.display = y > 500 ? 'block' : 'none';
      }, true);
    }

    if (FAB) {
      var f = d.createElement('button');
      f.className = 'dash-new-btn'; f.type = 'button'; f.title = 'New chat'; f.textContent = '+';
      f.setAttribute('style', 'position:fixed;right:14px;bottom:calc(env(safe-area-inset-bottom,0px) + 138px);width:46px;height:46px;border:0;border-radius:50%;cursor:pointer;font-size:28px;font-weight:300;line-height:1;color:#fff;background:linear-gradient(120deg,#d97757,#e8956f);box-shadow:0 8px 22px rgba(217,119,87,.45);z-index:99995;display:none');
      f.onclick = function () {
        var nb = d.querySelector('.st-key-dc_new button');
        if (nb) nb.click();
        var m = main();
        if (m && m.scrollTo) m.scrollTo({ top: 0, behavior: 'smooth' });
      };
      d.body.appendChild(f);
      w.setInterval(function () {
        var nb = d.querySelector('.st-key-dc_new button');
        var vis = !!(nb && nb.offsetParent !== null) && w.innerWidth <= 768;
        f.style.display = vis ? 'block' : 'none';
      }, 700);
    }
  }
} catch (e) {}
</script>
"""


def apply(fs=False, new_session=False):
    st.markdown(_CSS, unsafe_allow_html=True)
    js = (
        _JS.replace("__SCROLL__", "true" if new_session else "false")
        .replace("__STICKY__", "true" if STICKY_TABS else "false")
        .replace("__TOPBTN__", "true" if TOP_BUTTON else "false")
        .replace("__FAB__", "true" if NEW_CHAT_FAB else "false")
    )
    components.html(js, height=0)
