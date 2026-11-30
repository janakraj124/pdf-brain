# sticky_header.py — Sticky Header with Live Clock (Scroll गर्दा पनि माथि नै)
import streamlit as st
import streamlit.components.v1 as components
from datetime import datetime
from zoneinfo import ZoneInfo
import nepali_datetime


def to_nepali_digits(value):
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


# ============================================================
# 🌐 21 भाषाको Language Data
# ============================================================
LANG_DATA = {
    "ne": {
        "greeting": "नमस्ते",
        "speak": "🎤 बोल्नुहोस् वा लेख्नुहोस्",
        "days": [
            "आइतबार",
            "सोमबार",
            "मंगलबार",
            "बुधबार",
            "बिहीबार",
            "शुक्रबार",
            "शनिबार",
        ],
        "months": [
            "वैशाख",
            "जेठ",
            "असार",
            "साउन",
            "भदौ",
            "असोज",
            "कात्तिक",
            "मंसिर",
            "पुस",
            "माघ",
            "फागुन",
            "चैत",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "bs",
        "rtl": False,
    },
    "en": {
        "greeting": "Hello",
        "speak": "🎤 Speak or type",
        "days": [
            "Sunday",
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
        ],
        "months": [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "hi": {
        "greeting": "नमस्ते",
        "speak": "🎤 बोलें या लिखें",
        "days": [
            "रविवार",
            "सोमवार",
            "मंगलवार",
            "बुधवार",
            "गुरुवार",
            "शुक्रवार",
            "शनिवार",
        ],
        "months": [
            "जनवरी",
            "फरवरी",
            "मार्च",
            "अप्रैल",
            "मई",
            "जून",
            "जुलाई",
            "अगस्त",
            "सितम्बर",
            "अक्टूबर",
            "नवम्बर",
            "दिसम्बर",
        ],
        "am": "पूर्वाह्न",
        "pm": "अपराह्न",
        "date_format": "ad",
        "rtl": False,
    },
    "zh": {
        "greeting": "你好",
        "speak": "🎤 说话或输入",
        "days": ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"],
        "months": [
            "一月",
            "二月",
            "三月",
            "四月",
            "五月",
            "六月",
            "七月",
            "八月",
            "九月",
            "十月",
            "十一月",
            "十二月",
        ],
        "am": "上午",
        "pm": "下午",
        "date_format": "ad",
        "rtl": False,
    },
    "es": {
        "greeting": "Hola",
        "speak": "🎤 Habla o escribe",
        "days": [
            "Domingo",
            "Lunes",
            "Martes",
            "Miércoles",
            "Jueves",
            "Viernes",
            "Sábado",
        ],
        "months": [
            "Enero",
            "Febrero",
            "Marzo",
            "Abril",
            "Mayo",
            "Junio",
            "Julio",
            "Agosto",
            "Septiembre",
            "Octubre",
            "Noviembre",
            "Diciembre",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "fr": {
        "greeting": "Bonjour",
        "speak": "🎤 Parlez ou tapez",
        "days": [
            "Dimanche",
            "Lundi",
            "Mardi",
            "Mercredi",
            "Jeudi",
            "Vendredi",
            "Samedi",
        ],
        "months": [
            "Janvier",
            "Février",
            "Mars",
            "Avril",
            "Mai",
            "Juin",
            "Juillet",
            "Août",
            "Septembre",
            "Octobre",
            "Novembre",
            "Décembre",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "ar": {
        "greeting": "مرحبا",
        "speak": "🎤 تحدث أو اكتب",
        "days": [
            "الأحد",
            "الاثنين",
            "الثلاثاء",
            "الأربعاء",
            "الخميس",
            "الجمعة",
            "السبت",
        ],
        "months": [
            "يناير",
            "فبراير",
            "مارس",
            "أبريل",
            "مايو",
            "يونيو",
            "يوليو",
            "أغسطس",
            "سبتمبر",
            "أكتوبر",
            "نوفمبر",
            "ديسمبر",
        ],
        "am": "ص",
        "pm": "م",
        "date_format": "ad",
        "rtl": True,
    },
    "ja": {
        "greeting": "こんにちは",
        "speak": "🎤 話すか入力してください",
        "days": ["日曜日", "月曜日", "火曜日", "水曜日", "木曜日", "金曜日", "土曜日"],
        "months": [
            "1月",
            "2月",
            "3月",
            "4月",
            "5月",
            "6月",
            "7月",
            "8月",
            "9月",
            "10月",
            "11月",
            "12月",
        ],
        "am": "午前",
        "pm": "午後",
        "date_format": "ad",
        "rtl": False,
    },
    "ko": {
        "greeting": "안녕하세요",
        "speak": "🎤 말하거나 입력하세요",
        "days": ["일요일", "월요일", "화요일", "수요일", "목요일", "금요일", "토요일"],
        "months": [
            "1월",
            "2월",
            "3월",
            "4월",
            "5월",
            "6월",
            "7월",
            "8월",
            "9월",
            "10월",
            "11월",
            "12월",
        ],
        "am": "오전",
        "pm": "오후",
        "date_format": "ad",
        "rtl": False,
    },
    "de": {
        "greeting": "Hallo",
        "speak": "🎤 Sprich oder tippe",
        "days": [
            "Sonntag",
            "Montag",
            "Dienstag",
            "Mittwoch",
            "Donnerstag",
            "Freitag",
            "Samstag",
        ],
        "months": [
            "Januar",
            "Februar",
            "März",
            "April",
            "Mai",
            "Juni",
            "Juli",
            "August",
            "September",
            "Oktober",
            "November",
            "Dezember",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "pt": {
        "greeting": "Olá",
        "speak": "🎤 Fale ou digite",
        "days": ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"],
        "months": [
            "Janeiro",
            "Fevereiro",
            "Março",
            "Abril",
            "Maio",
            "Junho",
            "Julho",
            "Agosto",
            "Setembro",
            "Outubro",
            "Novembro",
            "Dezembro",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "ru": {
        "greeting": "Привет",
        "speak": "🎤 Говорите или печатайте",
        "days": [
            "Воскресенье",
            "Понедельник",
            "Вторник",
            "Среда",
            "Четверг",
            "Пятница",
            "Суббота",
        ],
        "months": [
            "Январь",
            "Февраль",
            "Март",
            "Апрель",
            "Май",
            "Июнь",
            "Июль",
            "Август",
            "Сентябрь",
            "Октябрь",
            "Ноябрь",
            "Декабрь",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "it": {
        "greeting": "Ciao",
        "speak": "🎤 Parla o scrivi",
        "days": [
            "Domenica",
            "Lunedì",
            "Martedì",
            "Mercoledì",
            "Giovedì",
            "Venerdì",
            "Sabato",
        ],
        "months": [
            "Gennaio",
            "Febbraio",
            "Marzo",
            "Aprile",
            "Maggio",
            "Giugno",
            "Luglio",
            "Agosto",
            "Settembre",
            "Ottobre",
            "Novembre",
            "Dicembre",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "tr": {
        "greeting": "Merhaba",
        "speak": "🎤 Konuş veya yaz",
        "days": [
            "Pazar",
            "Pazartesi",
            "Salı",
            "Çarşamba",
            "Perşembe",
            "Cuma",
            "Cumartesi",
        ],
        "months": [
            "Ocak",
            "Şubat",
            "Mart",
            "Nisan",
            "Mayıs",
            "Haziran",
            "Temmuz",
            "Ağustos",
            "Eylül",
            "Ekim",
            "Kasım",
            "Aralık",
        ],
        "am": "ÖÖ",
        "pm": "ÖS",
        "date_format": "ad",
        "rtl": False,
    },
    "id": {
        "greeting": "Halo",
        "speak": "🎤 Bicara atau ketik",
        "days": ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"],
        "months": [
            "Januari",
            "Februari",
            "Maret",
            "April",
            "Mei",
            "Juni",
            "Juli",
            "Agustus",
            "September",
            "Oktober",
            "November",
            "Desember",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "vi": {
        "greeting": "Xin chào",
        "speak": "🎤 Nói hoặc gõ",
        "days": [
            "Chủ nhật",
            "Thứ hai",
            "Thứ ba",
            "Thứ tư",
            "Thứ năm",
            "Thứ sáu",
            "Thứ bảy",
        ],
        "months": [
            "Tháng 1",
            "Tháng 2",
            "Tháng 3",
            "Tháng 4",
            "Tháng 5",
            "Tháng 6",
            "Tháng 7",
            "Tháng 8",
            "Tháng 9",
            "Tháng 10",
            "Tháng 11",
            "Tháng 12",
        ],
        "am": "SA",
        "pm": "CH",
        "date_format": "ad",
        "rtl": False,
    },
    "th": {
        "greeting": "สวัสดี",
        "speak": "🎤 พูดหรือพิมพ์",
        "days": [
            "วันอาทิตย์",
            "วันจันทร์",
            "วันอังคาร",
            "วันพุธ",
            "วันพฤหัสบดี",
            "วันศุกร์",
            "วันเสาร์",
        ],
        "months": [
            "มกราคม",
            "กุมภาพันธ์",
            "มีนาคม",
            "เมษายน",
            "พฤษภาคม",
            "มิถุนายน",
            "กรกฎาคม",
            "สิงหาคม",
            "กันยายน",
            "ตุลาคม",
            "พฤศจิกายน",
            "ธันวาคม",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "nl": {
        "greeting": "Hallo",
        "speak": "🎤 Spreek of typ",
        "days": [
            "Zondag",
            "Maandag",
            "Dinsdag",
            "Woensdag",
            "Donderdag",
            "Vrijdag",
            "Zaterdag",
        ],
        "months": [
            "Januari",
            "Februari",
            "Maart",
            "April",
            "Mei",
            "Juni",
            "Juli",
            "Augustus",
            "September",
            "Oktober",
            "November",
            "December",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "pl": {
        "greeting": "Cześć",
        "speak": "🎤 Mów lub pisz",
        "days": [
            "Niedziela",
            "Poniedziałek",
            "Wtorek",
            "Środa",
            "Czwartek",
            "Piątek",
            "Sobota",
        ],
        "months": [
            "Styczeń",
            "Luty",
            "Marzec",
            "Kwiecień",
            "Maj",
            "Czerwiec",
            "Lipiec",
            "Sierpień",
            "Wrzesień",
            "Październik",
            "Listopad",
            "Grudzień",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "sv": {
        "greeting": "Hej",
        "speak": "🎤 Tala eller skriv",
        "days": ["Söndag", "Måndag", "Tisdag", "Onsdag", "Torsdag", "Fredag", "Lördag"],
        "months": [
            "Januari",
            "Februari",
            "Mars",
            "April",
            "Maj",
            "Juni",
            "Juli",
            "Augusti",
            "September",
            "Oktober",
            "November",
            "December",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
    "tl": {
        "greeting": "Kumusta",
        "speak": "🎤 Magsalita o mag-type",
        "days": [
            "Linggo",
            "Lunes",
            "Martes",
            "Miyerkules",
            "Huwebes",
            "Biyernes",
            "Sabado",
        ],
        "months": [
            "Enero",
            "Pebrero",
            "Marso",
            "Abril",
            "Mayo",
            "Hunyo",
            "Hulyo",
            "Agosto",
            "Setyembre",
            "Oktubre",
            "Nobyembre",
            "Disyembre",
        ],
        "am": "AM",
        "pm": "PM",
        "date_format": "ad",
        "rtl": False,
    },
}


def render_sticky_header(username, lang="ne"):
    data = LANG_DATA.get(lang, LANG_DATA["ne"])
    is_rtl = data.get("rtl", False)
    direction = "rtl" if is_rtl else "ltr"

    now_np = datetime.now(ZoneInfo("Asia/Kathmandu"))

    nepali_date_text = ""
    if data["date_format"] == "bs":
        try:
            bs_date = nepali_datetime.date.from_datetime_date(now_np.date())
            nepali_days = [
                "आइतबार",
                "सोमबार",
                "मंगलबार",
                "बुधबार",
                "बिहीबार",
                "शुक्रबार",
                "शनिबार",
            ]
            ad_weekday = now_np.weekday()
            nepali_idx = (ad_weekday + 1) % 7
            day_name = nepali_days[nepali_idx]
            nepali_date_text = (
                f"वि.सं. {to_nepali_digits(bs_date.year)} "
                f"{data['months'][bs_date.month - 1]} "
                f"{to_nepali_digits(bs_date.day)}, "
                f"{day_name}"
            )
        except Exception as e:
            print(f"[BS DATE ERROR] {e}")
            nepali_date_text = "मिति उपलब्ध छैन"

    # ✅ CSS — fixed header + main content padding
    st.markdown(
        f"""
    <style>
        /* ============================================================ */
        /* 📌 FIXED HEADER — Scroll गर्दा पनि माथि नै                  */
        /* ============================================================ */
        .pdfbrain-fixed-header {{
            position: fixed !important;
            top: 0 !important;
            left: 0 !important;
            right: 0 !important;
            z-index: 99999 !important;
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: linear-gradient(135deg, rgba(255,255,255,0.98), rgba(248,249,250,0.98));
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            padding: 10px 20px;
            border-bottom: 2px solid rgba(102,126,234,0.2);
            box-shadow: 0 4px 24px rgba(102,126,234,0.15);
            direction: {direction};
        }}

        /* ✅ Main content मा padding — header ले ढाक्दैन */
        .main .block-container {{
            padding-top: 90px !important;
        }}

        /* ✅ Sticky tabs — header को तल */
        .stTabs [data-baseweb="tab-list"] {{
            position: sticky !important;
            top: 90px !important;
            z-index: 998 !important;
            background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%) !important;
            padding: 8px 12px !important;
            border-radius: 12px !important;
            box-shadow: 0 4px 12px rgba(0,0,0,0.08) !important;
            border-left: 4px solid #667eea !important;
            margin-bottom: 15px !important;
        }}

        .pdfbrain-fixed-header .left-section {{
            display: flex;
            flex-direction: column;
            gap: 2px;
        }}

        .pdfbrain-fixed-header .app-title {{
            font-size: 1.4rem;
            font-weight: 800;
            background: linear-gradient(90deg, #667eea 0%, #a78bfa 50%, #764ba2 100%);
            background-size: 200% auto;
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            animation: titleShine 4s linear infinite;
        }}

        @keyframes titleShine {{
            0%   {{ background-position: 0% 50%; }}
            100% {{ background-position: 200% 50%; }}
        }}

        .pdfbrain-fixed-header .greeting {{
            font-size: 0.85rem;
            color: #666;
            display: flex;
            align-items: center;
            gap: 6px;
        }}

        .pdfbrain-fixed-header .greeting b {{
            color: #667eea;
            font-weight: 700;
        }}

        .pdfbrain-fixed-header .pulse-dot {{
            display: inline-block;
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #31a24c;
            animation: pulseDot 1.8s infinite;
        }}

        @keyframes pulseDot {{
            0%, 100% {{ box-shadow: 0 0 0 0 rgba(49,162,76,0.7); }}
            70%      {{ box-shadow: 0 0 0 8px rgba(49,162,76,0); }}
        }}

        .pdfbrain-fixed-header .datetime-box {{
            display: flex;
            align-items: center;
            gap: 8px;
            background: linear-gradient(135deg, #667eea, #764ba2);
            background-size: 200% auto;
            animation: gradientShift 6s linear infinite;
            color: white;
            padding: 8px 16px;
            border-radius: 12px;
            font-size: 0.85rem;
            font-weight: 600;
            box-shadow: 0 4px 16px rgba(102,126,234,0.4);
        }}

        @keyframes gradientShift {{
            0%   {{ background-position: 0% 50%; }}
            100% {{ background-position: 200% 50%; }}
        }}

        .pdfbrain-fixed-header .clock-icon {{
            font-size: 1.2rem;
            animation: floatClock 3s ease-in-out infinite;
        }}

        @keyframes floatClock {{
            0%, 100% {{ transform: translateY(0); }}
            50%      {{ transform: translateY(-3px); }}
        }}

        .pdfbrain-fixed-header .time-text {{
            font-family: 'Courier New', monospace;
            letter-spacing: 0.5px;
            font-weight: 700;
            font-size: 0.9rem;
        }}

        .pdfbrain-fixed-header .date-text {{
            font-size: 0.75rem;
            opacity: 0.92;
            margin-top: 2px;
        }}

        .pdfbrain-fixed-header .datetime-content {{
            display: flex;
            flex-direction: column;
            line-height: 1.2;
        }}

        @media (max-width: 600px) {{
            .pdfbrain-fixed-header {{
                padding: 8px 12px;
            }}
            .pdfbrain-fixed-header .app-title {{ font-size: 1.1rem; }}
            .pdfbrain-fixed-header .datetime-box {{ padding: 6px 10px; font-size: 0.75rem; }}
            .main .block-container {{ padding-top: 80px !important; }}
        }}
    </style>
    """,
        unsafe_allow_html=True,
    )

    # ✅ Header HTML — fixed position
    time_str = now_np.strftime("%I:%M:%S %p")

    st.markdown(
        f"""
    <div class="pdfbrain-fixed-header">
        <div class="left-section">
            <div class="app-title">🧠 PDF Brain</div>
            <div class="greeting">
                <span class="pulse-dot"></span>
                {data['greeting']} <b>{username}</b>! {data['speak']}
            </div>
        </div>
        <div class="datetime-box">
            <span class="clock-icon">⏰</span>
            <div class="datetime-content">
                <div class="time-text" id="live-time">{time_str}</div>
                <div class="date-text" id="live-date">{nepali_date_text if nepali_date_text else now_np.strftime('%A, %B %d, %Y')}</div>
            </div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    # ✅ Live clock — JavaScript parent page मा inject
    components.html(
        f"""
    <script>
        const lang = "{lang}";
        const days = {data['days']};
        const months = {data['months']};
        const amLabel = "{data['am']}";
        const pmLabel = "{data['pm']}";
        const dateFormat = "{data['date_format']}";
        const nepaliDateText = "{nepali_date_text}";

        function toNepali(n, pad=2) {{
            const nep = "०१२३४५६७८९";
            let s = String(n).padStart(pad, '0');
            return s.split('').map(d => nep[parseInt(d)] || d).join('');
        }}

        function updateClock() {{
            const now = new Date();
            let hour = now.getHours();
            let minute = now.getMinutes();
            let second = now.getSeconds();
            let day = now.getDate();
            let month = now.getMonth();
            let year = now.getFullYear();
            let dayName = days[now.getDay()];
            let monthName = months[month];

            const hour12 = hour % 12 || 12;
            const ampm = hour < 12 ? amLabel : pmLabel;

            let timeStr, dateStr;

            if (lang === "ne") {{
                timeStr = toNepali(hour12) + ":" + toNepali(minute) + ":" + toNepali(second) + " " + ampm;
                dateStr = nepaliDateText;
            }} else if (lang === "hi") {{
                timeStr = String(hour12).padStart(2, '0') + ":" + String(minute).padStart(2, '0') + ":" + String(second).padStart(2, '0') + " " + ampm;
                dateStr = dayName + ", " + day + " " + monthName + " " + year;
            }} else {{
                timeStr = String(hour12).padStart(2, '0') + ":" + String(minute).padStart(2, '0') + ":" + String(second).padStart(2, '0') + " " + ampm;
                dateStr = dayName + ", " + monthName + " " + day + ", " + year;
            }}

            try {{
                const parentDoc = window.parent.document;
                const timeEl = parentDoc.getElementById("live-time");
                const dateEl = parentDoc.getElementById("live-date");
                if (timeEl) timeEl.textContent = timeStr;
                if (dateEl) dateEl.textContent = dateStr;
            }} catch (e) {{}}
        }}

        updateClock();
        setInterval(updateClock, 1000);
    </script>
    """,
        height=0,
        width=0,
    )


def inject_sticky_tabs_css():
    st.markdown(
        """
    <style>
        /* Tab list sticky — header को तल */
        .stTabs [data-baseweb="tab-list"] {
            position: sticky !important;
            top: 90px !important;
            z-index: 998 !important;
            background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%) !important;
            padding: 8px 12px !important;
            border-radius: 12px !important;
            box-shadow: 0 4px 12px rgba(0,0,0,0.08) !important;
            border-left: 4px solid #667eea !important;
            margin-bottom: 15px !important;
        }

        .stTabs [data-baseweb="tab"] {
            font-weight: 600 !important;
            border-radius: 8px !important;
            padding: 8px 16px !important;
            transition: all 0.3s ease !important;
        }

        .stTabs [data-baseweb="tab"]:hover {
            background: rgba(102, 126, 234, 0.1) !important;
        }

        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
            color: white !important;
        }

        [data-testid="stChatInput"] {
            position: sticky !important;
            bottom: 0 !important;
            z-index: 997 !important;
            background: white !important;
            padding: 10px 0 !important;
            border-top: 2px solid #f0f0f0 !important;
        }

        .main .block-container {
            padding-top: 90px !important;
        }
    </style>
    """,
        unsafe_allow_html=True,
    )


def inject_sticky_tabs_css():
    """Tabs + Chat Input sticky CSS"""
    st.markdown(
        """
    <style>
        /* === Sticky Tabs === */
        .stTabs [data-baseweb="tab-list"] {
            position: sticky !important;
            top: 90px !important;
            z-index: 998 !important;
            background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%) !important;
            padding: 8px 12px !important;
            border-radius: 12px !important;
            box-shadow: 0 4px 12px rgba(0,0,0,0.08) !important;
            border-left: 4px solid #667eea !important;
            margin-bottom: 15px !important;
        }

        .stTabs [data-baseweb="tab"] {
            font-weight: 600 !important;
            border-radius: 8px !important;
            padding: 8px 16px !important;
            transition: all 0.3s ease !important;
        }

        .stTabs [data-baseweb="tab"]:hover {
            background: rgba(102, 126, 234, 0.1) !important;
        }

        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
            color: white !important;
        }

        /* === Sticky Chat Input (Bottom) === */
        [data-testid="stChatInput"] {
            position: sticky !important;
            bottom: 0 !important;
            z-index: 997 !important;
            background: white !important;
            padding: 10px 0 !important;
            border-top: 2px solid #f0f0f0 !important;
        }

        /* === Main scroll offset === */
        .main .block-container {
            padding-top: 20px !important;
        }
    </style>
    """,
        unsafe_allow_html=True,
    )
