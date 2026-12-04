# app_i18n.py - app.py ko sidebar ka lagi 21-bhasha text + dobbar emoji hataune helper
import streamlit as st

LANGS = [
    "en",
    "ne",
    "hi",
    "zh",
    "es",
    "fr",
    "ar",
    "ja",
    "ko",
    "de",
    "pt",
    "ru",
    "it",
    "tr",
    "id",
    "vi",
    "th",
    "nl",
    "pl",
    "sv",
    "tl",
]

# Order: en ne hi zh es fr ar ja ko de pt ru it tr id vi th nl pl sv tl
_RAW = {
    "help": "Help|मद्दत|सहायता|帮助|Ayuda|Aide|مساعدة|ヘルプ|도움말|Hilfe|Ajuda|Помощь|Aiuto|Yardım|Bantuan|Trợ giúp|ความช่วยเหลือ|Help|Pomoc|Hjälp|Tulong",
    "privacy": "Privacy|गोपनीयता|गोपनीयता|隐私|Privacidad|Confidentialité|الخصوصية|プライバシー|개인정보|Datenschutz|Privacidade|Конфиденциальность|Privacy|Gizlilik|Privasi|Quyền riêng tư|ความเป็นส่วนตัว|Privacy|Prywatność|Integritet|Privacy",
    "about": "About|हाम्रो बारे|हमारे बारे में|关于|Acerca de|À propos|حول|概要|소개|Über uns|Sobre|О нас|Informazioni|Hakkında|Tentang|Giới thiệu|เกี่ยวกับ|Over ons|O nas|Om oss|Tungkol sa",
    "made": "Made with ❤️ in Nepal|नेपालमा ❤️ सँग निर्मित|नेपाल में ❤️ से बनाया गया|在尼泊尔用 ❤️ 打造|Hecho con ❤️ en Nepal|Fait avec ❤️ au Népal|صُنع بـ ❤️ في نيبال|ネパールで ❤️ を込めて制作|네팔에서 ❤️ 으로 제작|Mit ❤️ in Nepal gemacht|Feito com ❤️ no Nepal|Сделано с ❤️ в Непале|Fatto con ❤️ in Nepal|Nepal'de ❤️ ile yapıldı|Dibuat dengan ❤️ di Nepal|Được làm bằng ❤️ tại Nepal|สร้างด้วย ❤️ ในเนปาล|Gemaakt met ❤️ in Nepal|Stworzone z ❤️ w Nepalu|Gjort med ❤️ i Nepal|Ginawa nang may ❤️ sa Nepal",
}

TT = {}
for _k, _v in _RAW.items():
    _p = _v.split("|")
    if len(_p) == len(LANGS):
        TT[_k] = dict(zip(LANGS, _p))
    else:
        print("app_i18n:", _k, "has", len(_p), "values, need", len(LANGS))
        TT[_k] = {"en": _p[0]}


def tt(key, lang=None):
    """21-bhasha label. Kunai key/bhasha chhaina bhane English."""
    if lang is None:
        lang = st.session_state.get("ui_lang", "en")
    d = TT.get(key) or {}
    return d.get(lang) or d.get("en") or key


def se(s):
    """Translation ko suruko emoji hataune (code ma pahilai emoji bhayeko thau ma dobbar nahos)."""
    s = str(s)
    i = 0
    while i < len(s):
        ch = s[i]
        if ch in " \ufe0f\u200d" or (ord(ch) >= 0x2190 and not ch.isalnum()):
            i += 1
        else:
            break
    return s[i:] if i < len(s) else s
