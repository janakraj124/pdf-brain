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


# ---------------- image error (free plan ma image banna didaina) ----------------
_IMG_FREE = {
    "en": "Image generation is not included in the free Gemini plan (quota = 0). Enable billing or prepaid credit in Google AI Studio, then try again.",
    "ne": "तस्बिर बनाउने सुविधा Gemini को निःशुल्क योजनामा आउँदैन (कोटा = 0)। Google AI Studio मा billing वा prepaid क्रेडिट सक्रिय गरेर फेरि प्रयास गर्नुहोस्।",
    "hi": "इमेज जनरेशन Gemini के मुफ़्त प्लान में शामिल नहीं है (कोटा = 0)। Google AI Studio में बिलिंग या प्रीपेड क्रेडिट चालू करके फिर कोशिश करें।",
}


def image_error(raw, lang="en"):
    s = str(raw)
    low = s.lower()
    if "| cloudflare:" in low:
        tail = s[low.index("| cloudflare:") + 13 :].strip()[:200]
        hint = (
            " (free daily limit may be used up; resets 00:00 UTC)"
            if "429" in tail
            else ""
        )
        return "Cloudflare image fallback failed: " + tail + hint
    if "limit: 0" in low and (
        "429" in s or "resource_exhausted" in low or "quota" in low
    ):
        return _IMG_FREE.get(lang) or _IMG_FREE["en"]
    return friendly_error(s, lang)


# ---------------- image UI texts in 21 languages ----------------
# Order: en ne hi zh es fr ar ja ko de pt ru it tr id vi th nl pl sv tl
_IMGUI_RAW = {
    "free_plan": "Image generation needs a paid Gemini plan (free quota = 0). Enable billing in Google AI Studio or add a Cloudflare key, then try again.|तस्बिर बनाउन Gemini को paid योजना चाहिन्छ (निःशुल्क कोटा = 0)। Google AI Studio मा billing सक्रिय गर्नुहोस् वा Cloudflare key थपेर फेरि प्रयास गर्नुहोस्।|इमेज बनाने के लिए Gemini का paid प्लान चाहिए (मुफ़्त कोटा = 0)। Google AI Studio में बिलिंग चालू करें या Cloudflare key जोड़कर फिर कोशिश करें।|生成图片需要付费的 Gemini 套餐（免费额度为 0）。请在 Google AI Studio 开通计费，或添加 Cloudflare 密钥后重试。|Generar imágenes requiere un plan de pago de Gemini (cuota gratuita = 0). Activa la facturación en Google AI Studio o añade una clave de Cloudflare y vuelve a intentarlo.|La génération d'images nécessite un forfait Gemini payant (quota gratuit = 0). Activez la facturation dans Google AI Studio ou ajoutez une clé Cloudflare, puis réessayez.|إنشاء الصور يتطلب خطة Gemini مدفوعة (الحصة المجانية = 0). فعّل الفوترة في Google AI Studio أو أضف مفتاح Cloudflare ثم حاول مجددًا.|画像生成には Gemini の有料プランが必要です（無料枠は 0）。Google AI Studio で課金を有効にするか、Cloudflare キーを追加して再試行してください。|이미지 생성에는 Gemini 유료 요금제가 필요합니다(무료 할당량 = 0). Google AI Studio에서 결제를 활성화하거나 Cloudflare 키를 추가한 뒤 다시 시도하세요.|Für die Bilderzeugung ist ein kostenpflichtiger Gemini-Tarif nötig (Gratis-Kontingent = 0). Aktiviere die Abrechnung in Google AI Studio oder füge einen Cloudflare-Schlüssel hinzu und versuche es erneut.|Gerar imagens exige um plano pago do Gemini (cota gratuita = 0). Ative o faturamento no Google AI Studio ou adicione uma chave da Cloudflare e tente novamente.|Для генерации изображений нужен платный тариф Gemini (бесплатная квота = 0). Включите оплату в Google AI Studio или добавьте ключ Cloudflare и повторите попытку.|La generazione di immagini richiede un piano Gemini a pagamento (quota gratuita = 0). Attiva la fatturazione in Google AI Studio o aggiungi una chiave Cloudflare e riprova.|Görsel oluşturmak için ücretli bir Gemini planı gerekir (ücretsiz kota = 0). Google AI Studio'da faturalandırmayı açın veya bir Cloudflare anahtarı ekleyip tekrar deneyin.|Pembuatan gambar membutuhkan paket Gemini berbayar (kuota gratis = 0). Aktifkan penagihan di Google AI Studio atau tambahkan kunci Cloudflare, lalu coba lagi.|Tạo ảnh cần gói Gemini trả phí (hạn mức miễn phí = 0). Hãy bật thanh toán trong Google AI Studio hoặc thêm khóa Cloudflare rồi thử lại.|การสร้างภาพต้องใช้แพ็กเกจ Gemini แบบเสียเงิน (โควตาฟรี = 0) เปิดการเรียกเก็บเงินใน Google AI Studio หรือเพิ่มคีย์ Cloudflare แล้วลองอีกครั้ง|Voor het maken van afbeeldingen is een betaald Gemini-abonnement nodig (gratis quotum = 0). Schakel facturering in Google AI Studio in of voeg een Cloudflare-sleutel toe en probeer opnieuw.|Generowanie obrazów wymaga płatnego planu Gemini (darmowy limit = 0). Włącz płatności w Google AI Studio lub dodaj klucz Cloudflare i spróbuj ponownie.|Bildgenerering kräver en betald Gemini-plan (gratis kvot = 0). Aktivera fakturering i Google AI Studio eller lägg till en Cloudflare-nyckel och försök igen.|Kailangan ng bayad na Gemini plan para sa paggawa ng larawan (libreng quota = 0). I-enable ang billing sa Google AI Studio o magdagdag ng Cloudflare key, saka subukan muli.",
    "cf_fail": "Cloudflare image fallback failed:|Cloudflare तस्बिर विकल्प असफल भयो:|Cloudflare इमेज विकल्प विफल रहा:|Cloudflare 备用生图失败：|Falló la alternativa de imágenes de Cloudflare:|Échec du secours d'images Cloudflare :|فشل بديل Cloudflare للصور:|Cloudflare の代替画像生成に失敗しました:|Cloudflare 대체 이미지 생성 실패:|Cloudflare-Bildersatz fehlgeschlagen:|Falha na alternativa de imagens da Cloudflare:|Не удалось сгенерировать через Cloudflare:|Alternativa immagini Cloudflare non riuscita:|Cloudflare görsel yedeği başarısız:|Cadangan gambar Cloudflare gagal:|Dự phòng tạo ảnh Cloudflare thất bại:|ตัวสำรอง Cloudflare สร้างภาพไม่สำเร็จ:|Cloudflare-afbeeldingsback-up mislukt:|Awaryjne generowanie obrazów Cloudflare nie powiodło się:|Cloudflares bildreserv misslyckades:|Nabigo ang image fallback ng Cloudflare:",
    "cf_limit": "The free daily limit may be used up (resets at 00:00 UTC).|निःशुल्क दैनिक सीमा सकिएको हुन सक्छ (UTC 00:00 मा रिसेट हुन्छ)।|मुफ़्त दैनिक सीमा खत्म हो सकती है (UTC 00:00 पर रीसेट होती है)।|免费每日额度可能已用完（UTC 00:00 重置）。|Puede que se haya agotado el límite diario gratuito (se restablece a las 00:00 UTC).|La limite quotidienne gratuite est peut-être atteinte (réinitialisation à 00:00 UTC).|ربما استُنفد الحد اليومي المجاني (يُعاد ضبطه عند 00:00 بالتوقيت العالمي).|無料の1日あたりの上限に達した可能性があります（UTC 00:00 にリセット）。|무료 일일 한도를 모두 썼을 수 있습니다(UTC 00:00에 초기화).|Das kostenlose Tageslimit ist möglicherweise aufgebraucht (Reset um 00:00 UTC).|O limite diário gratuito pode ter acabado (reinicia às 00:00 UTC).|Возможно, бесплатный дневной лимит исчерпан (сброс в 00:00 UTC).|Il limite giornaliero gratuito potrebbe essere esaurito (si azzera alle 00:00 UTC).|Ücretsiz günlük limit dolmuş olabilir (UTC 00:00'da sıfırlanır).|Batas harian gratis mungkin habis (direset pukul 00:00 UTC).|Hạn mức miễn phí hằng ngày có thể đã hết (đặt lại lúc 00:00 UTC).|โควตาฟรีรายวันอาจหมดแล้ว (รีเซ็ตเวลา 00:00 UTC)|De gratis daglimiet is mogelijk op (reset om 00:00 UTC).|Dzienny darmowy limit mógł zostać wyczerpany (reset o 00:00 UTC).|Den kostnadsfria dagsgränsen kan vara slut (nollställs 00:00 UTC).|Maaaring naubos na ang libreng arawang limit (nagre-reset ng 00:00 UTC).",
    "made": "image(s) created|तस्बिर बनाइयो|इमेज बनाई गई|张图片已生成|imagen(es) creada(s)|image(s) créée(s)|صورة تم إنشاؤها|枚の画像を生成しました|개의 이미지를 만들었습니다|Bild(er) erstellt|imagem(ns) criada(s)|изображений создано|immagine/i creata/e|görsel oluşturuldu|gambar dibuat|ảnh đã được tạo|ภาพถูกสร้างแล้ว|afbeelding(en) gemaakt|obraz(y) utworzono|bild(er) skapade|larawan ang nagawa",
    "prompt": "Prompt|प्रम्प्ट|प्रॉम्प्ट|提示词|Prompt|Prompt|الوصف|プロンプト|프롬프트|Prompt|Prompt|Запрос|Prompt|İstem|Prompt|Prompt|พรอมต์|Prompt|Prompt|Prompt|Prompt",
    "badge": "Image mode|तस्बिर मोड|इमेज मोड|图像模式|Modo imagen|Mode image|وضع الصور|画像モード|이미지 모드|Bildmodus|Modo imagem|Режим изображений|Modalità immagine|Görsel modu|Mode gambar|Chế độ hình ảnh|โหมดภาพ|Afbeeldingsmodus|Tryb obrazów|Bildläge|Image mode",
    "a_sq": "Square|वर्गाकार|वर्गाकार|正方形|Cuadrado|Carré|مربع|正方形|정사각형|Quadrat|Quadrado|Квадрат|Quadrato|Kare|Persegi|Vuông|จัตุรัส|Vierkant|Kwadrat|Kvadrat|Parisukat",
    "a_wide": "Wide|चौडा|चौड़ा|宽屏|Panorámico|Large|عريض|ワイド|와이드|Breit|Largo|Широкий|Largo|Geniş|Lebar|Rộng|แนวกว้าง|Breed|Szeroki|Bred|Malapad",
    "a_story": "Story|स्टोरी|स्टोरी|竖屏|Historia|Story|ستوري|ストーリー|스토리|Story|Story|Сторис|Storia|Hikaye|Cerita|Story|สตอรี|Story|Relacja|Story|Story",
    "a_land": "Landscape|ल्यान्डस्केप|लैंडस्केप|横向|Horizontal|Paysage|أفقي|横長|가로|Querformat|Paisagem|Альбомная|Orizzontale|Yatay|Lanskap|Ngang|แนวนอน|Liggend|Pozioma|Liggande|Pahalang",
    "a_port": "Portrait|पोर्ट्रेट|पोर्ट्रेट|竖向|Vertical|Portrait|عمودي|縦長|세로|Hochformat|Retrato|Портретная|Verticale|Dikey|Potret|Dọc|แนวตั้ง|Staand|Pionowa|Stående|Patayo",
    "s_auto": "Auto|स्वचालित|ऑटो|自动|Automático|Auto|تلقائي|自動|자동|Automatisch|Automático|Авто|Automatico|Otomatik|Otomatis|Tự động|อัตโนมัติ|Automatisch|Automatycznie|Automatiskt|Awtomatiko",
    "s_photo": "Photorealistic|फोटोजस्तै यथार्थ|फोटो जैसा यथार्थ|照片级写实|Fotorrealista|Photoréaliste|واقعي كالصور|フォトリアル|사진처럼 사실적|Fotorealistisch|Fotorrealista|Фотореализм|Fotorealistico|Fotogerçekçi|Fotorealistis|Chân thực như ảnh|สมจริงเหมือนภาพถ่าย|Fotorealistisch|Fotorealistyczny|Fotorealistisk|Parang totoong litrato",
    "s_anime": "Anime|एनिमे|एनीमे|动漫|Anime|Animé|أنمي|アニメ|애니메이션|Anime|Anime|Аниме|Anime|Anime|Anime|Anime|อนิเมะ|Anime|Anime|Anime|Anime",
    "s_digital": "Digital art|डिजिटल कला|डिजिटल आर्ट|数字艺术|Arte digital|Art numérique|فن رقمي|デジタルアート|디지털 아트|Digitale Kunst|Arte digital|Цифровое искусство|Arte digitale|Dijital sanat|Seni digital|Nghệ thuật số|ศิลปะดิจิทัล|Digitale kunst|Sztuka cyfrowa|Digital konst|Digital art",
    "s_3d": "3D render|3D रेन्डर|3D रेंडर|3D 渲染|Render 3D|Rendu 3D|تصيير ثلاثي الأبعاد|3Dレンダリング|3D 렌더|3D-Rendering|Render 3D|3D-рендер|Render 3D|3B render|Render 3D|Dựng hình 3D|เรนเดอร์ 3D|3D-render|Render 3D|3D-rendering|3D render",
    "s_oil": "Oil painting|तेलचित्र|तैलचित्र|油画|Óleo|Peinture à l'huile|رسم زيتي|油絵|유화|Ölgemälde|Pintura a óleo|Масляная живопись|Dipinto a olio|Yağlıboya|Lukisan cat minyak|Tranh sơn dầu|ภาพวาดสีน้ำมัน|Olieverfschilderij|Obraz olejny|Oljemålning|Oil painting",
    "s_sketch": "Pencil sketch|पेन्सिल स्केच|पेंसिल स्केच|铅笔素描|Boceto a lápiz|Croquis au crayon|رسم بالقلم الرصاص|鉛筆スケッチ|연필 스케치|Bleistiftskizze|Esboço a lápis|Карандашный набросок|Schizzo a matita|Kurşun kalem çizim|Sketsa pensil|Phác thảo bút chì|ภาพร่างดินสอ|Potloodschets|Szkic ołówkiem|Blyertsskiss|Sketch na lapis",
    "s_logo": "Logo / flat|लोगो / फ्ल्याट|लोगो / फ्लैट|标志 / 扁平|Logotipo / plano|Logo / plat|شعار / مسطح|ロゴ／フラット|로고 / 플랫|Logo / flach|Logotipo / plano|Логотип / плоский|Logo / piatto|Logo / düz|Logo / datar|Logo / phẳng|โลโก้ / แบน|Logo / vlak|Logo / płaskie|Logotyp / platt|Logo / flat",
}

IMG_UI = {}
for _k, _v in _IMGUI_RAW.items():
    _p = _v.split("|")
    if len(_p) == len(LANGS):
        IMG_UI[_k] = dict(zip(LANGS, _p))
    else:
        print("chat_extras: image ui", _k, "has", len(_p), "values, need", len(LANGS))
        IMG_UI[_k] = {"en": _p[0]}


def imgt(key, lang="en"):
    d = IMG_UI.get(key) or {}
    return d.get(lang) or d.get("en") or key


_ASP = {
    "1:1": ("⬛", "a_sq"),
    "16:9": ("🖥️", "a_wide"),
    "9:16": ("📱", "a_story"),
    "4:3": ("🖼️", "a_land"),
    "3:4": ("🧍", "a_port"),
}
_ART = {
    "auto": ("✨", "s_auto"),
    "photo": ("📷", "s_photo"),
    "anime": ("🎌", "s_anime"),
    "digital": ("🎨", "s_digital"),
    "3d": ("🧊", "s_3d"),
    "oil": ("🖌️", "s_oil"),
    "sketch": ("✏️", "s_sketch"),
    "logo": ("🔷", "s_logo"),
}


def aspect_label(k, lang="en"):
    ic, key = _ASP.get(k, ("", ""))
    if not key:
        return str(k)
    return f"{ic} {imgt(key, lang)} ({k})"


def art_label(k, lang="en"):
    ic, key = _ART.get(k, ("", ""))
    if not key:
        return str(k)
    return f"{ic} {imgt(key, lang)}"


def image_error(raw, lang="en"):
    """Purano image_error lai override garcha (21 bhasha)."""
    s = str(raw)
    low = s.lower()
    if "| cloudflare:" in low:
        tail = s[low.index("| cloudflare:") + 13 :].strip()[:200]
        hint = (" " + imgt("cf_limit", lang)) if "429" in tail else ""
        return imgt("cf_fail", lang) + " " + tail + hint
    if "limit: 0" in low and (
        "429" in s or "resource_exhausted" in low or "quota" in low
    ):
        return imgt("free_plan", lang)
    return friendly_error(s, lang)
