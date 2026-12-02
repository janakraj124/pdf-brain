# chat_extras.py - chat_tab.py ko lagi:
# 21-bhasha TTS (jawaf ko bhasha aafai chinne), friendly error, model fallback, Gemini voice
import html
import io
import json
import os
import re
import wave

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

TAGS = {
    "en": "en-US",
    "ne": "ne-NP",
    "hi": "hi-IN",
    "zh": "zh-CN",
    "es": "es-ES",
    "fr": "fr-FR",
    "ar": "ar-SA",
    "ja": "ja-JP",
    "ko": "ko-KR",
    "de": "de-DE",
    "pt": "pt-BR",
    "ru": "ru-RU",
    "it": "it-IT",
    "tr": "tr-TR",
    "id": "id-ID",
    "vi": "vi-VN",
    "th": "th-TH",
    "nl": "nl-NL",
    "pl": "pl-PL",
    "sv": "sv-SE",
    "tl": "fil-PH",
    "bn": "bn-BD",
}

# Pahilo = chahieko, pachi = fallback (nepali nabhaye hindi, aadi)
CANDS = {
    "en": ["en-US", "en-GB", "en-IN", "en"],
    "ne": ["ne-NP", "ne-IN", "ne", "hi-IN", "hi"],
    "hi": ["hi-IN", "hi"],
    "zh": ["zh-CN", "zh-TW", "zh-HK", "zh"],
    "tl": ["fil-PH", "fil", "tl-PH", "tl"],
    "bn": ["bn-BD", "bn-IN", "bn", "hi-IN"],
}

LATIN_UI = {
    "en",
    "es",
    "fr",
    "de",
    "pt",
    "it",
    "tr",
    "id",
    "vi",
    "nl",
    "pl",
    "sv",
    "tl",
}
_EN_STOP = {
    "the",
    "and",
    "is",
    "are",
    "to",
    "of",
    "you",
    "that",
    "this",
    "for",
    "with",
    "what",
    "how",
    "can",
    "your",
    "will",
    "have",
}
_NE_MARK = {
    "छ",
    "छन्",
    "छु",
    "छौं",
    "हुन्छ",
    "हुन्",
    "गर्नुहोस्",
    "गर्नुपर्छ",
    "तपाईं",
    "तपाईंको",
    "छैन",
    "भन्ने",
    "थियो",
    "भएको",
    "मा",
    "लाई",
    "बाट",
}
_HI_MARK = {
    "है",
    "हैं",
    "था",
    "थी",
    "थे",
    "नहीं",
    "आप",
    "करें",
    "करना",
    "में",
    "यह",
    "वह",
    "और",
    "लिए",
    "साथ",
    "से",
}


def _script_counts(s):
    c = {
        "deva": 0,
        "beng": 0,
        "arab": 0,
        "hang": 0,
        "kana": 0,
        "han": 0,
        "thai": 0,
        "cyr": 0,
        "latn": 0,
    }
    for ch in s:
        o = ord(ch)
        if 0x0900 <= o <= 0x097F:
            c["deva"] += 1
        elif 0x0980 <= o <= 0x09FF:
            c["beng"] += 1
        elif 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F:
            c["arab"] += 1
        elif 0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF:
            c["hang"] += 1
        elif 0x3040 <= o <= 0x30FF:
            c["kana"] += 1
        elif 0x4E00 <= o <= 0x9FFF:
            c["han"] += 1
        elif 0x0E00 <= o <= 0x0E7F:
            c["thai"] += 1
        elif 0x0400 <= o <= 0x04FF:
            c["cyr"] += 1
        elif ch.isalpha() and o < 0x0250:
            c["latn"] += 1
    return c


def detect_speech_lang(text, ui_lang="en"):
    """Jawaf ko akshar herera bolne bhasha chhanne (UI bhasha bata hoina)."""
    s = str(text)
    c = _script_counts(s)
    cjk = c["han"] + c["kana"]
    best = max(
        ["deva", "beng", "arab", "hang", "thai", "cyr", "latn"], key=lambda k: c[k]
    )
    top = c[best]
    if cjk and cjk >= top:
        return "ja" if c["kana"] else "zh"
    if top == 0:
        return ui_lang if ui_lang in TAGS else "en"
    if best == "deva":
        toks = re.findall("[\u0900-\u0963\u0966-\u097f]+", s)
        ne = sum(1 for w in toks if w in _NE_MARK)
        hi = sum(1 for w in toks if w in _HI_MARK)
        if hi > ne:
            return "hi"
        if ne > hi:
            return "ne"
        return ui_lang if ui_lang in ("ne", "hi") else "ne"
    if best == "latn":
        words = re.findall(r"[a-zA-Z']+", s.lower())
        hits = sum(1 for w in words if w in _EN_STOP)
        if words and hits >= 3 and hits / len(words) > 0.12:
            return "en"
        return ui_lang if ui_lang in LATIN_UI else "en"
    return {"beng": "bn", "arab": "ar", "hang": "ko", "thai": "th", "cyr": "ru"}[best]


def speech_text(text, limit=4000):
    """Markdown -> saaf bolne text (code, link, emoji, sources hataune)."""
    s = str(text)
    s = re.split(r"\n\n(?:\U0001F4DA|\U0001F310) \*\*", s)[0]
    s = re.sub(r"```.*?```", " ", s, flags=re.S)
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"(?m)^\s*[-*+]\s+", "", s)
    s = re.sub(r"[#*_>|~]", " ", s)
    s = re.sub(r"[\U0001F000-\U0001FAFF\u2300-\u23FF\u2600-\u27BF\uFE0F]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


_TTS_TPL = r"""<!doctype html><html><head><meta charset="utf-8"></head>
<body style="margin:0;background:transparent;overflow:hidden;font-family:sans-serif">
<button id="b" title="__TIP__" style="cursor:pointer;font-size:16px;line-height:1;padding:5px 12px;border-radius:10px;border:1px solid rgba(128,128,128,.35);background:rgba(128,128,128,.12);color:inherit">&#128266;</button><span id="s" style="font-size:11px;opacity:.75;margin-left:6px"></span>
<script>
const TEXT = __TEXT__;
const CANDS = __CANDS__;
const RATE = __RATE__;
const b = document.getElementById('b');
const s = document.getElementById('s');
const SPK = '\uD83D\uDD0A', STP = '\u23F9';
if (!('speechSynthesis' in window)) { b.style.display = 'none'; s.textContent = 'TTS n/a'; }
let on = false;
let cache = [];
function load() { try { cache = speechSynthesis.getVoices() || []; } catch (e) {} }
load();
try { speechSynthesis.onvoiceschanged = load; } catch (e) {}
function norm(x) { return (x || '').toLowerCase().replace(/_/g, '-'); }
function score(v) {
  const n = norm(v.name); let k = 0;
  if (n.indexOf('natural') >= 0) k += 2;
  if (n.indexOf('google') >= 0) k += 1;
  if (!v.localService) k += 1;
  return k;
}
function pick() {
  const vs = cache.length ? cache : speechSynthesis.getVoices();
  for (let i = 0; i < CANDS.length; i++) {
    const want = norm(CANDS[i]); const pre = want.split('-')[0];
    let pool = vs.filter(function (v) { return norm(v.lang) === want; });
    if (!pool.length) pool = vs.filter(function (v) { return norm(v.lang).split('-')[0] === pre; });
    if (pool.length) { pool.sort(function (a, c) { return score(c) - score(a); }); return pool[0]; }
  }
  return null;
}
function chunks(t) {
  const sents = t.match(/[^.!?\u3002\uFF01\uFF1F\u061F\u0964\n]+[.!?\u3002\uFF01\uFF1F\u061F\u0964]?/g) || [t];
  const out = []; let cur = '';
  sents.forEach(function (x) {
    x = x.trim(); if (!x) return;
    while (x.length > 170) { out.push(x.slice(0, 170)); x = x.slice(170); }
    if ((cur + ' ' + x).length > 170) { if (cur) out.push(cur); cur = x; }
    else { cur = (cur + ' ' + x).trim(); }
  });
  if (cur) out.push(cur);
  return out;
}
function stopAll() { speechSynthesis.cancel(); on = false; b.innerHTML = SPK; }
b.onclick = function () {
  if (on) { stopAll(); return; }
  speechSynthesis.cancel();
  const v = pick();
  s.textContent = v ? v.lang : '\u26A0 no voice';
  const parts = chunks(TEXT);
  setTimeout(function () {
    parts.forEach(function (p, i) {
      const u = new SpeechSynthesisUtterance(p);
      u.lang = v ? v.lang : CANDS[0];
      if (v) u.voice = v;
      u.rate = RATE;
      if (i === parts.length - 1) u.onend = stopAll;
      u.onerror = function (e) {
        if (e.error !== 'interrupted' && e.error !== 'canceled') { s.textContent = '\u26A0 ' + e.error; stopAll(); }
      };
      speechSynthesis.speak(u);
    });
    on = true; b.innerHTML = STP;
  }, 80);
};
</script></body></html>"""


def _js(x):
    return (
        json.dumps(x, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def tts_html(text, ui_lang="en", tip="Listen", rate=1.0):
    speech = speech_text(text, 4000)
    code = detect_speech_lang(speech, ui_lang)
    cands = CANDS.get(code) or [TAGS.get(code, code), code]
    try:
        r = min(2.0, max(0.5, float(rate)))
    except Exception:
        r = 1.0
    return (
        _TTS_TPL.replace("__TEXT__", _js(speech))
        .replace("__CANDS__", _js(cands))
        .replace("__RATE__", str(r))
        .replace("__TIP__", html.escape(str(tip), quote=True))
    )


# ---------------- friendly errors (21 bhasha) ----------------
_ERR_RAW = {
    "quota": "AI quota is used up. Wait about a minute and press Retry (or switch model / enable billing).|AI को कोटा सकियो। करिब १ मिनेट कुरेर फेरि प्रयास थिच्नुहोस् (वा अर्को मोडेल प्रयोग गर्नुहोस्)।|AI का कोटा खत्म हो गया। लगभग 1 मिनट रुककर फिर कोशिश दबाएँ (या दूसरा मॉडल चुनें)।|AI 额度已用完。请等待约 1 分钟后点击重试（或更换模型）。|Se agotó la cuota de IA. Espera aproximadamente un minuto y pulsa Reintentar (o cambia de modelo).|Le quota d'IA est épuisé. Attendez environ une minute puis cliquez sur Réessayer (ou changez de modèle).|انتهت حصة الذكاء الاصطناعي. انتظر دقيقة تقريبًا ثم اضغط إعادة المحاولة (أو غيّر النموذج).|AI の利用枠を使い切りました。1 分ほど待ってから再試行を押してください（またはモデルを変更）。|AI 사용 한도를 모두 썼습니다. 약 1분 후 다시 시도를 누르세요 (또는 모델을 바꾸세요).|Das KI-Kontingent ist aufgebraucht. Warte etwa eine Minute und klicke auf Erneut versuchen (oder wechsle das Modell).|A cota de IA acabou. Aguarde cerca de um minuto e clique em Tentar novamente (ou troque de modelo).|Квота ИИ исчерпана. Подождите около минуты и нажмите «Повторить» (или смените модель).|La quota IA è esaurita. Attendi circa un minuto e premi Riprova (o cambia modello).|YZ kotası doldu. Yaklaşık bir dakika bekleyip Tekrar dene'ye basın (veya modeli değiştirin).|Kuota AI habis. Tunggu sekitar satu menit lalu tekan Coba lagi (atau ganti model).|Đã hết hạn mức AI. Hãy đợi khoảng 1 phút rồi nhấn Thử lại (hoặc đổi mô hình).|โควตา AI หมดแล้ว รอประมาณ 1 นาทีแล้วกดลองอีกครั้ง (หรือเปลี่ยนโมเดล)|Het AI-quotum is op. Wacht ongeveer een minuut en klik op Opnieuw proberen (of wissel van model).|Limit AI został wyczerpany. Poczekaj około minuty i kliknij Spróbuj ponownie (lub zmień model).|AI-kvoten är slut. Vänta ungefär en minut och klicka på Försök igen (eller byt modell).|Naubos na ang AI quota. Maghintay ng mga isang minuto at pindutin ang Subukan muli (o magpalit ng model).",
    "busy": "The AI service is busy right now. Please press Retry in a few seconds.|AI सेवा अहिले व्यस्त छ। केही सेकेन्डपछि फेरि प्रयास थिच्नुहोस्।|AI सेवा अभी व्यस्त है। कुछ सेकंड बाद फिर कोशिश दबाएँ।|AI 服务当前繁忙，请几秒钟后点击重试。|El servicio de IA está ocupado. Pulsa Reintentar en unos segundos.|Le service d'IA est occupé. Cliquez sur Réessayer dans quelques secondes.|خدمة الذكاء الاصطناعي مشغولة الآن. اضغط إعادة المحاولة بعد ثوانٍ.|AI サービスが混み合っています。数秒後に再試行を押してください。|AI 서비스가 혼잡합니다. 몇 초 후 다시 시도를 누르세요.|Der KI-Dienst ist gerade ausgelastet. Klicke in ein paar Sekunden auf Erneut versuchen.|O serviço de IA está ocupado. Clique em Tentar novamente em alguns segundos.|Сервис ИИ сейчас перегружен. Нажмите «Повторить» через несколько секунд.|Il servizio IA è occupato. Premi Riprova tra qualche secondo.|YZ hizmeti şu an yoğun. Birkaç saniye sonra Tekrar dene'ye basın.|Layanan AI sedang sibuk. Tekan Coba lagi beberapa detik lagi.|Dịch vụ AI đang bận. Hãy nhấn Thử lại sau vài giây.|บริการ AI กำลังยุ่ง กรุณากดลองอีกครั้งในอีกสักครู่|De AI-dienst is momenteel druk. Klik over een paar seconden op Opnieuw proberen.|Usługa AI jest teraz zajęta. Kliknij Spróbuj ponownie za kilka sekund.|AI-tjänsten är upptagen just nu. Klicka på Försök igen om några sekunder.|Abala ang AI service ngayon. Pindutin ang Subukan muli pagkalipas ng ilang segundo.",
    "key": "Gemini API key is missing or invalid. Set GEMINI_API_KEY in .env (or Streamlit Secrets) and restart.|Gemini API key छैन वा मिलेन। .env (वा Streamlit Secrets) मा GEMINI_API_KEY राखेर फेरि चलाउनुहोस्।|Gemini API key नहीं है या गलत है। .env (या Streamlit Secrets) में GEMINI_API_KEY डालकर दोबारा चलाएँ।|缺少 Gemini API 密钥或密钥无效。请在 .env（或 Streamlit Secrets）中设置 GEMINI_API_KEY 并重启。|Falta la clave de API de Gemini o no es válida. Define GEMINI_API_KEY en .env (o en Streamlit Secrets) y reinicia.|La clé API Gemini est absente ou invalide. Définissez GEMINI_API_KEY dans .env (ou Streamlit Secrets) puis redémarrez.|مفتاح Gemini API مفقود أو غير صالح. ضع GEMINI_API_KEY في ملف .env (أو Streamlit Secrets) ثم أعد التشغيل.|Gemini API キーがないか無効です。.env（または Streamlit Secrets）に GEMINI_API_KEY を設定して再起動してください。|Gemini API 키가 없거나 올바르지 않습니다. .env(또는 Streamlit Secrets)에 GEMINI_API_KEY를 설정하고 다시 시작하세요.|Der Gemini-API-Schlüssel fehlt oder ist ungültig. Setze GEMINI_API_KEY in .env (oder Streamlit Secrets) und starte neu.|A chave da API Gemini está ausente ou inválida. Defina GEMINI_API_KEY no .env (ou Streamlit Secrets) e reinicie.|Ключ Gemini API отсутствует или недействителен. Укажите GEMINI_API_KEY в .env (или Streamlit Secrets) и перезапустите.|La chiave API Gemini manca o non è valida. Imposta GEMINI_API_KEY in .env (o Streamlit Secrets) e riavvia.|Gemini API anahtarı eksik veya geçersiz. .env (veya Streamlit Secrets) içine GEMINI_API_KEY ekleyip yeniden başlatın.|Kunci API Gemini hilang atau tidak valid. Setel GEMINI_API_KEY di .env (atau Streamlit Secrets) lalu mulai ulang.|Thiếu khóa API Gemini hoặc khóa không hợp lệ. Đặt GEMINI_API_KEY trong .env (hoặc Streamlit Secrets) rồi khởi động lại.|ไม่มี Gemini API key หรือไม่ถูกต้อง ตั้งค่า GEMINI_API_KEY ใน .env (หรือ Streamlit Secrets) แล้วรีสตาร์ท|De Gemini API-sleutel ontbreekt of is ongeldig. Stel GEMINI_API_KEY in .env (of Streamlit Secrets) in en start opnieuw.|Brak klucza API Gemini lub jest nieprawidłowy. Ustaw GEMINI_API_KEY w .env (lub Streamlit Secrets) i uruchom ponownie.|Gemini API-nyckeln saknas eller är ogiltig. Ange GEMINI_API_KEY i .env (eller Streamlit Secrets) och starta om.|Nawawala o hindi valid ang Gemini API key. Itakda ang GEMINI_API_KEY sa .env (o Streamlit Secrets) at i-restart.",
}

_ERR = {}
for _k, _v in _ERR_RAW.items():
    _p = _v.split("|")
    if len(_p) == len(LANGS):
        _ERR[_k] = dict(zip(LANGS, _p))
    else:
        print("chat_extras:", _k, "has", len(_p), "values, need", len(LANGS))
        _ERR[_k] = {"en": _p[0]}


def friendly_error(e, lang="en"):
    s = str(e)
    low = s.lower()
    if re.search(r"\b429\b", s) or "resource_exhausted" in low or "quota" in low:
        key = "quota"
    elif re.search(r"\b503\b", s) or "unavailable" in low or "overloaded" in low:
        key = "busy"
    elif any(
        x in low
        for x in (
            "api key",
            "api_key",
            "missing key",
            "permission_denied",
            "unauthenticated",
            "invalid_argument: api",
        )
    ):
        key = "key"
    else:
        return "Error: " + s[:300]
    d = _ERR[key]
    return d.get(lang) or d["en"]


def is_retryable(e):
    s = str(e)
    low = s.lower()
    return (
        bool(re.search(r"\b(429|503)\b", s))
        or "resource_exhausted" in low
        or "unavailable" in low
        or "overloaded" in low
    )


def models(primary):
    """GEMINI_FALLBACK_MODELS=model1,model2 (.env) bata fallback list."""
    out = [primary]
    for m in os.getenv("GEMINI_FALLBACK_MODELS", "").split(","):
        m = m.strip()
        if m and m not in out:
            out.append(m)
    return out


def gemini_tts(client, model, text, voice="Kore"):
    """Gemini TTS model bata WAV bytes (GEMINI_TTS_MODEL .env ma hunuparchha)."""
    from google.genai import types

    resp = client.models.generate_content(
        model=model,
        contents=text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                )
            ),
        ),
    )
    pcm = resp.candidates[0].content.parts[0].inline_data.data
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return buf.getvalue()


# ---------------- suggestion buttons (/image wala pani 21 bhasha) ----------------
IMG_SUGG = {
    "a snowy Himalayan village at sunrise, cinematic": {
        "en": "a snowy Himalayan village at sunrise, cinematic",
        "ne": "सूर्योदयमा हिउँले ढाकिएको हिमाली गाउँ, सिनेमेटिक शैलीमा",
        "hi": "सूर्योदय के समय बर्फ़ से ढका हिमालयी गाँव, सिनेमाई शैली में",
        "zh": "日出时分被白雪覆盖的喜马拉雅山村，电影质感",
        "es": "un pueblo nevado del Himalaya al amanecer, estilo cinematográfico",
        "fr": "un village himalayen enneigé au lever du soleil, style cinématographique",
        "ar": "قرية هيمالايا مكسوة بالثلوج عند شروق الشمس، بأسلوب سينمائي",
        "ja": "日の出の雪に覆われたヒマラヤの村、シネマティックな雰囲気",
        "ko": "해돋이 무렵 눈 덮인 히말라야 마을, 영화 같은 분위기",
        "de": "ein verschneites Himalaya-Dorf bei Sonnenaufgang, filmischer Stil",
        "pt": "uma vila nevada do Himalaia ao nascer do sol, estilo cinematográfico",
        "ru": "заснеженная гималайская деревня на рассвете, кинематографичный стиль",
        "it": "un villaggio himalayano innevato all'alba, stile cinematografico",
        "tr": "gün doğumunda karla kaplı bir Himalaya köyü, sinematik tarz",
        "id": "desa Himalaya yang bersalju saat matahari terbit, gaya sinematik",
        "vi": "một ngôi làng Himalaya phủ tuyết lúc bình minh, phong cách điện ảnh",
        "th": "หมู่บ้านหิมาลัยปกคลุมด้วยหิมะยามพระอาทิตย์ขึ้น สไตล์ภาพยนตร์",
        "nl": "een besneeuwd Himalaya-dorp bij zonsopgang, cinematografische stijl",
        "pl": "zaśnieżona wioska w Himalajach o wschodzie słońca, styl filmowy",
        "sv": "en snötäckt by i Himalaya vid soluppgången, filmisk stil",
        "tl": "isang nayon sa Himalaya na balot ng niyebe sa pagsikat ng araw, estilong sinematiko",
    },
    "a friendly robot teaching kids in Kathmandu": {
        "en": "a friendly robot teaching kids in Kathmandu",
        "ne": "काठमाडौंमा बालबालिकालाई पढाउँदै गरेको मित्रवत् रोबोट",
        "hi": "काठमांडू में बच्चों को पढ़ाता हुआ एक दोस्ताना रोबोट",
        "zh": "在加德满都教孩子们的友好机器人",
        "es": "un robot amigable enseñando a niños en Katmandú",
        "fr": "un robot sympathique qui enseigne à des enfants à Katmandou",
        "ar": "روبوت ودود يعلّم الأطفال في كاتماندو",
        "ja": "カトマンズで子どもたちに教えるフレンドリーなロボット",
        "ko": "카트만두에서 아이들을 가르치는 친근한 로봇",
        "de": "ein freundlicher Roboter, der Kindern in Kathmandu Unterricht gibt",
        "pt": "um robô simpático ensinando crianças em Katmandu",
        "ru": "дружелюбный робот учит детей в Катманду",
        "it": "un robot amichevole che insegna ai bambini a Kathmandu",
        "tr": "Katmandu'da çocuklara ders veren sevimli bir robot",
        "id": "robot ramah yang mengajar anak-anak di Kathmandu",
        "vi": "một chú robot thân thiện đang dạy trẻ em ở Kathmandu",
        "th": "หุ่นยนต์ใจดีกำลังสอนเด็ก ๆ ในกาฐมาณฑุ",
        "nl": "een vriendelijke robot die kinderen lesgeeft in Kathmandu",
        "pl": "przyjazny robot uczący dzieci w Katmandu",
        "sv": "en vänlig robot som undervisar barn i Kathmandu",
        "tl": "isang magiliw na robot na nagtuturo sa mga bata sa Kathmandu",
    },
}


def sugg(s, lang="en"):
    """Suggestion button ko text: /image wala IMG_SUGG bata, baaki chat_ui_langs bata."""
    s = str(s)
    if lang == "en":
        return s
    if s.startswith("/image "):
        rest = s[len("/image ") :].strip()
        return "/image " + IMG_SUGG.get(rest, {}).get(lang, rest)
    try:
        from chat_ui_langs import L

        return L(s, lang)
    except Exception:
        return
