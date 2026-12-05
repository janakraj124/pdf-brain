# chat_tab.py — Powerful Chat Tab v6 (21 languages + styled sidebar)
# Gemini + streaming + history + PDF mode (page citations) + attachments + voice
# + web search + pin + folders + shared memory + long-chat summary + edit + stop
# + DIRECT IMAGE GENERATION
# NEW in v6:
#   * Image-generation panel + download button translated in 21 languages
#   * 🔊 Listen button on every AI answer (browser text-to-speech, 21 languages)
#   * 📎 Files & previews panel in the sidebar (images, PDF first page, text)
#   * 📚 Prompt template library (8 built-in + your own saved templates)
# NEW in v5:
#   * 21-language UI (self-contained dictionary, no dependency on other files)
#   * Powerful gradient sidebar buttons (new chat, chat list, pin, chips, stop)
#   * Smart follow-up question buttons after every answer
#   * 👍 / 👎 feedback + 📋 copy on every AI answer
#   * Role / persona (Assistant, Coder, Teacher, Writer, Analyst)
#   * Follow-up aware PDF search (query rewrite) + page-number citations
#   * Backup (download all chats as JSON)

import os
import re
import json
import uuid
import html
import shutil
from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from google import genai
from google.genai import types

from translations import TRANSLATIONS
from chat_ui_langs import L, _esc, _W

_st = st
import image_gen
import time
import chat_extras as X

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "").strip()
TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Kore").strip() or "Kore"
TRIGGER = 30  # yo bhanda dherai message bhayepachi purano sarangsh banaune
KEEP = 14  # sarangsh pachi pani yati message pura rakhne
FILE_MSGS = 3  # antim yati message ko file model lai pathaune
MAX_FILE_BYTES = 18 * 1024 * 1024
MAX_FACTS = 60
FILE_TYPES = ["pdf", "png", "jpg", "jpeg", "webp", "txt", "md"]
PAGE_OFFSET = 0  # PDF metadata ko page 0 bata suru huncha bhane yaha 1 garnu hos

SECRET_RE = re.compile(
    r"(AIza[0-9A-Za-z_\-]{10,}|sk-[A-Za-z0-9_\-]{10,}|gsk_[A-Za-z0-9]{10,}|password\s*[:=])",
    re.I,
)

LANG_NAMES = {
    "en": "English",
    "ne": "Nepali",
    "hi": "Hindi",
    "zh": "Chinese",
    "es": "Spanish",
    "fr": "French",
    "ar": "Arabic",
    "ja": "Japanese",
    "ko": "Korean",
    "de": "German",
    "pt": "Portuguese",
    "ru": "Russian",
    "it": "Italian",
    "tr": "Turkish",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "th": "Thai",
    "nl": "Dutch",
    "pl": "Polish",
    "sv": "Swedish",
    "tl": "Filipino",
}

# ───────────────────────── 21-language UI dictionary ─────────────────────────
# Order: en ne hi zh es fr ar ja ko de pt ru it tr id vi th nl pl sv tl
_LANGS = list(LANG_NAMES.keys())

_UI_RAW = {
    "new_chat": "New chat|नयाँ च्याट|नई चैट|新对话|Nuevo chat|Nouveau chat|محادثة جديدة|新しいチャット|새 채팅|Neuer Chat|Novo chat|Новый чат|Nuova chat|Yeni sohbet|Obrolan baru|Cuộc trò chuyện mới|แชทใหม่|Nieuwe chat|Nowy czat|Ny chatt|Bagong chat",
    "welcome": "How can I help you today?|आज म तपाईंलाई कसरी मद्दत गर्न सक्छु?|आज मैं आपकी कैसे मदद कर सकता हूँ?|今天我能帮你什么?|¿Cómo puedo ayudarte hoy?|Comment puis-je vous aider aujourd'hui ?|كيف يمكنني مساعدتك اليوم؟|今日はどのようにお手伝いできますか?|오늘 무엇을 도와드릴까요?|Wie kann ich dir heute helfen?|Como posso ajudar você hoje?|Чем я могу помочь сегодня?|Come posso aiutarti oggi?|Bugün sana nasıl yardımcı olabilirim?|Apa yang bisa saya bantu hari ini?|Hôm nay tôi có thể giúp gì cho bạn?|วันนี้ให้ช่วยอะไรดี?|Waarmee kan ik je vandaag helpen?|Jak mogę Ci dziś pomóc?|Hur kan jag hjälpa dig idag?|Paano kita matutulungan ngayon?",
    "hint": "Ask anything, attach a file, speak, or draw with /image.|जे पनि सोध्नुहोस्, फाइल जोड्नुहोस्, बोल्नुहोस्, वा /image ले चित्र बनाउनुहोस्।|कुछ भी पूछें, फ़ाइल जोड़ें, बोलें, या /image से चित्र बनाएं।|随便提问、上传文件、语音输入,或用 /image 作图。|Pregunta lo que quieras, adjunta un archivo, habla o dibuja con /image.|Posez une question, joignez un fichier, parlez ou dessinez avec /image.|اسأل أي شيء، أرفق ملفًا، تحدث، أو ارسم باستخدام /image.|何でも質問、ファイル添付、音声入力、/image で画像生成ができます。|무엇이든 질문하고, 파일을 첨부하고, 말하거나 /image로 그림을 그려 보세요.|Frag alles, hänge eine Datei an, sprich oder zeichne mit /image.|Pergunte qualquer coisa, anexe um arquivo, fale ou desenhe com /image.|Спросите что угодно, прикрепите файл, говорите или рисуйте через /image.|Chiedi qualsiasi cosa, allega un file, parla o disegna con /image.|Her şeyi sor, dosya ekle, konuş veya /image ile çiz.|Tanyakan apa saja, lampirkan file, bicara, atau gambar dengan /image.|Hỏi bất cứ điều gì, đính kèm tệp, nói hoặc vẽ bằng /image.|ถามอะไรก็ได้ แนบไฟล์ พูด หรือวาดภาพด้วย /image|Vraag alles, voeg een bestand toe, spreek of teken met /image.|Zapytaj o cokolwiek, dołącz plik, mów lub rysuj za pomocą /image.|Fråga vad som helst, bifoga en fil, prata eller rita med /image.|Magtanong ng kahit ano, mag-attach ng file, magsalita, o gumuhit gamit ang /image.",
    "messages": "messages|सन्देशहरू|संदेश|条消息|mensajes|messages|رسائل|件のメッセージ|개 메시지|Nachrichten|mensagens|сообщений|messaggi|mesaj|pesan|tin nhắn|ข้อความ|berichten|wiadomości|meddelanden|mga mensahe",
    "no_chat": "No chats yet.|कुनै च्याट छैन।|अभी कोई चैट नहीं।|暂无对话。|Aún no hay chats.|Aucun chat pour l'instant.|لا توجد محادثات بعد.|チャットはまだありません。|아직 채팅이 없습니다.|Noch keine Chats.|Nenhum chat ainda.|Чатов пока нет.|Nessuna chat ancora.|Henüz sohbet yok.|Belum ada obrolan.|Chưa có cuộc trò chuyện.|ยังไม่มีแชท|Nog geen chats.|Brak czatów.|Inga chattar än.|Wala pang chat.",
    "mode": "Mode|मोड|मोड|模式|Modo|Mode|الوضع|モード|모드|Modus|Modo|Режим|Modalità|Mod|Mode|Chế độ|โหมด|Modus|Tryb|Läge|Mode",
    "style": "Style|शैली|शैली|风格|Estilo|Style|الأسلوب|スタイル|스타일|Stil|Estilo|Стиль|Stile|Stil|Gaya|Phong cách|สไตล์|Stijl|Styl|Stil|Estilo",
    "persona": "Role|भूमिका|भूमिका|角色|Rol|Rôle|الدور|役割|역할|Rolle|Papel|Роль|Ruolo|Rol|Peran|Vai trò|บทบาท|Rol|Rola|Roll|Papel",
    "web": "Web search|वेब खोज|वेब खोज|联网搜索|Búsqueda web|Recherche web|بحث الويب|ウェブ検索|웹 검색|Websuche|Pesquisa na web|Поиск в интернете|Ricerca web|Web araması|Pencarian web|Tìm kiếm web|ค้นหาเว็บ|Zoeken op het web|Wyszukiwanie w sieci|Webbsökning|Paghahanap sa web",
    "memory": "Memory|मेमोरी|मेमोरी|记忆|Memoria|Mémoire|الذاكرة|メモリ|메모리|Gedächtnis|Memória|Память|Memoria|Hafıza|Memori|Bộ nhớ|ความจำ|Geheugen|Pamięć|Minne|Memorya",
    "all_chats": "All chats|सबै च्याट|सभी चैट|全部对话|Todos los chats|Tous les chats|كل المحادثات|すべてのチャット|모든 채팅|Alle Chats|Todos os chats|Все чаты|Tutte le chat|Tüm sohbetler|Semua obrolan|Tất cả cuộc trò chuyện|แชททั้งหมด|Alle chats|Wszystkie czaty|Alla chattar|Lahat ng chat",
    "pinned": "Pinned|पिन गरिएको|पिन किया हुआ|已置顶|Fijados|Épinglés|المثبتة|ピン留め|고정됨|Angeheftet|Fixados|Закреплённые|Fissati|Sabitlenenler|Disematkan|Đã ghim|ปักหมุด|Vastgemaakt|Przypięte|Fästa|Naka-pin",
    "search": "Search chats...|च्याट खोज्नुहोस्...|चैट खोजें...|搜索对话...|Buscar chats...|Rechercher des chats...|ابحث في المحادثات...|チャットを検索...|채팅 검색...|Chats durchsuchen...|Pesquisar chats...|Поиск чатов...|Cerca chat...|Sohbetlerde ara...|Cari obrolan...|Tìm cuộc trò chuyện...|ค้นหาแชท...|Chats zoeken...|Szukaj czatów...|Sök chattar...|Maghanap ng chat...",
    "regen": "Regenerate|फेरि बनाउनुहोस्|फिर से बनाएं|重新生成|Regenerar|Régénérer|إعادة التوليد|再生成|다시 생성|Neu generieren|Regenerar|Сгенерировать заново|Rigenera|Yeniden oluştur|Buat ulang|Tạo lại|สร้างใหม่|Opnieuw genereren|Wygeneruj ponownie|Generera igen|Buuin muli",
    "retry": "Retry|फेरि प्रयास|पुनः प्रयास|重试|Reintentar|Réessayer|إعادة المحاولة|再試行|다시 시도|Erneut versuchen|Tentar novamente|Повторить|Riprova|Tekrar dene|Coba lagi|Thử lại|ลองอีกครั้ง|Opnieuw proberen|Spróbuj ponownie|Försök igen|Subukan muli",
    "export": "Export|निर्यात|निर्यात|导出|Exportar|Exporter|تصدير|エクスポート|내보내기|Exportieren|Exportar|Экспорт|Esporta|Dışa aktar|Ekspor|Xuất|ส่งออก|Exporteren|Eksportuj|Exportera|I-export",
    "clear": "Clear|खाली गर्नुहोस्|साफ़ करें|清空|Borrar|Effacer|مسح|クリア|지우기|Leeren|Limpar|Очистить|Cancella|Temizle|Hapus|Xóa|ล้าง|Wissen|Wyczyść|Rensa|Burahin",
    "options": "Options|विकल्प|विकल्प|选项|Opciones|Options|الخيارات|オプション|옵션|Optionen|Opções|Параметры|Opzioni|Seçenekler|Opsi|Tùy chọn|ตัวเลือก|Opties|Opcje|Alternativ|Mga opsyon",
    "stop": "Stop|रोक्नुहोस्|रोकें|停止|Detener|Arrêter|إيقاف|停止|중지|Stopp|Parar|Стоп|Ferma|Durdur|Berhenti|Dừng|หยุด|Stoppen|Zatrzymaj|Stoppa|Itigil",
    "followups": "You may also ask|तपाईं यो पनि सोध्न सक्नुहुन्छ|आप यह भी पूछ सकते हैं|你还可以问|También puedes preguntar|Vous pouvez aussi demander|يمكنك أيضًا أن تسأل|こちらも質問できます|이것도 물어보세요|Du kannst auch fragen|Você também pode perguntar|Вы также можете спросить|Puoi anche chiedere|Şunları da sorabilirsin|Kamu juga bisa bertanya|Bạn cũng có thể hỏi|คุณอาจถามต่อได้|Je kunt ook vragen|Możesz też zapytać|Du kan också fråga|Maaari ka ring magtanong",
    "copy": "Copy|कपी|कॉपी|复制|Copiar|Copier|نسخ|コピー|복사|Kopieren|Copiar|Копировать|Copia|Kopyala|Salin|Sao chép|คัดลอก|Kopiëren|Kopiuj|Kopiera|Kopyahin",
    "smart": "Smart (AI + PDF)|स्मार्ट (AI + PDF)|स्मार्ट (AI + PDF)|智能 (AI + PDF)|Inteligente (IA + PDF)|Intelligent (IA + PDF)|ذكي (AI + PDF)|スマート (AI + PDF)|스마트 (AI + PDF)|Smart (KI + PDF)|Inteligente (IA + PDF)|Умный (ИИ + PDF)|Smart (IA + PDF)|Akıllı (YZ + PDF)|Cerdas (AI + PDF)|Thông minh (AI + PDF)|อัจฉริยะ (AI + PDF)|Slim (AI + PDF)|Inteligentny (AI + PDF)|Smart (AI + PDF)|Matalino (AI + PDF)",
    "general": "General AI|सामान्य AI|सामान्य AI|通用 AI|IA general|IA générale|ذكاء اصطناعي عام|汎用 AI|일반 AI|Allgemeine KI|IA geral|Обычный ИИ|IA generale|Genel YZ|AI umum|AI tổng quát|AI ทั่วไป|Algemene AI|Ogólne AI|Allmän AI|Pangkalahatang AI",
    "pdf_only": "PDF only|PDF मात्र|केवल PDF|仅 PDF|Solo PDF|PDF uniquement|PDF فقط|PDFのみ|PDF만|Nur PDF|Somente PDF|Только PDF|Solo PDF|Yalnızca PDF|Hanya PDF|Chỉ PDF|เฉพาะ PDF|Alleen PDF|Tylko PDF|Endast PDF|PDF lang",
    "normal": "Normal|सामान्य|सामान्य|标准|Normal|Normal|عادي|標準|보통|Normal|Normal|Обычный|Normale|Normal|Normal|Bình thường|ปกติ|Normaal|Normalny|Normal|Normal",
    "short": "Short|छोटो|संक्षिप्त|简短|Corto|Court|مختصر|短め|짧게|Kurz|Curto|Кратко|Breve|Kısa|Singkat|Ngắn gọn|สั้น|Kort|Krótko|Kort|Maikli",
    "detailed": "Detailed|विस्तृत|विस्तृत|详细|Detallado|Détaillé|مفصّل|詳細|자세히|Ausführlich|Detalhado|Подробно|Dettagliato|Ayrıntılı|Rinci|Chi tiết|ละเอียด|Uitgebreid|Szczegółowo|Detaljerad|Detalyado",
    "p_assistant": "Assistant|सहायक|सहायक|助手|Asistente|Assistant|مساعد|アシスタント|어시스턴트|Assistent|Assistente|Ассистент|Assistente|Asistan|Asisten|Trợ lý|ผู้ช่วย|Assistent|Asystent|Assistent|Katulong",
    "p_coder": "Coder|कोडर|कोडर|程序员|Programador|Développeur|مبرمج|コーダー|코더|Programmierer|Programador|Программист|Programmatore|Kodlayıcı|Programmer|Lập trình viên|โปรแกรมเมอร์|Programmeur|Programista|Programmerare|Programmer",
    "p_teacher": "Teacher|शिक्षक|शिक्षक|老师|Profesor|Enseignant|معلم|先生|선생님|Lehrer|Professor|Учитель|Insegnante|Öğretmen|Guru|Giáo viên|ครู|Leraar|Nauczyciel|Lärare|Guro",
    "p_writer": "Writer|लेखक|लेखक|写手|Escritor|Rédacteur|كاتب|ライター|작가|Autor|Escritor|Писатель|Scrittore|Yazar|Penulis|Nhà văn|นักเขียน|Schrijver|Pisarz|Skribent|Manunulat",
    "p_analyst": "Analyst|विश्लेषक|विश्लेषक|分析师|Analista|Analyste|محلل|アナリスト|분석가|Analyst|Analista|Аналитик|Analista|Analist|Analis|Nhà phân tích|นักวิเคราะห์|Analist|Analityk|Analytiker|Analyst",
    "followup_toggle": "Suggest follow-up questions|अर्को प्रश्न सुझाव|अगले प्रश्न सुझाएं|推荐后续问题|Sugerir preguntas|Suggérer des questions|اقتراح أسئلة متابعة|関連質問を提案|후속 질문 제안|Folgefragen vorschlagen|Sugerir perguntas|Предлагать вопросы|Suggerisci domande|Takip sorusu öner|Sarankan pertanyaan lanjutan|Gợi ý câu hỏi tiếp|แนะนำคำถามต่อ|Vervolgvragen voorstellen|Sugeruj pytania|Föreslå följdfrågor|Magmungkahi ng tanong",
    "input_ph": "Message... (attach, speak, /image to draw)|सन्देश... (फाइल, आवाज, /image चित्र)|संदेश... (फ़ाइल, आवाज़, /image चित्र)|输入消息…(文件、语音、/image 作图)|Mensaje... (archivo, voz, /image dibujar)|Message... (fichier, voix, /image dessiner)|رسالة... (ملف، صوت، /image للرسم)|メッセージ…(ファイル・音声・/image で画像)|메시지... (파일, 음성, /image 그림)|Nachricht... (Datei, Sprache, /image zeichnen)|Mensagem... (arquivo, voz, /image desenhar)|Сообщение... (файл, голос, /image рисунок)|Messaggio... (file, voce, /image disegna)|Mesaj... (dosya, ses, /image çiz)|Pesan... (file, suara, /image gambar)|Tin nhắn... (tệp, giọng nói, /image vẽ)|ข้อความ... (ไฟล์ เสียง /image วาดภาพ)|Bericht... (bestand, spraak, /image tekenen)|Wiadomość... (plik, głos, /image rysuj)|Meddelande... (fil, röst, /image rita)|Mensahe... (file, boses, /image gumuhit)",
    "image_gen": "Image generation|तस्बिर निर्माण|छवि निर्माण|图像生成|Generación de imágenes|Génération d'images|إنشاء الصور|画像生成|이미지 생성|Bilderzeugung|Geração de imagens|Генерация изображений|Generazione immagini|Görsel oluşturma|Pembuatan gambar|Tạo hình ảnh|สร้างภาพ|Afbeeldingen maken|Generowanie obrazów|Bildgenerering|Paggawa ng larawan",
    "sources": "Sources|स्रोतहरू|स्रोत|来源|Fuentes|Sources|المصادر|出典|출처|Quellen|Fontes|Источники|Fonti|Kaynaklar|Sumber|Nguồn|แหล่งที่มา|Bronnen|Źródła|Källor|Mga pinagmulan",
    "img_mode": "Image mode (every message → image)|तस्बिर मोड (हरेक सन्देश → तस्बिर)|छवि मोड (हर संदेश → छवि)|图像模式（每条消息 → 图像）|Modo imagen (cada mensaje → imagen)|Mode image (chaque message → image)|وضع الصور (كل رسالة → صورة)|画像モード（すべてのメッセージ → 画像）|이미지 모드 (모든 메시지 → 이미지)|Bildmodus (jede Nachricht → Bild)|Modo imagem (cada mensagem → imagem)|Режим изображений (каждое сообщение → картинка)|Modalità immagine (ogni messaggio → immagine)|Görsel modu (her mesaj → görsel)|Mode gambar (setiap pesan → gambar)|Chế độ hình ảnh (mỗi tin nhắn → hình ảnh)|โหมดภาพ (ทุกข้อความ → ภาพ)|Afbeeldingsmodus (elk bericht → afbeelding)|Tryb obrazów (każda wiadomość → obraz)|Bildläge (varje meddelande → bild)|Image mode (bawat mensahe → larawan)",
    "aspect": "Aspect ratio|आकार अनुपात|आस्पेक्ट अनुपात|宽高比|Relación de aspecto|Format|نسبة العرض إلى الارتفاع|アスペクト比|화면 비율|Seitenverhältnis|Proporção|Соотношение сторон|Proporzioni|En boy oranı|Rasio aspek|Tỷ lệ khung hình|อัตราส่วนภาพ|Beeldverhouding|Proporcje|Bildformat|Aspect ratio",
    "art_style": "Art style|कला शैली|कला शैली|艺术风格|Estilo artístico|Style artistique|النمط الفني|アートスタイル|아트 스타일|Kunststil|Estilo artístico|Художественный стиль|Stile artistico|Sanat stili|Gaya seni|Phong cách nghệ thuật|สไตล์ศิลปะ|Kunststijl|Styl artystyczny|Konststil|Istilo ng sining",
    "how_many": "How many images|कतिवटा तस्बिर|कितनी छवियाँ|图片数量|Cuántas imágenes|Nombre d'images|عدد الصور|画像の枚数|이미지 개수|Anzahl der Bilder|Quantas imagens|Сколько изображений|Quante immagini|Kaç görsel|Jumlah gambar|Số lượng ảnh|จำนวนภาพ|Aantal afbeeldingen|Liczba obrazów|Antal bilder|Ilang larawan",
    "auto_improve": "Auto-improve my prompt|मेरो प्रम्प्ट आफैं सुधार्नुहोस्|मेरा प्रॉम्प्ट अपने आप बेहतर करें|自动优化我的提示词|Mejorar mi prompt automáticamente|Améliorer mon prompt automatiquement|تحسين وصفي تلقائيًا|プロンプトを自動で改善|프롬프트 자동 개선|Meinen Prompt automatisch verbessern|Melhorar meu prompt automaticamente|Автоулучшение моего запроса|Migliora automaticamente il mio prompt|İstemimi otomatik iyileştir|Perbaiki prompt saya otomatis|Tự động cải thiện prompt của tôi|ปรับปรุงพรอมต์ให้อัตโนมัติ|Mijn prompt automatisch verbeteren|Automatycznie ulepsz mój prompt|Förbättra min prompt automatiskt|Awtomatikong pagandahin ang prompt ko",
    "img_tip": "Tip: type /image and describe the picture · attach a photo to edit it.|सुझाव: /image लेखेर चित्र वर्णन गर्नुहोस् · सम्पादन गर्न फोटो जोड्नुहोस्।|सुझाव: /image लिखकर चित्र का वर्णन करें · संपादित करने के लिए फ़ोटो जोड़ें।|提示：输入 /image 并描述画面 · 附上照片即可编辑。|Consejo: escribe /image y describe la imagen · adjunta una foto para editarla.|Astuce : tapez /image et décrivez l'image · joignez une photo pour la modifier.|نصيحة: اكتب /image ثم صف الصورة · أرفق صورة لتعديلها.|ヒント：/image と入力して画像を説明 · 写真を添付すると編集できます。|팁: /image 를 입력하고 그림을 설명하세요 · 사진을 첨부하면 편집할 수 있습니다.|Tipp: /image eingeben und das Bild beschreiben · Foto anhängen zum Bearbeiten.|Dica: digite /image e descreva a imagem · anexe uma foto para editá-la.|Совет: введите /image и опишите картинку · прикрепите фото, чтобы изменить его.|Suggerimento: scrivi /image e descrivi l'immagine · allega una foto per modificarla.|İpucu: /image yazıp resmi tarif et · düzenlemek için fotoğraf ekle.|Tips: ketik /image lalu jelaskan gambarnya · lampirkan foto untuk mengeditnya.|Mẹo: gõ /image và mô tả bức ảnh · đính kèm ảnh để chỉnh sửa.|เคล็ดลับ: พิมพ์ /image แล้วอธิบายภาพ · แนบรูปเพื่อแก้ไข|Tip: typ /image en beschrijf de afbeelding · voeg een foto toe om te bewerken.|Wskazówka: wpisz /image i opisz obraz · załącz zdjęcie, aby je edytować.|Tips: skriv /image och beskriv bilden · bifoga ett foto för att redigera det.|Tip: i-type ang /image at ilarawan ang larawan · mag-attach ng litrato para i-edit.",
    "download": "Download|डाउनलोड|डाउनलोड|下载|Descargar|Télécharger|تنزيل|ダウンロード|다운로드|Herunterladen|Baixar|Скачать|Scarica|İndir|Unduh|Tải xuống|ดาวน์โหลด|Downloaden|Pobierz|Ladda ner|I-download",
    "listen": "Listen|सुन्नुहोस्|सुनें|朗读|Escuchar|Écouter|استمع|読み上げ|듣기|Anhören|Ouvir|Прослушать|Ascolta|Dinle|Dengarkan|Nghe|ฟัง|Beluisteren|Odsłuchaj|Lyssna|Pakinggan",
    "templates": "Prompt templates|प्रम्प्ट टेम्प्लेट|प्रॉम्प्ट टेम्पलेट|提示词模板|Plantillas de prompts|Modèles de prompts|قوالب الأوامر|プロンプトテンプレート|프롬프트 템플릿|Prompt-Vorlagen|Modelos de prompt|Шаблоны запросов|Modelli di prompt|İstem şablonları|Templat prompt|Mẫu prompt|เทมเพลตพรอมต์|Promptsjablonen|Szablony promptów|Promptmallar|Mga template ng prompt",
    "tpl_use": "Use template|टेम्प्लेट प्रयोग गर्नुहोस्|टेम्पलेट इस्तेमाल करें|使用模板|Usar plantilla|Utiliser le modèle|استخدم القالب|テンプレートを使う|템플릿 사용|Vorlage verwenden|Usar modelo|Использовать шаблон|Usa modello|Şablonu kullan|Gunakan templat|Dùng mẫu|ใช้เทมเพลต|Sjabloon gebruiken|Użyj szablonu|Använd mall|Gamitin ang template",
    "tpl_edit": "Edit the [brackets], then press the button.|[ब्रयाकेट] भित्र आफ्नो विवरण लेख्नुहोस्, अनि बटन थिच्नुहोस्।|[ब्रैकेट] में अपना विवरण भरें, फिर बटन दबाएँ।|先修改 [方括号] 里的内容，再点按钮。|Edita lo que hay entre [corchetes] y pulsa el botón.|Modifiez les [crochets], puis appuyez sur le bouton.|عدّل ما بين [الأقواس] ثم اضغط الزر.|[かっこ] の中を書き換えてからボタンを押してください。|[대괄호] 안의 내용을 고친 뒤 버튼을 누르세요.|Passe die [Klammern] an und drücke dann den Button.|Edite o que está entre [colchetes] e clique no botão.|Измените текст в [скобках] и нажмите кнопку.|Modifica ciò che è tra [parentesi] e premi il pulsante.|[Köşeli parantezleri] düzenle, sonra düğmeye bas.|Ubah isi [tanda kurung], lalu tekan tombol.|Sửa nội dung trong [ngoặc vuông], rồi nhấn nút.|แก้ข้อความใน [วงเล็บเหลี่ยม] แล้วกดปุ่ม|Pas de [haakjes] aan en druk op de knop.|Zmień tekst w [nawiasach] i naciśnij przycisk.|Ändra texten i [hakparenteserna] och tryck på knappen.|Baguhin ang nasa [bracket], pagkatapos pindutin ang button.",
    "files_title": "Files & previews|फाइल र पूर्वावलोकन|फ़ाइलें और पूर्वावलोकन|文件与预览|Archivos y vistas previas|Fichiers et aperçus|الملفات والمعاينات|ファイルとプレビュー|파일 및 미리보기|Dateien & Vorschau|Arquivos e prévias|Файлы и превью|File e anteprime|Dosyalar ve önizleme|File & pratinjau|Tệp & xem trước|ไฟล์และตัวอย่าง|Bestanden & voorbeeld|Pliki i podgląd|Filer & förhandsvisning|Mga file at preview",
    "no_files": "No files in this chat yet.|यो च्याटमा अहिलेसम्म कुनै फाइल छैन।|इस चैट में अभी कोई फ़ाइल नहीं।|此对话中还没有文件。|Aún no hay archivos en este chat.|Aucun fichier dans ce chat pour l'instant.|لا توجد ملفات في هذه المحادثة بعد.|このチャットにはまだファイルがありません。|이 채팅에는 아직 파일이 없습니다.|In diesem Chat sind noch keine Dateien.|Ainda não há arquivos neste chat.|В этом чате пока нет файлов.|Nessun file in questa chat.|Bu sohbette henüz dosya yok.|Belum ada file di obrolan ini.|Chưa có tệp nào trong cuộc trò chuyện này.|ยังไม่มีไฟล์ในแชทนี้|Nog geen bestanden in deze chat.|W tym czacie nie ma jeszcze plików.|Inga filer i den här chatten än.|Wala pang file sa chat na ito.",
    "t_email": "Write an email|इमेल लेख्नुहोस्|ईमेल लिखें|写邮件|Escribir un correo|Rédiger un e-mail|كتابة بريد إلكتروني|メールを書く|이메일 쓰기|E-Mail schreiben|Escrever um e-mail|Написать письмо|Scrivi un'email|E-posta yaz|Tulis email|Viết email|เขียนอีเมล|E-mail schrijven|Napisz e-mail|Skriv ett mejl|Sumulat ng email",
    "t_review": "Code review|कोड समीक्षा|कोड समीक्षा|代码审查|Revisión de código|Revue de code|مراجعة الكود|コードレビュー|코드 리뷰|Code-Review|Revisão de código|Ревью кода|Revisione del codice|Kod incelemesi|Tinjauan kode|Review code|รีวิวโค้ด|Codereview|Przegląd kodu|Kodgranskning|Pagsusuri ng code",
    "t_summary": "Summarize text|पाठको सारांश|पाठ का सारांश|总结文本|Resumir un texto|Résumer un texte|تلخيص نص|文章を要約|텍스트 요약|Text zusammenfassen|Resumir um texto|Кратко пересказать текст|Riassumi un testo|Metni özetle|Ringkas teks|Tóm tắt văn bản|สรุปข้อความ|Tekst samenvatten|Streść tekst|Sammanfatta text|Ibuod ang teksto",
    "t_translate": "Translate|अनुवाद गर्नुहोस्|अनुवाद करें|翻译|Traducir|Traduire|ترجمة|翻訳|번역|Übersetzen|Traduzir|Перевести|Traduci|Çevir|Terjemahkan|Dịch|แปล|Vertalen|Przetłumacz|Översätt|Isalin",
    "t_explain": "Explain simply|सजिलो गरी बुझाउनुहोस्|आसान भाषा में समझाएँ|通俗讲解|Explicar fácilmente|Expliquer simplement|اشرح ببساطة|やさしく説明|쉽게 설명|Einfach erklären|Explicar de forma simples|Объяснить просто|Spiega in modo semplice|Basitçe açıkla|Jelaskan dengan sederhana|Giải thích đơn giản|อธิบายแบบง่าย|Eenvoudig uitleggen|Wyjaśnij prosto|Förklara enkelt|Ipaliwanag nang simple",
    "t_blog": "Blog post|ब्लग पोस्ट|ब्लॉग पोस्ट|博客文章|Artículo de blog|Article de blog|مقال مدونة|ブログ記事|블로그 글|Blogbeitrag|Post de blog|Статья для блога|Post per il blog|Blog yazısı|Artikel blog|Bài blog|บทความบล็อก|Blogpost|Wpis na bloga|Blogginlägg|Blog post",
    "t_meeting": "Meeting minutes|बैठकको माइन्युट|बैठक का कार्यवृत्त|会议纪要|Acta de reunión|Compte rendu de réunion|محضر اجتماع|議事録|회의록|Besprechungsprotokoll|Ata de reunião|Протокол встречи|Verbale di riunione|Toplantı tutanağı|Notulen rapat|Biên bản cuộc họp|บันทึกการประชุม|Notulen|Notatka ze spotkania|Mötesprotokoll|Minuto ng pulong",
    "t_bugfix": "Fix a bug|बग ठीक गर्नुहोस्|बग ठीक करें|修复 Bug|Corregir un error|Corriger un bug|إصلاح خطأ برمجي|バグ修正|버그 수정|Fehler beheben|Corrigir um bug|Исправить баг|Correggi un bug|Hata düzelt|Perbaiki bug|Sửa lỗi|แก้บั๊ก|Bug oplossen|Napraw błąd|Fixa en bugg|Ayusin ang bug",
}

UI = {}
for _k, _v in _UI_RAW.items():
    _parts = _v.split("|")
    if len(_parts) == len(_LANGS):
        UI[_k] = dict(zip(_LANGS, _parts))
    else:  # safety: kunai line ko count milena bhane English matra
        UI[_k] = {"en": _parts[0]}

_ALIAS = {"chat_welcome": "welcome", "chat_hint": "hint"}

MODE_ICONS = {
    "smart": ("🧠", "smart"),
    "general": ("🌐", "general"),
    "pdf": ("📄", "pdf_only"),
}
STYLE_ICONS = {
    "normal": ("⚖️", "normal"),
    "short": ("⚡", "short"),
    "detailed": ("📚", "detailed"),
}
STYLE_PROMPTS = {
    "normal": "Give a clear, well-structured answer.",
    "short": "Be very concise: at most a few sentences or bullets.",
    "detailed": "Be thorough: explain step by step, give examples and complete code.",
}
PERSONA_ICONS = {
    "assistant": "🤖",
    "coder": "💻",
    "teacher": "🎓",
    "writer": "✍️",
    "analyst": "📈",
}
PERSONA_PROMPTS = {
    "assistant": "",
    "coder": "Act as a senior software engineer: give correct, production-quality code, mention edge cases and how to run it.",
    "teacher": "Act as a patient teacher: explain simply with analogies and small examples, then check understanding with one short question.",
    "writer": "Act as a skilled writer and editor: produce polished, natural, engaging text and offer a tighter alternative when useful.",
    "analyst": "Act as a business/data analyst: be structured, quantify where possible, state assumptions, and finish with clear recommendations.",
}

SUGGESTIONS = [
    ("💡", "Give me 5 powerful app ideas with Python"),
    ("🐍", "Write a Python Flask login system with code"),
    ("📝", "Summarize my uploaded documents"),
    ("🌍", "Explain AI like I'm 10 years old"),
    ("🎨", "/image a snowy Himalayan village at sunrise, cinematic"),
    ("🖼️", "/image a friendly robot teaching kids in Kathmandu"),
]

TTS_LANGS = {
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
}

# Prompt template library (label key = "t_" + key, translated in 21 languages)
TEMPLATES = {
    "email": (
        "✉️",
        "Write a professional email.\nTo: [person]\nPurpose: [what I want]\nTone: polite and clear\nKey points: [point 1, point 2]",
    ),
    "review": (
        "🧐",
        "Review this code. Find bugs, security risks and performance problems, then give an improved version with a short explanation of each change.\n\n```\n[paste code here]\n```",
    ),
    "summary": (
        "📝",
        "Summarize the text below in 5 bullet points, then add a one-line conclusion.\n\n[paste text here]",
    ),
    "translate": (
        "🌍",
        "Translate the text below into [target language]. Keep the meaning and a natural tone.\n\n[paste text here]",
    ),
    "explain": (
        "🎓",
        "Explain [topic] step by step with a simple example, as if I am a complete beginner.",
    ),
    "blog": (
        "📰",
        "Write a blog post about [topic] for [audience]. Include a catchy title, an introduction, 4 sections with headings, and a conclusion.",
    ),
    "meeting": (
        "📋",
        "Turn my rough notes into clean meeting minutes: attendees, decisions, and action items (owner + deadline).\n\n[paste notes here]",
    ),
    "bugfix": (
        "🐞",
        "I get this error: [error message]\n\nMy code:\n```\n[paste code here]\n```\n\nExplain the cause and give the fixed code.",
    ),
}

# 🌟 Modern Glassmorphism, animated cards & powerful buttons
CSS = """
<style>
@keyframes messageSlide {
    from { opacity: 0; transform: translateY(12px) scale(0.99); }
    to { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes pulseRed {
    0%, 100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.55); }
    50% { box-shadow: 0 0 0 10px rgba(239, 68, 68, 0); }
}
@keyframes gradShift {
    0% { background-position: 0% 50%; }
    100% { background-position: 100% 50%; }
}

.dc-hero {
    display: flex; align-items: center; gap: 16px; padding: 18px 22px;
    background: linear-gradient(135deg, #6366f1 0%, #4f46e5 50%, #4338ca 100%);
    color: #fff; border-radius: 20px; margin-bottom: 16px;
    box-shadow: 0 10px 25px -5px rgba(99, 102, 241, 0.4);
    border: 1px solid rgba(255, 255, 255, 0.15);
}
.dc-hero .ic {
    font-size: 2.2em; background: rgba(255, 255, 255, 0.15);
    padding: 8px 12px; border-radius: 14px; backdrop-filter: blur(8px);
}
.dc-hero .tt { font-weight: 700; font-size: 1.2em; letter-spacing: -0.01em; line-height: 1.3; }
.dc-hero .sub { font-size: 0.8em; opacity: 0.9; margin-top: 6px; display: flex; flex-wrap: wrap; gap: 6px; }
.dc-badge {
    display: inline-flex; align-items: center; padding: 3px 10px; border-radius: 20px;
    background: rgba(255, 255, 255, 0.2); font-size: 0.72em; font-weight: 500;
    backdrop-filter: blur(4px); border: 1px solid rgba(255, 255, 255, 0.1);
}
.dc-empty { text-align: center; padding: 14px 12px 6px 12px; animation: messageSlide 0.4s ease-out; }
.dc-empty h2 { color: #818cf8; font-weight: 700; margin-bottom: 4px; font-size: 1.15em; }
.dc-empty p { color: #94a3b8; font-size: 0.85em; margin: 0 0 4px 0; }
.dc-stat {
    display: flex; gap: 8px; font-size: 0.78em; color: #94a3b8;
    padding: 6px 10px; border-radius: 10px; background: rgba(255,255,255,0.04);
    margin: 4px 0 8px 0;
}
div[data-testid="stChatMessage"] {
    border-radius: 18px !important; padding: 12px 16px !important; margin-bottom: 12px !important;
    border: 1px solid rgba(255, 255, 255, 0.06) !important;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15) !important;
    animation: messageSlide 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.15); border-radius: 10px; }
::-webkit-scrollbar-thumb:hover { background: rgba(255, 255, 255, 0.3); }

/* ═════════ POWERFUL SIDEBAR BUTTONS ═════════ */
.st-key-dc_new button {
    background: linear-gradient(120deg, #6366f1, #8b5cf6, #ec4899, #6366f1) !important;
    background-size: 300% 300% !important;
    color: #fff !important; border: 0 !important; font-weight: 700 !important;
    letter-spacing: 0.01em; border-radius: 14px !important; padding: 0.7rem 1rem !important;
    box-shadow: 0 10px 22px -8px rgba(139, 92, 246, 0.65) !important;
    transition: transform .18s ease, box-shadow .18s ease !important;
    animation: gradShift 6s linear infinite alternate;
}
.st-key-dc_new button:hover {
    transform: translateY(-2px) scale(1.01);
    box-shadow: 0 14px 28px -8px rgba(236, 72, 153, 0.6) !important;
}
.st-key-dc_new button:active { transform: translateY(0) scale(0.98); }

[class*="st-key-dc_pick_"] button {
    justify-content: flex-start !important; text-align: left !important;
    border-radius: 12px !important; border: 1px solid rgba(255, 255, 255, 0.08) !important;
    background: rgba(255, 255, 255, 0.03) !important;
    transition: all .18s ease !important;
}
[class*="st-key-dc_pick_"] button:hover {
    background: rgba(99, 102, 241, 0.16) !important; border-color: #6366f1 !important;
    transform: translateX(4px);
}
[class*="st-key-dc_pick_"] button[kind="primary"],
[class*="st-key-dc_pick_"] button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(90deg, rgba(99, 102, 241, 0.5), rgba(139, 92, 246, 0.2)) !important;
    border: 1px solid #818cf8 !important; border-left: 4px solid #a5b4fc !important;
    font-weight: 600 !important; color: #fff !important;
}

[class*="st-key-dc_pin_"] button, [class*="st-key-dc_memdel_"] button {
    border-radius: 50% !important; aspect-ratio: 1 / 1; padding: 0 !important;
    background: rgba(255, 255, 255, 0.04) !important; border: 1px solid rgba(255, 255, 255, 0.08) !important;
    transition: transform .18s ease, background .18s ease !important;
}
[class*="st-key-dc_pin_"] button:hover { transform: rotate(-12deg) scale(1.15); background: rgba(250, 204, 21, 0.2) !important; }
[class*="st-key-dc_memdel_"] button:hover { transform: scale(1.15); background: rgba(239, 68, 68, 0.25) !important; }

[data-testid="stPopover"] button { border-radius: 12px !important; transition: all .18s ease !important; }
[data-testid="stPopover"] button:hover { border-color: #ef4444 !important; background: rgba(239, 68, 68, 0.12) !important; }

[class*="st-key-dc_fu_"] button {
    border-radius: 999px !important; border: 1px dashed #6366f1 !important;
    background: rgba(99, 102, 241, 0.08) !important; text-align: left !important;
    transition: all .18s ease !important;
}
[class*="st-key-dc_fu_"] button:hover { background: rgba(99, 102, 241, 0.25) !important; transform: translateX(4px); border-style: solid !important; }

[class*="st-key-dc_sug_"] button {
    border-radius: 16px !important; padding: 0.9rem 1rem !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important; background: rgba(255, 255, 255, 0.04) !important;
    transition: all .2s ease !important;
}
[class*="st-key-dc_sug_"] button:hover { transform: translateY(-3px); border-color: #818cf8 !important; box-shadow: 0 10px 20px -10px rgba(99, 102, 241, 0.6) !important; }

[class*="st-key-dc_fb_"] button { border-radius: 10px !important; padding: 0.15rem 0.5rem !important; min-height: 2rem !important; }
[class*="st-key-dc_fb_"] button:hover { transform: scale(1.12); }

.st-key-dc_stop button {
    background: linear-gradient(135deg, #ef4444, #dc2626) !important; border: 0 !important;
    color: #fff !important; font-weight: 700 !important; border-radius: 14px !important;
    animation: pulseRed 1.6s infinite;
}
.st-key-dc_regen button, .st-key-dc_retry button, .st-key-dc_export button {
    border-radius: 999px !important; font-weight: 600 !important;
    transition: all .18s ease !important;
}
.st-key-dc_regen button:hover, .st-key-dc_retry button:hover, .st-key-dc_export button:hover {
    border-color: #818cf8 !important; transform: translateY(-1px);
}
.st-key-dc_backup button { border-radius: 12px !important; border: 1px dashed rgba(129, 140, 248, 0.6) !important; }
.st-key-dc_tpl_use button {
    background: linear-gradient(120deg, #10b981, #06b6d4) !important; color: #fff !important;
    border: 0 !important; font-weight: 700 !important; border-radius: 12px !important;
    transition: transform .18s ease, box-shadow .18s ease !important;
}
.st-key-dc_tpl_use button:hover { transform: translateY(-2px); box-shadow: 0 10px 20px -8px rgba(16, 185, 129, 0.6) !important; }
[class*="st-key-dc_pvdl_"] button { border-radius: 10px !important; font-size: 0.8rem !important; }
</style>
"""


# ───────────────────────── helpers ─────────────────────────
def tr(key, lang=None):
    """21-language label. Kunai key/language chhaina bhane English ma jaanchha."""
    if lang is None:
        lang = st.session_state.get("ui_lang", "en")
    d = UI.get(key)
    if d:
        return d.get(lang) or d["en"]
    return key


def t(key, lang=None):
    key = _ALIAS.get(key, key)
    if key in UI:
        return tr(key, lang)
    if lang is None:
        lang = st.session_state.get("ui_lang", "en")
    T = TRANSLATIONS.get(lang, TRANSLATIONS.get("en", {}))
    val = T.get(key)
    return val if val else L(key, lang)


def _safe(user):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", str(user))


def _path(user):
    return os.path.join("data", f"chats_{_safe(user)}.json")


def _mem_path(user):
    return os.path.join("data", f"chat_memory_{_safe(user)}.json")


def _files_dir(user, cid):
    return os.path.join("data", "files", _safe(user), cid)


def _load_json(p, default):
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def _save_json(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def _save(user, chats):
    _save_json(_path(user), chats)


def _now():
    return datetime.now().isoformat()


def _norm(chat):
    chat.setdefault("title", "")
    chat.setdefault("messages", [])
    chat.setdefault("created_at", _now())
    chat.setdefault("updated_at", chat["created_at"])
    chat.setdefault("pinned", False)
    chat.setdefault("folder", "")
    chat.setdefault("summary", "")
    chat.setdefault("sum_upto", 0)
    chat.setdefault("followups", [])
    return chat


def _new_chat(user, chats, folder=""):
    cid = uuid.uuid4().hex[:10]
    chats[cid] = _norm({"folder": folder})
    st.session_state.dc_active = cid
    _save(user, chats)


def _title(chat, lang):
    return chat["title"] or tr("new_chat", lang)


def _stamp(chat):
    return chat.get("updated_at") or chat.get("created_at") or ""


def _trim(chat, keep_n):
    del chat["messages"][keep_n:]
    chat["followups"] = []
    if chat.get("sum_upto", 0) >= keep_n:
        chat["summary"] = ""
        chat["sum_upto"] = 0


def _save_files(user, cid, atts):
    d = _files_dir(user, cid)
    os.makedirs(d, exist_ok=True)
    out = []
    for name, mime, data in atts:
        safe = re.sub(r"[^a-zA-Z0-9._-]", "_", name)[:60] or "file"
        p = os.path.join(d, f"{uuid.uuid4().hex[:8]}_{safe}")
        with open(p, "wb") as f:
            f.write(data)
        out.append({"name": name, "mime": mime, "path": p})
    return out


def _remember(user, text):
    text = " ".join(str(text).split())[:300]
    if not text:
        return "Empty."
    if SECRET_RE.search(text):
        return "⚠️ Looks like a key/password — not saved."
    facts = st.session_state.dc_facts
    if any(f["text"].lower() == text.lower() for f in facts):
        return "Already saved."
    if len(facts) >= MAX_FACTS:
        return "Memory full — delete some first."
    facts.append({"id": uuid.uuid4().hex[:8], "text": text, "created": _now()})
    _save_json(_mem_path(user), facts)
    return "🧠 Saved to memory."


@st.cache_resource
def _client():
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


# ───────────────────────── summary / contents ─────────────────────────
def _needs_summary(chat):
    return len(chat["messages"]) - chat.get("sum_upto", 0) > TRIGGER


def _summarize(prev, old):
    transcript = "\n".join(
        f"{'User' if m['role'] == 'user' else 'AI'}: {m['content'][:1500]}" for m in old
    )
    prompt = (
        "Summarize this conversation in at most 250 words. Keep facts, decisions, "
        "names, code/file names, user preferences and open tasks. Same language as "
        "the conversation.\n\n"
        f"Previous summary:\n{prev or '(none)'}\n\nNew messages:\n{transcript}"
    )
    try:
        r = _client().models.generate_content(model=MODEL, contents=prompt)
        return (r.text or "").strip()
    except Exception:
        return ""


def _maybe_summarize(chat):
    msgs = chat["messages"]
    cut = len(msgs) - KEEP
    while cut < len(msgs) and msgs[cut]["role"] != "user":
        cut += 1
    start = chat.get("sum_upto", 0)
    if cut >= len(msgs) or cut <= start:
        return
    new = _summarize(chat.get("summary", ""), msgs[start:cut])
    if new:
        chat["summary"] = new
        chat["sum_upto"] = cut


def _build_contents(chat):
    msgs = chat["messages"]
    window = msgs[chat.get("sum_upto", 0) :]
    with_files = [
        i for i, m in enumerate(window) if m.get("files") and m["role"] == "user"
    ][-FILE_MSGS:]
    budget = MAX_FILE_BYTES

    out = []
    for i, m in enumerate(window):
        role = "user" if m["role"] == "user" else "model"
        parts = [types.Part(text=m["content"])]
        for f in m.get("files") or []:
            if m["role"] != "user":
                parts.append(types.Part(text="(AI generated an image here)"))
                continue
            if i not in with_files:
                parts.append(types.Part(text=f"(earlier attachment: {f['name']})"))
                continue
            try:
                with open(f["path"], "rb") as fh:
                    data = fh.read()
            except Exception:
                parts.append(types.Part(text=f"(attachment missing: {f['name']})"))
                continue
            if len(data) > budget:
                parts.append(types.Part(text=f"(attachment too large: {f['name']})"))
                continue
            budget -= len(data)
            mime = f.get("mime") or "application/octet-stream"
            if mime.startswith("text/") or f["name"].lower().endswith((".txt", ".md")):
                txt = data.decode("utf-8", errors="ignore")[:30000]
                parts.append(types.Part(text=f"[File: {f['name']}]\n{txt}"))
            else:
                parts.append(types.Part.from_bytes(data=data, mime_type=mime))
        if out and out[-1].role == role:
            out[-1].parts.extend(parts)
        else:
            out.append(types.Content(role=role, parts=parts))
    return out


# ───────────────────────── PDF search (page citations + rewrite) ─────────────────────────
def _src_label(src, page):
    if page in (None, ""):
        return str(src)
    try:
        page = int(page) + PAGE_OFFSET
    except Exception:
        pass
    return f"{src} (p.{page})"


def _rewrite_query(chat):
    """Follow-up prashna ("tyo kati ho?") lai pura, swatantra prashna banaune."""
    msgs = chat["messages"]
    question = msgs[-1]["content"]
    if len(msgs) < 3 or len(question.split()) > 8 or len(question) > 160:
        return question
    hist = "\n".join(
        f"{'User' if m['role'] == 'user' else 'AI'}: {m['content'][:400]}"
        for m in msgs[-7:-1]
    )
    prompt = (
        "Rewrite the user's last question as ONE complete, standalone search query "
        "that makes sense without the conversation (resolve words like 'it', 'that', "
        "'tyo'). Keep the same language. Return ONLY the query.\n\n"
        f"Conversation:\n{hist}\n\nLast question: {question}"
    )
    try:
        r = _client().models.generate_content(model=MODEL, contents=prompt)
        q = (r.text or "").strip().splitlines()
        q = q[0].strip() if q else ""
        return q[:300] or question
    except Exception:
        return question


def _pdf_chunks(question, username):
    """Return list of (text, source, page)."""
    try:
        from user_vector_store import user_search
        from user_manager import get_user_stats

        stats = get_user_stats(username)
        if stats["pdf_count"] == 0:
            from vector_store import hybrid_search

            results = hybrid_search(question, n=10, top_n=6)
            return [(r["text"], r["source"], r.get("page")) for r in results]
        docs, metas = user_search(username, question, n=6)
        return [(d, m["source"], m.get("page")) for d, m in zip(docs, metas)]
    except Exception:
        return []


def _web_sources(chunk):
    found = []
    try:
        gm = chunk.candidates[0].grounding_metadata
        for g in gm.grounding_chunks or []:
            if g.web and g.web.uri:
                found.append((g.web.title or g.web.uri, g.web.uri))
    except Exception:
        pass
    return found


# ───────────────────────── follow-up suggestions ─────────────────────────
def _followups(chat, lang):
    msgs = chat["messages"][-4:]
    if not msgs or msgs[-1]["role"] != "assistant":
        return []
    transcript = "\n".join(
        f"{'User' if m['role'] == 'user' else 'AI'}: {m['content'][:800]}" for m in msgs
    )
    prompt = (
        "Based on this conversation, suggest exactly 3 short follow-up questions the "
        "user might ask next (each under 12 words). Write them in the same language "
        f"the user used (default {LANG_NAMES.get(lang, 'English')}). "
        "Return ONLY a JSON array of 3 strings.\n\n" + transcript
    )
    try:
        r = _client().models.generate_content(model=MODEL, contents=prompt)
        raw = (r.text or "").strip()
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
        arr = json.loads(raw)
        return [str(x).strip() for x in arr if str(x).strip()][:3]
    except Exception:
        return []


# ───────────────────────── main answer stream ─────────────────────────
def stream_answer(
    chat,
    username,
    lang="en",
    mode="smart",
    memory_ctx=None,
    web=False,
    style="normal",
    facts=None,
    persona="assistant",
):
    try:
        question = chat["messages"][-1]["content"]
        lang_name = LANG_NAMES.get(lang, "English")

        system = (
            "You are a smart, helpful, honest AI assistant, like DeepSeek or ChatGPT. "
            "Answer any question: coding, writing, analysis, ideas, math, daily life. "
            "Use clear Markdown: headings, bullet points, tables, and fenced code "
            "blocks with a language tag. For code requests, give complete working "
            "code with a short step-by-step explanation. "
            f"{STYLE_PROMPTS.get(style, STYLE_PROMPTS['normal'])} "
            f"{PERSONA_PROMPTS.get(persona, '')} "
            f"Reply in the same language the user writes in. If unclear, use {lang_name}. "
            "The user may attach files or voice messages; they appear in the conversation. "
            "Write only in the user's language and its normal script. Never insert "
            "characters from unrelated scripts into words. "
            "Never draw ASCII/text charts. If a chart is requested, give the data as a "
            "Markdown table plus a short Python (matplotlib or plotly) snippet, or suggest "
            "the Table + Chart tab. "
            "This app can also generate images: if the user wants a picture, tell them "
            "to type /image followed by a description (or turn on Image mode)."
        )

        if facts:
            fact_txt = "\n".join(f"- {f['text']}" for f in facts)[:2000]
            system += (
                "\n\nFacts the user chose to save (shared memory, apply when relevant):\n"
                + fact_txt
            )
        if memory_ctx:
            system += f"\n\nKnown info about the user:\n{str(memory_ctx)[:1500]}"
        if chat.get("summary"):
            system += (
                "\n\nSummary of the earlier part of this conversation "
                "(older messages are no longer shown):\n" + chat["summary"]
            )

        chunks = []
        if mode in ("smart", "pdf"):
            search_q = _rewrite_query(chat)
            chunks = _pdf_chunks(search_q, username)

        if mode == "pdf":
            if not chunks:
                yield "⚠️ No PDF uploaded, or information not found in your documents."
                return
            system += (
                "\n\nSTRICT MODE: Answer ONLY from the document excerpts below. "
                "If the answer is not there, say so honestly."
            )

        if chunks:
            ctx = "\n\n---\n\n".join(
                f"[Source: {_src_label(s, p)}]\n{d}" for d, s, p in chunks
            )
            if mode == "smart":
                system += (
                    "\n\nThe user has uploaded documents. Excerpts are below. "
                    "If they are relevant, use them and mention the source file name "
                    "and page. If they are NOT relevant, ignore them and answer from "
                    "your own knowledge. Never say 'not found in the document' for a "
                    "general question."
                )
            system += f"\n\n=== DOCUMENT EXCERPTS ===\n{ctx}"

        tools = [types.Tool(google_search=types.GoogleSearch())] if web else None
        config = types.GenerateContentConfig(
            system_instruction=system, temperature=0.4, tools=tools
        )

        web_found = []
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

        if mode == "pdf" and chunks:
            names = sorted({_src_label(s, p) for _, s, p in chunks})
            yield f"\n\n📚 **{tr('sources', lang)}:** " + " ".join(
                f"`{n}`" for n in names
            )

        if web_found:
            seen, lines = set(), []
            for title, uri in web_found:
                if uri not in seen:
                    seen.add(uri)
                    lines.append(f"- [{title}]({uri})")
            yield "\n\n🌐 **Web:**\n" + "\n".join(lines[:6])

    except Exception as e:
        yield "\u274c " + X.friendly_error(e, lang)


def stream_pdf_answer(question, username="user", target_lang="ne", extra_context=None):
    fake = _norm({"messages": [{"role": "user", "content": question}]})
    yield from stream_answer(fake, username, target_lang, "pdf", extra_context)


def _track(gen, cid, n):
    """Stop ko lagi aadha jawaf rakhne; display ma $ escape garne, saved text ma haina."""
    buf = ""
    for c in gen:
        in_code = buf.count("```") % 2 == 1
        buf += c
        st.session_state["dc_partial"] = {"cid": cid, "n": n, "text": buf}
        yield c if in_code else re.sub(r"(?<!\\)\$", r"\\$", c)


def _export_md(chat, lang):
    lines = [f"# {_title(chat, lang)}", ""]
    for m in chat["messages"]:
        who = "🧑 You" if m["role"] == "user" else "🤖 AI"
        lines += [f"**{who}:**", "", m["content"]]
        for f in m.get("files") or []:
            lines.append(f"📎 {f['name']}")
        lines += ["", "---", ""]
    return "\n".join(lines)


def _read_input(placeholder):
    kwargs = dict(key="dc_input", accept_file="multiple", file_type=FILE_TYPES)
    try:
        v = st.chat_input(placeholder, accept_audio=True, **kwargs)
    except TypeError:
        try:
            v = st.chat_input(placeholder, **kwargs)
        except TypeError:
            v = st.chat_input(placeholder, key="dc_input")

    if not v:
        return None, []
    if isinstance(v, str):
        return v.strip(), []

    text = (getattr(v, "text", "") or "").strip()
    files = getattr(v, "files", None) or []
    audio = getattr(v, "audio", None)

    atts = []
    for f in files:
        atts.append((f.name, f.type or "application/octet-stream", f.getvalue()))
    if audio is not None:
        atts.append(("voice.wav", "audio/wav", audio.getvalue()))
        if not text:
            text = "🎤 Voice message — listen and reply."
    if not text and atts:
        text = "Please analyze the attached file(s)."
    return text, atts


def _render_files(files, lang=None):
    for f in files or []:
        p = f.get("path", "")
        if not os.path.exists(p):
            st.caption(f"📎 {f['name']} (file removed)")
            continue
        mime = f.get("mime", "")
        if mime.startswith("image/"):
            st.image(p, width=320, caption=f["name"])
            with open(p, "rb") as fh:
                st.download_button(
                    f"⬇️ {tr('download', lang)}",
                    data=fh.read(),
                    file_name=f["name"],
                    mime=mime,
                    key=f"dl_{abs(hash(p))}",
                )
        elif mime.startswith("audio/"):
            st.audio(p)
        else:
            st.caption(f"📎 {f['name']}")


def _image_turn(username, chats, chat, cid, ss, lang):
    last = chat["messages"][-1]
    ip = image_gen.detect(last["content"], ss.get("dc_imgmode", False))
    if not ip:
        return False

    refs = [
        f for f in last.get("files") or [] if f.get("mime", "").startswith("image/")
    ]
    with st.chat_message("assistant"):
        with st.spinner(f"🎨 {tr('image_gen', lang)}..."):
            res = image_gen.generate(
                _client(),
                ip,
                aspect=ss.get("dc_aspect", "1:1"),
                art=ss.get("dc_art", "auto"),
                n=ss.get("dc_n", 1),
                enhance=ss.get("dc_enh", True),
                refs=refs,
                text_model=MODEL,
            )
        if res["error"]:
            st.error(X.image_error(res["error"], lang))
            with st.expander("\u2139\ufe0f"):
                st.code(str(res["error"])[:900], language=None)
            st.caption(f"⚠️ 🔁 {tr('retry', lang)}")
            return True

    atts = [
        (f"image_{k + 1}.png", mime, data)
        for k, (data, mime) in enumerate(res["images"])
    ]
    body = f"\U0001F3A8 **{len(atts)}** {X.imgt('made', lang)}\n\n*{X.imgt('prompt', lang)}:* {res['prompt']}"
    if res["note"]:
        body += f"\n\n{res['note']}"
    chat["messages"].append(
        {
            "role": "assistant",
            "content": body,
            "files": _save_files(username, cid, atts),
        }
    )
    chat["followups"] = []
    chat["updated_at"] = _now()
    _save(username, chats)
    st.rerun()
    return True


def _reset_chat_state():
    """Logout/login pachi chat tab clean: dc_* hataune (chat history file ma surakshit)."""
    for k in [k for k in st.session_state.keys() if str(k).startswith("dc_")]:
        try:
            del st.session_state[k]
        except Exception:
            pass


def _mode_label(k, lang):
    ic, key = MODE_ICONS[k]
    return f"{ic} {tr(key, lang)}"


def _style_label(k, lang):
    ic, key = STYLE_ICONS[k]
    return f"{ic} {tr(key, lang)}"


def _persona_label(k, lang):
    return f"{PERSONA_ICONS[k]} {tr('p_' + k, lang)}"


def _tpl_path(user):
    return os.path.join("data", f"chat_templates_{_safe(user)}.json")


def _plain_for_speech(text):
    """Markdown -> saaf bolne text (code, link, emoji hataune)."""
    s = re.sub(r"```.*?```", " ", str(text), flags=re.S)
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"(?m)^\s*[-*+]\s+", "", s)
    s = re.sub(r"[#*_>|~]", " ", s)
    s = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", s)
    return re.sub(r"\s+", " ", s).strip()


_TTS_TPL = r"""<!doctype html><html><head><meta charset="utf-8"></head>
<body style="margin:0;background:transparent;overflow:hidden">
<button id="b" title="__TIP__" style="cursor:pointer;font-size:16px;line-height:1;padding:5px 12px;border-radius:10px;border:1px solid rgba(128,128,128,.35);background:rgba(128,128,128,.12);color:inherit">🔊</button>
<script>
const TEXT = __TEXT__;
const LANG = __LANG__;
const b = document.getElementById('b');
if (!('speechSynthesis' in window)) { b.style.display = 'none'; }
let on = false;
function pickVoice() {
  const vs = speechSynthesis.getVoices();
  const want = LANG.toLowerCase();
  const pre = want.split('-')[0];
  let v = vs.find(x => x.lang.replace('_', '-').toLowerCase() === want)
       || vs.find(x => x.lang.toLowerCase().startsWith(pre));
  if (!v && pre === 'ne') v = vs.find(x => x.lang.toLowerCase().startsWith('hi'));
  return v;
}
function stopAll() { speechSynthesis.cancel(); on = false; b.textContent = '🔊'; }
function chunks() {
  const parts = []; let cur = '';
  (TEXT.match(/[^.!?।\n]+[.!?।]?/g) || [TEXT]).forEach(s => {
    if ((cur + s).length > 180) { if (cur) parts.push(cur); cur = s; } else { cur += s; }
  });
  if (cur) parts.push(cur);
  return parts;
}
b.onclick = function () {
  if (on) { stopAll(); return; }
  speechSynthesis.cancel();
  const v = pickVoice();
  const parts = chunks();
  parts.forEach((p, i) => {
    const u = new SpeechSynthesisUtterance(p);
    u.lang = v ? v.lang : LANG;
    if (v) u.voice = v;
    if (i === parts.length - 1) { u.onend = stopAll; }
    u.onerror = function () { if (i === 0) stopAll(); };
    speechSynthesis.speak(u);
  });
  on = true; b.textContent = '⏹';
};
</script></body></html>"""


def _tts_html(text, lang, tip="Listen"):
    """🔊 button (browser text-to-speech, kunai API key/kharch chhaina)."""
    speech = _plain_for_speech(text)[:4000]
    payload = json.dumps(speech, ensure_ascii=False).replace("</", "<\\/")
    code = json.dumps(TTS_LANGS.get(lang, "en-US"))
    return (
        _TTS_TPL.replace("__TEXT__", payload)
        .replace("__LANG__", code)
        .replace("__TIP__", html.escape(tip, quote=True))
    )


@st.cache_data(show_spinner=False)
def _pdf_first_page(path):
    """PDF ko pahilo page PNG ma (pip install pymupdf chahinchha, nabhaye None)."""
    try:
        import fitz  # PyMuPDF

        with fitz.open(path) as doc:
            if len(doc) == 0:
                return None
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(1.2, 1.2))
            return pix.tobytes("png")
    except Exception:
        return None


def _render_preview(f, key, lang):
    p = f.get("path", "")
    name = f.get("name", "file")
    mime = f.get("mime", "") or ""
    if not os.path.exists(p):
        st.caption(f"📎 {name} ✖")
        return
    st.caption(f"📎 {name}")
    low = name.lower()
    if mime.startswith("image/"):
        st.image(p, width=230)
    elif mime == "application/pdf" or low.endswith(".pdf"):
        img = _pdf_first_page(p)
        if img:
            st.image(img, width=230)
        else:
            st.caption("📄 PDF")
    elif mime.startswith("audio/"):
        st.audio(p)
    else:
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as fh:
                st.code(fh.read(400), language=None)
        except Exception:
            st.caption("📄")
    try:
        if os.path.getsize(p) <= 8 * 1024 * 1024:
            with open(p, "rb") as fh:
                st.download_button(
                    f"⬇️ {tr('download', lang)}",
                    data=fh.read(),
                    file_name=name,
                    mime=mime or "application/octet-stream",
                    key=f"dc_pvdl_{key}",
                    use_container_width=True,
                )
    except Exception:
        pass


# ───────────────────────── main UI ─────────────────────────
@st.cache_data(show_spinner=False, max_entries=16)
def _gtts(text, model, voice):
    return X.gemini_tts(_client(), model, text, voice)


def _store_audio(key, wav):
    d = st.session_state.setdefault("dc_audio", {})
    d[key] = wav
    while len(d) > 4:
        d.pop(next(iter(d)))


def render_chat_tab(username, lang="ne", memory_ctx=None):
    st = _W(_st, lang)
    ss = st.session_state
    # logout -> login pachi clean start
    if ss.get("dc_owner") and "dc_mode_radio" not in ss:
        _reset_chat_state()
    ss["ui_lang"] = lang  # 21 bhasha: chat tab ko lang sadhai current lang ma
    st.markdown(CSS, unsafe_allow_html=True)

    if ss.get("dc_owner") != username:
        ss.dc_owner = username
        ss.dc_chats = _load_json(_path(username), {})
        ss.dc_facts = _load_json(_mem_path(username), [])
        ss.dc_tpls = _load_json(_tpl_path(username), [])
        ss.dc_active = None
        ss.dc_start_clean = True
    chats = ss.dc_chats
    for c in chats.values():
        _norm(c)
    if ss.pop("dc_start_clean", False):
        empty = [k for k, c in chats.items() if not c["messages"]]
        if empty:
            ss.dc_active = max(empty, key=lambda k: _stamp(chats[k]))
        else:
            _new_chat(username, chats)

    part = ss.pop("dc_partial", None)
    if part and part["cid"] in chats:
        pc = chats[part["cid"]]
        pm = pc["messages"]
        if (
            len(pm) == part["n"]
            and pm
            and pm[-1]["role"] == "user"
            and part["text"].strip()
        ):
            pm.append(
                {"role": "assistant", "content": part["text"] + "\n\n⏹ *(stopped)*"}
            )
            pc["updated_at"] = _now()
            _save(username, chats)

    if ss.get("dc_active") not in chats:
        if chats:
            ss.dc_active = max(chats, key=lambda c: _stamp(chats[c]))
        else:
            _new_chat(username, chats)

    ss.setdefault("dc_mode", "smart")
    ss.setdefault("dc_style", "normal")
    ss.setdefault("dc_persona", "assistant")
    ss.setdefault("dc_ff", "all")

    left, right = st.columns([1.2, 3])

    # ═════════════ LEFT SIDEBAR ═════════════
    with left:
        cur_folder = ss.dc_ff[2:] if str(ss.dc_ff).startswith("f:") else ""
        if st.button(
            f"➕ {tr('new_chat', lang)}",
            use_container_width=True,
            key="dc_new",
        ):
            _new_chat(username, chats, cur_folder)
            st.rerun()

        tot_msgs = sum(len(c["messages"]) for c in chats.values())
        st.markdown(
            f'<div class="dc-stat"><span>💬 {len(chats)}</span><span>✉️ {tot_msgs} {tr("messages", lang)}</span></div>',
            unsafe_allow_html=True,
        )

        ss.dc_mode = st.selectbox(
            tr("mode", lang),
            list(MODE_ICONS.keys()),
            format_func=lambda k: _mode_label(k, lang),
            index=list(MODE_ICONS.keys()).index(ss.dc_mode),
            key="dc_mode_radio",
        )
        ss.dc_persona = st.selectbox(
            f"🎭 {tr('persona', lang)}",
            list(PERSONA_ICONS.keys()),
            format_func=lambda k: _persona_label(k, lang),
            index=list(PERSONA_ICONS.keys()).index(ss.dc_persona),
            key="dc_persona_sel",
        )
        ss.dc_style = st.selectbox(
            tr("style", lang),
            list(STYLE_ICONS.keys()),
            format_func=lambda k: _style_label(k, lang),
            index=list(STYLE_ICONS.keys()).index(ss.dc_style),
            key="dc_style_sel",
        )
        st.toggle(f"🌐 {tr('web', lang)}", key="dc_web")
        st.toggle(f"💡 {tr('followup_toggle', lang)}", value=True, key="dc_fu")
        _tb = st.tabs(["\U0001F3A8", "\U0001F9E0", "\U0001F4DA", "\U0001F4CE", "\U0001F50A"])
        with _tb[4]:
            st.select_slider(
                "🔊 " + tr("listen", lang),
                options=[0.7, 0.85, 1.0, 1.2, 1.5],
                value=1.0,
                key="dc_tts_rate",
                format_func=lambda v: f"{v}×",
            )
            st.caption("🎙️ Gemini voice: ON" if TTS_MODEL else "🎙️ GEMINI_TTS_MODEL → .env")

        with _tb[0]:
            st.markdown("**\U0001F3A8 " + tr("image_gen", lang) + "**")
            st.toggle(tr("img_mode", lang), key="dc_imgmode")
            st.selectbox(
                tr("aspect", lang),
                list(image_gen.ASPECTS),
                key="dc_aspect",
                format_func=lambda k: X.aspect_label(k, lang),
            )
            st.selectbox(
                tr("art_style", lang),
                list(image_gen.ART_STYLES),
                key="dc_art",
                format_func=lambda k: X.art_label(k, lang),
            )
            st.slider(tr("how_many", lang), 1, 4, 1, key="dc_n")
            st.checkbox(f"✨ {tr('auto_improve', lang)}", value=True, key="dc_enh")
            st.caption(f"💡 {tr('img_tip', lang)}")

        facts = ss.dc_facts
        with _tb[1]:
            st.markdown("**\U0001F9E0 " + tr("memory", lang) + " (" + str(len(facts)) + ")" + "**")
            st.caption(
                "Shared across all chats. Only what you save is stored. "
                "Don't save passwords or API keys."
            )
            for f in list(facts):
                m1, m2 = st.columns([6, 1])
                m1.caption(f"• {f['text']}")
                if m2.button("✕", key=f"dc_memdel_{f['id']}"):
                    facts[:] = [x for x in facts if x["id"] != f["id"]]
                    _save_json(_mem_path(username), facts)
                    st.rerun()
            with st.form("dc_mem_form", clear_on_submit=True):
                nt = st.text_input(
                    "Add",
                    placeholder="e.g. I build Flutter + Python apps",
                    label_visibility="collapsed",
                )
                if st.form_submit_button("➕ Add") and nt.strip():
                    msg = _remember(username, nt)
                    st.toast(msg)
                    st.rerun()

        # 📚 Prompt template library
        custom = ss.setdefault("dc_tpls", [])
        tpl_opts = list(TEMPLATES.keys()) + [f"c:{x['id']}" for x in custom]

        def _tpl_label(k):
            if k.startswith("c:"):
                nm = next((x["name"] for x in custom if x["id"] == k[2:]), k)
                return f"⭐ {nm}"
            return f"{TEMPLATES[k][0]} {tr('t_' + k, lang)}"

        def _tpl_text(k):
            if k.startswith("c:"):
                return next((x["text"] for x in custom if x["id"] == k[2:]), "")
            return TEMPLATES[k][1]

        with _tb[2]:
            st.markdown("**\U0001F4DA " + tr("templates", lang) + " (" + str(len(tpl_opts)) + ")" + "**")
            sel_t = st.selectbox(
                tr("templates", lang),
                tpl_opts,
                format_func=_tpl_label,
                key="dc_tpl_sel",
                label_visibility="collapsed",
            )
            st.caption(tr("tpl_edit", lang))
            tpl_body = st.text_area(
                "Template",
                value=_tpl_text(sel_t),
                height=170,
                key=f"dc_tpl_txt_{sel_t}",
                label_visibility="collapsed",
            )
            if st.button(
                f"🚀 {tr('tpl_use', lang)}",
                key="dc_tpl_use",
                use_container_width=True,
            ):
                msg_t = tpl_body.strip()
                if msg_t:
                    if lang != "en":
                        msg_t += f"\n\n(Reply in {LANG_NAMES.get(lang, 'English')}.)"
                    ss.dc_pending = msg_t
                    st.rerun()
            with st.form("dc_tpl_form", clear_on_submit=True):
                tn = st.text_input(
                    "Title", placeholder="Title", label_visibility="collapsed"
                )
                if (
                    st.form_submit_button(f"⭐ {L('Save', lang)}")
                    and tn.strip()
                    and tpl_body.strip()
                ):
                    custom.append(
                        {
                            "id": uuid.uuid4().hex[:8],
                            "name": tn.strip()[:40],
                            "text": tpl_body.strip()[:4000],
                        }
                    )
                    _save_json(_tpl_path(username), custom)
                    st.rerun()
            if sel_t.startswith("c:"):
                if st.button("🗑️", key="dc_tpl_del", help="Delete"):
                    custom[:] = [x for x in custom if x["id"] != sel_t[2:]]
                    _save_json(_tpl_path(username), custom)
                    st.rerun()

        # 📎 Files & previews of the active chat
        cur_chat = chats.get(ss.dc_active)
        all_files = []
        if cur_chat:
            for pm_ in reversed(cur_chat["messages"]):
                all_files.extend(pm_.get("files") or [])
        with _tb[3]:
            st.markdown("**\U0001F4CE " + tr("files_title", lang) + " (" + str(len(all_files)) + ")" + "**")
            if not all_files:
                st.caption(tr("no_files", lang))
            for fi, pf in enumerate(all_files[:12]):
                _render_preview(pf, f"{ss.dc_active}_{fi}", lang)

        st.download_button(
            f"💾 {tr('export', lang)} (JSON)",
            data=json.dumps(chats, ensure_ascii=False, indent=2),
            file_name=f"chats_{_safe(username)}.json",
            mime="application/json",
            key="dc_backup",
            use_container_width=True,
        )

        st.markdown("---")

        folders = sorted({c.get("folder", "") for c in chats.values()} - {""})
        ff_opts = ["all", "pinned"] + [f"f:{x}" for x in folders]
        if ss.dc_ff not in ff_opts:
            ss.dc_ff = "all"

        def _ff_label(v):
            if v == "all":
                return f"📂 {tr('all_chats', lang)}"
            if v == "pinned":
                return f"📌 {tr('pinned', lang)}"
            return "🗂️ " + v[2:]

        ss.dc_ff = st.selectbox(
            "Folder",
            ff_opts,
            format_func=_ff_label,
            index=ff_opts.index(ss.dc_ff),
            key="dc_ff_sel",
            label_visibility="collapsed",
        )

        q = st.text_input(
            "🔎",
            placeholder=f"🔎 {tr('search', lang)}",
            key="dc_search",
            label_visibility="collapsed",
        )

        ordered = sorted(
            chats.items(),
            key=lambda x: (x[1].get("pinned", False), _stamp(x[1])),
            reverse=True,
        )

        shown = 0
        for cid, c in ordered:
            if ss.dc_ff == "pinned" and not c.get("pinned"):
                continue
            if ss.dc_ff.startswith("f:") and c.get("folder") != ss.dc_ff[2:]:
                continue
            label = _title(c, lang)
            if q:
                hay = (
                    label.lower()
                    + " "
                    + " ".join(m["content"].lower() for m in c["messages"])
                )
                if q.lower() not in hay:
                    continue
            shown += 1
            active = cid == ss.dc_active
            short = (label[:20] + "…") if len(label) > 20 else label
            icon = "🟢" if active else "💬"
            c1, c2, c3 = st.columns([6, 1.3, 1.3])
            with c1:
                if st.button(
                    f"{icon} {short}",
                    key=f"dc_pick_{cid}",
                    use_container_width=True,
                    type="primary" if active else "secondary",
                ):
                    ss.dc_active = cid
                    st.rerun()
            with c2:
                if st.button(
                    "📌" if not c.get("pinned") else "📍",
                    key=f"dc_pin_{cid}",
                    help="Unpin" if c.get("pinned") else "Pin to top",
                ):
                    c["pinned"] = not c.get("pinned", False)
                    _save(username, chats)
                    st.rerun()
            with c3:
                with st.popover("🗑️"):
                    st.write("Delete this chat?")
                    if st.button("Yes, delete", key=f"dc_delok_{cid}", type="primary"):
                        del chats[cid]
                        shutil.rmtree(_files_dir(username, cid), ignore_errors=True)
                        if ss.dc_active == cid:
                            ss.dc_active = None
                        _save(username, chats)
                        st.rerun()
        if shown == 0:
            st.caption(tr("no_chat", lang))

    # ═════════════ RIGHT: CHAT ═════════════
    with right:
        cid = ss.dc_active
        chat = chats[cid]
        msgs = chat["messages"]
        need_gen = False

        req = ss.pop("dc_edit_req", None)
        if req and req["cid"] == cid:
            i = req["i"]
            if 0 <= i < len(msgs) and msgs[i]["role"] == "user" and req["text"]:
                msgs[i]["content"] = req["text"]
                _trim(chat, i + 1)
                chat["updated_at"] = _now()
                _save(username, chats)
                need_gen = True

        web_on = ss.get("dc_web", False)
        badges = (
            f'<span class="dc-badge">{len(msgs)} {tr("messages", lang)}</span>'
            f'<span class="dc-badge">{_mode_label(ss.dc_mode, lang)}</span>'
            f'<span class="dc-badge">{_style_label(ss.dc_style, lang)}</span>'
            f'<span class="dc-badge">{_persona_label(ss.dc_persona, lang)}</span>'
        )
        if web_on:
            badges += f'<span class="dc-badge">🌐 {tr("web", lang)}</span>'
        if ss.get("dc_imgmode"):
            badges += f'<span class="dc-badge">\U0001F3A8 {X.imgt("badge", lang)}</span>'
        if chat.get("pinned"):
            badges += f'<span class="dc-badge">📌 {tr("pinned", lang)}</span>'
        if chat.get("folder"):
            badges += f'<span class="dc-badge">🗂️ {html.escape(chat["folder"])}</span>'
        if chat.get("summary"):
            badges += '<span class="dc-badge">📜</span>'
        st.markdown(
            f"""<div class="dc-hero"><div class="ic">🧠</div><div>
            <div class="tt">{html.escape(_title(chat, lang))}</div>
            <div class="sub">{badges}</div></div></div>""",
            unsafe_allow_html=True,
        )

        container = st.container(height=ss.get("fs_h", 497)) if msgs else st.container()
        bar = st.container()
        text, atts = _read_input(tr("input_ph", lang))

        if not text and ss.get("dc_pending"):
            text, atts = ss.pop("dc_pending"), []

        with bar:
            b1, b2, b3, b4 = st.columns(4)
            if msgs and msgs[-1]["role"] == "assistant":
                if b1.button(
                    f"🔄 {tr('regen', lang)}", key="dc_regen", use_container_width=True
                ):
                    _trim(chat, len(msgs) - 1)
                    need_gen = True
            elif msgs and msgs[-1]["role"] == "user":
                if b1.button(
                    f"🔁 {tr('retry', lang)}", key="dc_retry", use_container_width=True
                ):
                    need_gen = True
            if msgs:
                b2.download_button(
                    f"⬇️ {tr('export', lang)}",
                    data=_export_md(chat, lang),
                    file_name="chat.md",
                    mime="text/markdown",
                    key="dc_export",
                    use_container_width=True,
                )
                with b3.popover(f"🧹 {tr('clear', lang)}", use_container_width=True):
                    st.write("Clear all messages in this chat?")
                    if st.button("Yes, clear", key="dc_clear_ok", type="primary"):
                        chat["messages"] = []
                        chat["title"] = ""
                        chat["summary"] = ""
                        chat["sum_upto"] = 0
                        chat["followups"] = []
                        shutil.rmtree(_files_dir(username, cid), ignore_errors=True)
                        _save(username, chats)
                        st.rerun()
            with b4.popover(f"⚙️ {tr('options', lang)}", use_container_width=True):
                new_name = st.text_input(
                    "Title", value=chat["title"], key=f"dc_ren_{cid}"
                )
                fl = sorted({c.get("folder", "") for c in chats.values()} - {""})
                opts = ["(none)"] + fl
                curf = chat.get("folder") or "(none)"
                sel = st.selectbox(
                    "Folder",
                    opts,
                    index=opts.index(curf) if curf in opts else 0,
                    key=f"dc_fold_{cid}",
                )
                newf = st.text_input("…or new folder", key=f"dc_newf_{cid}")
                pin = st.checkbox(
                    "📌 Pin to top",
                    value=chat.get("pinned", False),
                    key=f"dc_pinc_{cid}",
                )
                if st.button("Save", key=f"dc_optsave_{cid}", type="primary"):
                    chat["title"] = new_name.strip()
                    nf = newf.strip()
                    chat["folder"] = nf if nf else ("" if sel == "(none)" else sel)
                    chat["pinned"] = pin
                    _save(username, chats)
                    st.rerun()

        if text:
            msg = {"role": "user", "content": text}
            if atts:
                msg["files"] = _save_files(username, cid, atts)
            msgs.append(msg)
            chat["followups"] = []
            if not chat["title"]:
                chat["title"] = text[:40] + ("..." if len(text) > 40 else "")
            chat["updated_at"] = _now()
            _save(username, chats)
            need_gen = True

        with container:
            if not msgs:
                st.markdown(
                    f"""<div class="dc-empty"><div style="font-size:2em">💬</div>
                    <h2>{html.escape(tr('welcome', lang))}</h2><p>{html.escape(tr('hint', lang))}</p></div>""",
                    unsafe_allow_html=True,
                )
                cols = st.columns(2)
                for i, (ic, s) in enumerate(SUGGESTIONS):
                    if cols[i % 2].button(
                        f"{ic} {X.sugg(s, lang)}",
                        key=f"dc_sug_{i}",
                        use_container_width=True,
                    ):
                        ss.dc_pending = X.sugg(s, lang)
                        st.rerun()

            tts_ok = set([k for k, mm in enumerate(msgs) if mm["role"] == "assistant"][-4:])
            for i, m in enumerate(msgs):
                with st.chat_message("user" if m["role"] == "user" else "assistant"):
                    st.markdown(_esc(m["content"]))
                    _render_files(m.get("files"), lang)
                    if m["role"] == "user":
                        a1, a2, _sp = st.columns([1, 1, 6])
                        with a1.popover("✏️"):
                            nt = st.text_area(
                                "Edit message",
                                value=m["content"],
                                key=f"dc_edit_{cid}_{i}",
                                height=120,
                            )
                            if st.button(
                                "Save & resend",
                                key=f"dc_editsave_{cid}_{i}",
                                type="primary",
                            ):
                                ss.dc_edit_req = {
                                    "cid": cid,
                                    "i": i,
                                    "text": nt.strip(),
                                }
                                st.rerun()
                        if a2.button(
                            "💾",
                            key=f"dc_rem_{cid}_{i}",
                            help="Save this to shared memory",
                        ):
                            st.toast(_remember(username, m["content"]))
                    else:
                        f1, f2, f3, f4, f5, _sp = st.columns([1, 1, 1, 1, 1, 5])
                        with f1.popover("📋", help=tr("copy", lang)):
                            st.code(m["content"], language=None)
                        fb = m.get("fb", 0)
                        if f2.button(
                            "👍",
                            key=f"dc_fb_up_{cid}_{i}",
                            type="primary" if fb == 1 else "secondary",
                        ):
                            m["fb"] = 0 if fb == 1 else 1
                            _save(username, chats)
                            st.rerun()
                        if f3.button(
                            "👎",
                            key=f"dc_fb_dn_{cid}_{i}",
                            type="primary" if fb == -1 else "secondary",
                        ):
                            m["fb"] = 0 if fb == -1 else -1
                            _save(username, chats)
                            st.rerun()
                        if (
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

            # 💡 follow-up question chips
            if (
                not need_gen
                and msgs
                and msgs[-1]["role"] == "assistant"
                and chat.get("followups")
            ):
                st.caption(f"💡 {tr('followups', lang)}")
                for j, fq in enumerate(chat["followups"]):
                    if st.button(
                        f"➜ {fq}", key=f"dc_fu_{cid}_{j}", use_container_width=True
                    ):
                        ss.dc_pending = fq
                        st.rerun()

            if (
                need_gen
                and msgs
                and msgs[-1]["role"] == "user"
                and not _image_turn(username, chats, chat, cid, ss, lang)
            ):
                if _needs_summary(chat):
                    with st.spinner("📜 ..."):
                        _maybe_summarize(chat)
                    _save(username, chats)

                with bar:
                    st.button(
                        f"⏹ {tr('stop', lang)}",
                        key="dc_stop",
                        use_container_width=True,
                    )

                with st.chat_message("assistant"):
                    streamed = st.write_stream(
                        _track(
                            stream_answer(
                                chat,
                                username,
                                lang,
                                ss.dc_mode,
                                memory_ctx,
                                web_on,
                                ss.dc_style,
                                ss.dc_facts,
                                ss.dc_persona,
                            ),
                            cid,
                            len(msgs),
                        )
                    )
                answer = (ss.get("dc_partial") or {}).get("text") or str(streamed or "")
                ss.pop("dc_partial", None)
                if answer and not str(answer).startswith("❌"):
                    msgs.append({"role": "assistant", "content": answer})
                    if ss.get("dc_fu", True):
                        with st.spinner("💡"):
                            chat["followups"] = _followups(chat, lang)
                    else:
                        chat["followups"] = []
                    chat["updated_at"] = _now()
                    _save(username, chats)
                    st.rerun()
                else:
                    st.caption(f"⚠️ 🔁 {tr('retry', lang)}")
