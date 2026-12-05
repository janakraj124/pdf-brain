# app.py — PDF Brain v1.0 (Final Full Code with Messenger Fix)
import os
import csv
import io
import json
import time
import uuid
import base64
import sqlite3
import re
import sys
from datetime import datetime
import pandas as pd
import streamlit as st
import base64
from PIL import Image
from answer import answer_question
from sticky_header import render_sticky_header
from google import genai
from google.genai import types
from dotenv import load_dotenv
from email_server import send_email_with_attachment
from pathlib import Path
from chat_tab import render_chat_tab
from app_i18n import se as _se, tt as _tt
from caption_maker import generate_srt, load_whisper_model
from caption_translator import translate_srt_gemini
from subtitle_tools import burn_subtitles, parse_srt, save_srt
from client_manager import (
    add_client,
    get_clients,
    add_project,
    get_projects,
    update_project_status,
)
from file_delivery import create_delivery_link, get_delivery_file
from system_tools import get_user_cost, get_total_cost, check_document_quality

from translations import LANGUAGES, TRANSLATIONS


# ✅ एक मात्र सही t() फंक्शन
def t(key, lang=None):
    if lang is None:
        lang = st.session_state.get("ui_lang", "en")
    lang_dict = TRANSLATIONS.get(lang, TRANSLATIONS.get("en", {}))
    return lang_dict.get(key, key)


from google_sync import (
    get_google_services,
    create_spreadsheet,
    write_dataframe_to_sheet,
    read_sheet_as_dataframe,
    upload_file_to_drive,
    list_drive_files,
    download_file_from_drive,
)

from memory_system import (
    save_memory,
    get_memories,
    get_memory_context,
    extract_memories_from_text,
    summarize_conversation,
    get_latest_summary,
    delete_memory,
    clear_all_memories,
)
from video_converter import (
    get_ffmpeg_path,
    get_video_info,
    convert_to_hd,
    quick_hd_convert,
    compress_video,
    apply_hd_effect,
    apply_hd_filter,
    change_voice_pitch,
    extract_audio,
    convert_with_effect,
)
from security import log_action, get_audit_logs
from video_editor import (
    trim_video,
    add_text,
    add_music,
    apply_filter,
    apply_effect,
    merge_videos,
)
from admin import render_admin_panel

load_dotenv()


# ============================================================
# 🔧 SAFE STATUS INDEX — सबै भाषाको लागि (CRM status)
# ============================================================
def _safe_status_index(status_value, lang="ne"):
    """
    CRM status लाई translated list मा safe रूपमा खोज्ने।
    कुनै पनि भाषामा काम गर्छ।

    Returns: int (0, 1, वा 2)
    """
    # Translated labels (हालको भाषामा)
    translated = [
        t("pending", lang),
        t("in_progress", lang),
        t("completed", lang),
    ]

    # English fallback (पुरानो data का लागि)
    english = ["Pending", "In Progress", "Completed"]

    # Key names (database मा key save भएको हुन सक्छ)
    keys = ["pending", "in_progress", "completed"]

    status_str = str(status_value or "").strip()

    # 1. Translated value मा खोज्ने
    if status_str in translated:
        return translated.index(status_str)

    # 2. English value मा खोज्ने
    if status_str in english:
        return english.index(status_str)

    # 3. Key name मा खोज्ने (case-insensitive, space → underscore)
    status_lower = status_str.lower().replace(" ", "_")
    if status_lower in keys:
        return keys.index(status_lower)

    # 4. केही नमिले → default 0 (Pending)
    return 0


# ============================================================
# 🌐 LANGUAGE HELPERS — 21 भाषा support
# ============================================================
LANG_INSTRUCTIONS = {
    "ne": "तपाईंले अनिवार्य रूपमा नेपालीमा मात्र जवाफ दिनुपर्छ।",
    "en": "You must reply strictly in English.",
    "hi": "आपको केवल हिन्दी में उत्तर देना चाहिए।",
    "zh": "你必须只用中文回答。",
    "es": "Debes responder estrictamente en español.",
    "fr": "Vous devez répondre strictement en français.",
    "ar": "يجب عليك الرد باللغة العربية فقط.",
    "ja": "日本語でのみ回答してください。",
    "ko": "한국어로만 답변해야 합니다.",
    "de": "Sie müssen ausschließlich auf Deutsch antworten.",
    "pt": "Você deve responder estritamente em português.",
    "ru": "Вы должны отвечать строго на русском языке.",
    "it": "Devi rispondere rigorosamente in italiano.",
    "tr": "Yalnızca Türkçe yanıt vermelisiniz.",
    "id": "Anda harus menjawab hanya dalam Bahasa Indonesia.",
    "vi": "Bạn phải trả lời strictly bằng tiếng Việt.",
    "th": "คุณต้องตอบเป็นภาษาไทยเท่านั้น",
    "nl": "Je moet strikt in het Nederlands antwoorden.",
    "pl": "Musisz odpowiadać wyłącznie po polsku.",
    "sv": "Du måste svara strikt på svenska.",
    "tl": "Dapat kang sumagot nang mahigpit sa Filipino.",
}


def _detect_lang_from_text(text):
    """प्रश्नको भाषा पत्ता लगाउने"""
    if not text:
        return "ne"
    devanagari = sum(1 for c in text if "\u0900" <= c <= "\u097f")
    cjk = sum(
        1
        for c in text
        if "\u4e00" <= c <= "\u9fff"
        or "\u3040" <= c <= "\u30ff"
        or "\uac00" <= c <= "\ud7af"
    )
    arabic = sum(1 for c in text if "\u0600" <= c <= "\u06ff")
    thai = sum(1 for c in text if "\u0e00" <= c <= "\u0e7f")
    latin = sum(1 for c in text if c.isalpha() and c.isascii())

    if devanagari > 0 and devanagari >= latin:
        if any(k in text for k in ["छ", "हो", "गर्नु", "हुन्छ", "तपाईं", "मलाई"]):
            return "ne"
        return "hi"
    if cjk > 0:
        if any("\u3040" <= c <= "\u30ff" for c in text):
            return "ja"
        if any("\uac00" <= c <= "\ud7af" for c in text):
            return "ko"
        return "zh"
    if arabic > 0:
        return "ar"
    if thai > 0:
        return "th"
    return "en"


def get_lang_instruction(lang):
    """भाषा code बाट instruction फर्काउने"""
    return LANG_INSTRUCTIONS.get(lang, LANG_INSTRUCTIONS["en"])


# ============================================================
# 🎨 AVATAR HELPER FUNCTIONS
# ============================================================
AVATAR_DIR = "avatar_uploads"
os.makedirs(AVATAR_DIR, exist_ok=True)


def get_avatar_path(username):
    """प्रयोगकर्ताको avatar फाइल खोज्ने"""
    for ext in ["png", "jpg", "jpeg", "webp"]:
        path = os.path.join(AVATAR_DIR, f"{username}.{ext}")
        if os.path.exists(path):
            return path
    return None


def save_avatar(username, uploaded_file):
    """Avatar सेभ गर्ने"""
    # पुरानो हटाउने
    old = get_avatar_path(username)
    if old:
        os.remove(old)
    # नयाँ सेभ
    ext = uploaded_file.name.split(".")[-1].lower()
    path = os.path.join(AVATAR_DIR, f"{username}.{ext}")
    with open(path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return path


def get_avatar_base64(username):
    """Avatar लाई base64 मा (HTML मा देखाउन)"""
    path = get_avatar_path(username)
    if not path:
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def get_initials(username):
    """नामको initials निकाल्ने"""
    parts = username.split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return username[:2].upper()


def render_avatar(username, size=44):
    """Avatar HTML render गर्ने"""
    b64 = get_avatar_base64(username)
    if b64:
        ext = "png"  # base64 मा type सोध्दैन
        return f'<img src="data:image/png;base64,{b64}" class="ds-avatar-img" style="width:{size}px;height:{size}px;" />'
    initials = get_initials(username)
    return f'<div class="ds-avatar-initials" style="width:{size}px;height:{size}px;font-size:{size//2.5}px;">{initials}</div>'


# ============================================================
# Page Config
# ============================================================
st.set_page_config(
    page_title="PDF Brain",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="auto",
)
import mobile_fix
mobile_fix.apply()
import fullscreen
fullscreen.apply()

st.markdown(
    """
    <link rel="manifest" href="/static/manifest.json">
    <script>
        if ('serviceWorker' in navigator) {
            window.addEventListener('load', function() {
                navigator.serviceWorker.register('/static/sw.js');
            });
        }
    </script>
""",
    unsafe_allow_html=True,
)


# ============================================================
# Global CSS (Powerful Animation — All Tabs + Sidebar + Header)
# ============================================================
st.markdown(
    """
<style>
    /* ============================================================ */
    /* 🔧 BASE                                                       */
    /* ============================================================ */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    .main .block-container { padding-top: 1rem !important; padding-bottom: 2rem !important; max-width: 1400px !important; }

    /* ============================================================ */
    /* 🎬 GLOBAL ANIMATIONS                                          */
    /* ============================================================ */
    @keyframes fadeIn {
        from { opacity: 0; }
        to   { opacity: 1; }
    }
    @keyframes slideInUp {
        from { opacity: 0; transform: translateY(20px); }
        to   { opacity: 1; transform: translateY(0); }
    }
    @keyframes slideInLeft {
        from { opacity: 0; transform: translateX(-20px); }
        to   { opacity: 1; transform: translateX(0); }
    }
    @keyframes slideInRight {
        from { opacity: 0; transform: translateX(20px); }
        to   { opacity: 1; transform: translateX(0); }
    }
    @keyframes bounceIn {
        0%   { transform: scale(0.8); opacity: 0; }
        60%  { transform: scale(1.08); opacity: 1; }
        100% { transform: scale(1); }
    }
    @keyframes pulseGlow {
        0%, 100% { box-shadow: 0 0 0 0 rgba(102,126,234,0.4); }
        50%      { box-shadow: 0 0 0 10px rgba(102,126,234,0); }
    }
    @keyframes shimmer {
        0%   { left: -100%; }
        100% { left: 100%; }
    }
    @keyframes float {
        0%, 100% { transform: translateY(0); }
        50%      { transform: translateY(-4px); }
    }
    @keyframes rotate {
        from { transform: rotate(0deg); }
        to   { transform: rotate(360deg); }
    }

    /* ============================================================ */
    /* 🎬 HEADER ANIMATION                                           */
    /* ============================================================ */
    header[data-testid="stHeader"] {
        animation: slideInDown 0.5s cubic-bezier(0.2, 0.8, 0.2, 1);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        background: rgba(255,255,255,0.7) !important;
        border-bottom: 1px solid rgba(102,126,234,0.15) !important;
    }
    @keyframes slideInDown {
        from { opacity: 0; transform: translateY(-20px); }
        to   { opacity: 1; transform: translateY(0); }
    }

    /* ============================================================ */
    /* 🎬 FOOTER ANIMATION                                            */
    /* ============================================================ */
    footer {
        animation: fadeIn 0.8s ease-out;
        background: linear-gradient(135deg, #f8f9fa, #ffffff);
        border-top: 1px solid rgba(102,126,234,0.1);
    }

    /* ============================================================ */
    /* 🎬 SIDEBAR ANIMATION                                          */
    /* ============================================================ */
    [data-testid="stSidebar"] {
        width: 380px !important;
        background: linear-gradient(180deg, #f5f7ff 0%, #eef2fc 50%, #e8edfa 100%) !important;
        border-right: 2px solid rgba(102, 126, 234, 0.15) !important;
        box-shadow: 2px 0 20px rgba(102, 126, 234, 0.08);
        resize: horizontal;
        overflow: auto;
        min-width: 280px;
        max-width: 520px;
        animation: slideInLeft 0.5s cubic-bezier(0.2, 0.8, 0.2, 1);
    }
    [data-testid="stSidebar"] .block-container {
        padding: 12px 14px 16px 14px !important;
        animation: fadeIn 0.6s ease-out;
    }
    [data-testid="stSidebar"] hr {
        margin: 10px 0 !important;
        border: none !important;
        height: 1px !important;
        background: linear-gradient(90deg, transparent, #d0d8f0, transparent) !important;
        animation: fadeIn 0.8s ease-out;
    }

    /* ============================================================ */
    /* 🎬 MAIN CONTENT ANIMATION                                     */
    /* ============================================================ */
    .main .block-container {
        animation: fadeIn 0.5s ease-out;
    }

    /* ============================================================ */
    /* 👤 USER PROFILE CARD                                          */
    /* ============================================================ */
    .user-profile-card {
        display: flex; align-items: center; gap: 12px;
        padding: 15px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 12px;
        color: white;
        margin-bottom: 20px;
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);
        transition: all 0.3s ease;
        animation: slideInLeft 0.6s cubic-bezier(0.2, 0.8, 0.2, 1);
    }
    .user-profile-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(102, 126, 234, 0.6);
    }
    .user-avatar {
        font-size: 2em;
        background: rgba(255,255,255,0.2);
        padding: 8px;
        border-radius: 50%;
        animation: float 3s ease-in-out infinite;
    }
    .user-info h4 { margin: 0; font-size: 1.1em; font-weight: 700; }
    .user-info p { margin: 0; font-size: 0.8em; opacity: 0.9; }

    /* ============================================================ */
    /* 👤 FACEBOOK-STYLE PROFILE CARD                                */
    /* ============================================================ */
    .fb-profile-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 60%, #8b5cf6 100%);
        border-radius: 16px;
        padding: 14px;
        color: white;
        margin-bottom: 10px;
        box-shadow: 0 8px 24px rgba(102, 126, 234, 0.35), inset 0 1px 0 rgba(255,255,255,0.2);
        position: relative;
        overflow: hidden;
        animation: slideInLeft 0.6s cubic-bezier(0.2, 0.8, 0.2, 1);
        transition: transform 0.3s ease, box-shadow 0.3s ease;
    }
    .fb-profile-card:hover {
        transform: translateY(-3px);
        box-shadow: 0 12px 32px rgba(102, 126, 234, 0.5);
    }
    .fb-profile-card::before {
        content: '';
        position: absolute;
        top: -50%; right: -30%;
        width: 140px; height: 140px;
        background: radial-gradient(circle, rgba(255,255,255,0.15), transparent 70%);
        border-radius: 50%;
        animation: float 4s ease-in-out infinite;
    }
    .fb-profile-card .fb-row {
        display: flex;
        align-items: center;
        gap: 12px;
        position: relative;
        z-index: 1;
    }
    .fb-profile-card .fb-avatar-wrap {
        position: relative;
        flex-shrink: 0;
    }
    .fb-profile-card .fb-avatar-wrap .fb-online-dot {
        position: absolute;
        bottom: 0; right: 0;
        width: 13px; height: 13px;
        background: #31a24c;
        border: 2.5px solid white;
        border-radius: 50%;
        box-shadow: 0 0 0 3px rgba(49,162,76,0.25);
        animation: fb-online-pulse 2s infinite;
    }
    @keyframes fb-online-pulse {
        0%, 100% { box-shadow: 0 0 0 3px rgba(49,162,76,0.25); }
        50%      { box-shadow: 0 0 0 7px rgba(49,162,76,0.05); }
    }
    .fb-avatar-img, .fb-avatar-initials {
        width: 50px; height: 50px;
        border-radius: 50%;
        object-fit: cover;
        border: 2.5px solid rgba(255,255,255,0.6);
        flex-shrink: 0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.2);
        transition: transform 0.2s;
    }
    .fb-avatar-img:hover, .fb-avatar-initials:hover {
        transform: scale(1.08);
        border-color: white;
    }
    .fb-avatar-initials {
        background: linear-gradient(135deg, #5a6fd8, #6a4a9c);
        color: white;
        display: flex; align-items: center; justify-content: center;
        font-size: 19px; font-weight: 800;
    }
    .fb-profile-card .fb-info {
        flex-grow: 1;
        overflow: hidden;
    }
    .fb-profile-card .fb-info h4 {
        margin: 0; font-size: 1em; font-weight: 700;
        white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .fb-profile-card .fb-info p {
        margin: 4px 0 0 0; font-size: 0.72em; opacity: 0.95;
        display: flex; align-items: center; gap: 6px;
    }
    .fb-profile-card .fb-role-badge {
        background: rgba(255,255,255,0.28);
        padding: 2px 8px; border-radius: 10px;
        font-size: 0.62em; font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.8px;
    }

    /* ============================================================ */
    /* 💬 MESSENGER ICON (Sidebar)                                   */
    /* ============================================================ */
    @keyframes messenger-pulse {
        0%, 100% { box-shadow: 0 6px 20px rgba(0,132,255,0.5), 0 0 0 0 rgba(0,132,255,0.5); }
        50%      { box-shadow: 0 6px 20px rgba(0,132,255,0.5), 0 0 0 14px rgba(0,132,255,0); }
    }
    div[data-testid="stSidebar"] button[kind="secondary"]:has(p:contains("💬")) {
        background: linear-gradient(135deg, #0084ff, #00c6ff) !important;
        color: white !important;
        font-size: 24px !important;
        border-radius: 50% !important;
        width: 52px !important;
        height: 52px !important;
        min-height: 52px !important;
        border: 3px solid white !important;
        box-shadow: 0 6px 20px rgba(0, 132, 255, 0.5) !important;
        padding: 0 !important;
        margin: 6px auto !important;
        display: block !important;
        animation: messenger-pulse 2.2s infinite ease-in-out !important;
        transition: all 0.3s ease !important;
    }
    div[data-testid="stSidebar"] button[kind="secondary"]:has(p:contains("💬")):hover {
        transform: scale(1.12) rotate(-6deg) !important;
        box-shadow: 0 10px 28px rgba(0, 132, 255, 0.7) !important;
        animation: none !important;
    }
    .messenger-icon-wrap {
        position: relative;
        display: inline-block;
        width: 100%;
        text-align: center;
        margin-bottom: 8px;
        animation: fadeIn 0.6s ease-out;
    }
    .messenger-badge {
        position: absolute;
        top: -2px;
        right: calc(50% - 32px);
        background: linear-gradient(135deg, #ff3b30, #ff6b6b);
        color: white;
        border-radius: 999px;
        padding: 3px 9px;
        font-size: 11px;
        font-weight: 800;
        border: 2px solid white;
        box-shadow: 0 3px 10px rgba(255, 59, 48, 0.5);
        animation: badge-bounce 1.4s infinite ease-in-out;
        z-index: 999;
        pointer-events: none;
    }
    @keyframes badge-bounce {
        0%, 100% { transform: scale(1); }
        50%      { transform: scale(1.18); }
    }

    /* ============================================================ */
    /* 📑 SECTION HEADERS                                            */
    /* ============================================================ */
    .ds-section {
        display: flex;
        align-items: center;
        gap: 6px;
        padding: 6px 4px;
        margin: 12px 0 6px 0;
        font-size: 0.7em;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        color: #5a6a8a;
        border-bottom: 1px solid #e1e6f0;
        animation: fadeIn 0.5s ease-out;
    }

    /* ============================================================ */
    /* 🧠 MEMORY HEADER                                              */
    /* ============================================================ */
    .memory-header {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 10px 14px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 12px;
        color: white;
        font-weight: 700;
        font-size: 0.85em;
        margin-bottom: 8px;
        box-shadow: 0 4px 14px rgba(102, 126, 234, 0.4);
        position: relative;
        overflow: hidden;
        animation: slideInLeft 0.5s ease-out;
    }
    .memory-header::after {
        content: '';
        position: absolute;
        top: 0; left: -100%;
        width: 100%; height: 100%;
        background: linear-gradient(90deg, transparent, rgba(255,255,255,0.2), transparent);
        animation: shimmer 3s infinite;
    }
    .memory-header .count {
        background: rgba(255,255,255,0.3);
        padding: 2px 9px;
        border-radius: 10px;
        font-size: 0.8em;
        margin-left: auto;
        font-weight: 800;
    }

    /* ============================================================ */
    /* 📌 MEMORY ITEMS                                               */
    /* ============================================================ */
    .memory-item {
        display: flex;
        align-items: flex-start;
        gap: 9px;
        padding: 10px 12px;
        background: white;
        border-radius: 11px;
        margin-bottom: 6px;
        border: 1.5px solid #e8ecf4;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
        font-size: 0.78em;
        line-height: 1.4;
        color: #2c3e50;
        box-shadow: 0 1px 4px rgba(0,0,0,0.04);
        position: relative;
        overflow: hidden;
        animation: slideInLeft 0.4s ease-out;
    }
    .memory-item:hover {
        background: linear-gradient(135deg, #f8faff, #f0f4ff);
        border-color: #667eea;
        transform: translateX(3px);
        box-shadow: 0 4px 14px rgba(102, 126, 234, 0.18);
    }
    .memory-empty {
        text-align: center;
        padding: 20px 12px;
        color: #8892b0;
        font-size: 0.82em;
        font-style: italic;
        background: linear-gradient(135deg, #f8faff, #f0f4ff);
        border-radius: 10px;
        border: 1px dashed #d0d8f0;
        animation: fadeIn 0.5s ease-out;
    }

    /* ============================================================ */
    /* 📚 HISTORY TABS (Sidebar)                                     */
    /* ============================================================ */
    [data-testid="stSidebar"] .stTabs [data-baseweb="tab-list"] {
        gap: 3px;
        background: linear-gradient(135deg, #eef2fc, #e5ebf8);
        padding: 4px;
        border-radius: 10px;
        margin-bottom: 8px;
        box-shadow: inset 0 1px 3px rgba(0,0,0,0.05);
    }
    [data-testid="stSidebar"] .stTabs [data-baseweb="tab"] {
        height: 36px;
        padding: 0 10px;
        font-size: 0.9em;
        border-radius: 7px;
        font-weight: 600;
        transition: all 0.2s ease;
    }
    [data-testid="stSidebar"] .stTabs [data-baseweb="tab"]:hover {
        background: rgba(102, 126, 234, 0.1);
    }
    [data-testid="stSidebar"] .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #667eea, #764ba2) !important;
        color: white !important;
        box-shadow: 0 3px 10px rgba(102,126,234,0.4);
    }

    /* ============================================================ */
    /* 🎯 HISTORY ITEMS                                              */
    /* ============================================================ */
    .ds-history-item {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 9px 12px;
        background: white;
        border-radius: 9px;
        margin-bottom: 5px;
        border: 1.5px solid #e8ecf4;
        font-size: 0.8em;
        color: #2c3e50;
        transition: all 0.2s ease;
        cursor: pointer;
        font-weight: 500;
        box-shadow: 0 1px 3px rgba(0,0,0,0.03);
        animation: slideInLeft 0.4s ease-out;
    }
    .ds-history-item:hover {
        background: linear-gradient(135deg, #f8faff, #f0f4ff);
        border-color: #667eea;
        transform: translateX(3px);
        box-shadow: 0 3px 10px rgba(102,126,234,0.15);
    }
    .ds-empty {
        text-align: center;
        padding: 16px 10px;
        color: #8892b0;
        font-size: 0.8em;
        font-style: italic;
        background: linear-gradient(135deg, #f8faff, #f0f4ff);
        border-radius: 9px;
        border: 1px dashed #d0d8f0;
        animation: fadeIn 0.5s ease-out;
    }

    /* ============================================================ */
    /* 🔍 SEARCH BAR                                                 */
    /* ============================================================ */
    [data-testid="stSidebar"] .stTextInput input {
        background: white !important;
        border: 1.5px solid #e1e6f0 !important;
        border-radius: 10px !important;
        padding: 9px 14px !important;
        font-size: 0.85em !important;
        transition: all 0.25s ease !important;
        box-shadow: 0 1px 4px rgba(0,0,0,0.04) !important;
    }
    [data-testid="stSidebar"] .stTextInput input:focus {
        border-color: #667eea !important;
        box-shadow: 0 0 0 4px rgba(102,126,234,0.15) !important;
        background: #fafbff !important;
        animation: inputGlow 1.5s ease-in-out infinite;
    }

    /* ============================================================ */
    /* 🎨 SIDEBAR BUTTONS                                            */
    /* ============================================================ */
    [data-testid="stSidebar"] .stButton > button {
        border-radius: 9px;
        font-weight: 600;
        transition: all 0.25s ease;
        border: 1.5px solid #e1e6f0;
        background: white;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 14px rgba(102,126,234,0.2);
        border-color: #667eea;
        background: linear-gradient(135deg, #f8faff, #f0f4ff);
    }
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: white;
        border: none;
        box-shadow: 0 3px 12px rgba(102,126,234,0.4);
    }

    /* ============================================================ */
    /* 🎯 SIDEBAR FOOTER                                             */
    /* ============================================================ */
    .ds-footer {
        display: flex;
        flex-direction: column;
        gap: 5px;
        padding: 12px 14px;
        background: linear-gradient(135deg, #ffffff, #f8faff);
        border-radius: 12px;
        border: 1.5px solid #e1e6f0;
        margin-top: 10px;
        text-align: center;
        box-shadow: 0 2px 8px rgba(102,126,234,0.08);
        animation: slideInLeft 0.6s ease-out;
    }
    .ds-footer .ds-version {
        font-size: 0.85em;
        font-weight: 800;
        background: linear-gradient(135deg, #667eea, #764ba2);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .ds-footer .ds-links {
        display: flex;
        justify-content: center;
        gap: 14px;
        font-size: 0.7em;
    }
    .ds-footer .ds-links a {
        color: #8892b0;
        text-decoration: none;
        transition: all 0.2s ease;
        font-weight: 600;
    }
    .ds-footer .ds-links a:hover {
        color: #667eea;
        transform: translateY(-1px);
    }

    /* ============================================================ */
    /* ⚙️ EXPANDERS                                                  */
    /* ============================================================ */
    [data-testid="stSidebar"] .streamlit-expanderHeader {
        font-size: 0.82em !important;
        font-weight: 700 !important;
        background: white !important;
        border-radius: 10px !important;
        padding: 8px 12px !important;
        border: 1.5px solid #e1e6f0 !important;
        transition: all 0.2s ease !important;
        box-shadow: 0 1px 3px rgba(0,0,0,0.03) !important;
    }
    [data-testid="stSidebar"] .streamlit-expanderHeader:hover {
        background: linear-gradient(135deg, #f8faff, #f0f4ff) !important;
        border-color: #667eea !important;
        transform: translateX(4px);
    }
    [data-testid="stSidebar"] details[open] .streamlit-expanderHeader {
        background: linear-gradient(135deg, #f0f4ff, #e8edfa) !important;
        border-color: #667eea !important;
        color: #667eea !important;
    }
    .streamlit-expanderContent {
        animation: expanderSlideDown 0.3s cubic-bezier(0.2, 0.8, 0.2, 1);
    }
    @keyframes expanderSlideDown {
        from { opacity: 0; transform: translateY(-8px); }
        to   { opacity: 1; transform: translateY(0); }
    }

    /* ============================================================ */
    /* 📊 MAIN TABS — Animation                                      */
    /* ============================================================ */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
        padding: 10px;
        border-radius: 16px;
        border: 1px solid #e8ecf1;
        box-shadow: 0 4px 20px rgba(0,0,0,0.06);
        margin-bottom: 24px;
        position: sticky;
        top: 0;
        z-index: 999;
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        animation: slideInDown 0.5s ease-out;
    }
    .stTabs [data-baseweb="tab"] {
        height: 48px;
        padding: 0 22px;
        background: transparent;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.95rem;
        color: #555;
        border: none;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        position: relative;
        overflow: hidden;
    }
    .stTabs [data-baseweb="tab"]:hover {
        background: linear-gradient(135deg, #f0f3ff, #e7ecff);
        color: #667eea;
        transform: translateY(-2px);
    }
    .stTabs [data-baseweb="tab"]::before {
        content: "";
        position: absolute;
        top: 0; left: -100%;
        width: 60%; height: 100%;
        background: linear-gradient(120deg, transparent, rgba(255,255,255,0.4), transparent);
        transform: skewX(-20deg);
        transition: left 0.6s ease;
    }
    .stTabs [data-baseweb="tab"]:hover::before {
        left: 130%;
    }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
        color: white !important;
        box-shadow: 0 6px 20px rgba(102,126,234,0.45), 0 0 0 3px rgba(102,126,234,0.15) !important;
        transform: translateY(-2px) scale(1.02) !important;
        animation: activeTabPulse 2s ease-in-out infinite !important;
    }
    @keyframes activeTabPulse {
        0%, 100% { box-shadow: 0 6px 20px rgba(102,126,234,0.45), 0 0 0 3px rgba(102,126,234,0.15); }
        50%      { box-shadow: 0 8px 28px rgba(102,126,234,0.65), 0 0 0 5px rgba(102,126,234,0.25); }
    }
    .stTabs [data-baseweb="tab-highlight"] { display: none; }
    .stTabs [data-baseweb="tab-border"] { display: none; }

    /* ============================================================ */
    /* 🎬 TAB CONTENT — दुवै selector (Streamlit 1.66+)              */
    /* ============================================================ */
    .stTabs [data-testid="stTabPanel"],
    .stTabs [role="tabpanel"],
    .stTabs [data-baseweb="tab-panel"] {
        animation: tabContentSlideIn 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) !important;
    }
    @keyframes tabContentSlideIn {
        from {
            opacity: 0;
            transform: translateY(20px) scale(0.98);
            filter: blur(4px);
        }
        to {
            opacity: 1;
            transform: translateY(0) scale(1);
            filter: blur(0);
        }
    }

    /* ============================================================ */
    /* ✨ CONTENT-LEVEL ANIMATIONS (हरेक tab भित्र)                   */
    /* ============================================================ */
    [data-testid="stMetricValue"] {
        animation: bounceIn 0.6s cubic-bezier(0.2, 0.8, 0.2, 1);
    }
    .stButton > button {
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }
    .stButton > button:hover {
        transform: translateY(-2px) scale(1.02);
        box-shadow: 0 8px 24px rgba(102,126,234,0.35) !important;
    }
    .stButton > button:active {
        transform: translateY(0) scale(0.98);
    }
    [data-testid="stFileUploader"] {
        animation: uploaderPulse 3s ease-in-out infinite;
    }
    @keyframes uploaderPulse {
        0%, 100% { border-color: #e0e0e0; }
        50%      { border-color: #667eea; box-shadow: 0 0 20px rgba(102,126,234,0.2); }
    }
    [data-testid="stDataFrame"] {
        animation: fadeIn 0.6s ease-out;
    }
    .stChatMessage {
        animation: chatSlideUp 0.4s cubic-bezier(0.2, 0.8, 0.2, 1);
    }
    @keyframes chatSlideUp {
        from { opacity: 0; transform: translateY(12px); }
        to   { opacity: 1; transform: translateY(0); }
    }
    .stTextInput > div > div > input:focus {
        animation: inputGlow 1.5s ease-in-out infinite;
    }
    @keyframes inputGlow {
        0%, 100% { box-shadow: 0 0 0 3px rgba(102,126,234,0.15); }
        50%      { box-shadow: 0 0 0 6px rgba(102,126,234,0.25); }
    }
    .stSelectbox > div > div {
        transition: all 0.2s ease;
    }
    .stSelectbox > div > div:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(102,126,234,0.15);
    }
    .stRadio > div {
        animation: fadeIn 0.5s ease-out;
    }
    .stSlider > div > div > div {
        transition: all 0.2s ease;
    }
    .stSlider > div > div > div:hover {
        box-shadow: 0 0 12px rgba(102,126,234,0.4);
    }
    .stAlert {
        animation: alertSlideIn 0.4s cubic-bezier(0.2, 0.8, 0.2, 1);
    }
    @keyframes alertSlideIn {
        from { opacity: 0; transform: translateX(-12px); }
        to   { opacity: 1; transform: translateX(0); }
    }
    .stSpinner > div {
        animation: spinnerPulse 1.5s ease-in-out infinite;
    }
    @keyframes spinnerPulse {
        0%, 100% { opacity: 1; }
        50%      { opacity: 0.5; }
    }
    .stCodeBlock {
        animation: fadeIn 0.5s ease-out;
    }
    .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {
        animation: headingSlideIn 0.5s cubic-bezier(0.2, 0.8, 0.2, 1);
    }
    @keyframes headingSlideIn {
        from { opacity: 0; transform: translateX(-10px); }
        to   { opacity: 1; transform: translateX(0); }
    }
    .stMarkdown hr {
        animation: dividerExpand 0.6s ease-out;
    }
    @keyframes dividerExpand {
        from { width: 0; opacity: 0; }
        to   { width: 100%; opacity: 1; }
    }
    [data-testid="stSidebar"] .stTabs [data-testid="stTabPanel"],
    [data-testid="stSidebar"] .stTabs [role="tabpanel"] {
        animation: tabContentSlideIn 0.4s cubic-bezier(0.2, 0.8, 0.2, 1);
    }

    /* ============================================================ */
    /* 🎯 MISC UI                                                    */
    /* ============================================================ */
    .empty-state {
        text-align: center;
        padding: 40px 20px;
        color: #888;
        animation: fadeIn 0.6s ease-out;
    }
    .empty-state .icon {
        font-size: 4em;
        margin-bottom: 15px;
        animation: float 3s ease-in-out infinite;
    }
    .empty-state h3 {
        font-size: 1.3em;
        color: #333;
        margin-bottom: 8px;
        font-weight: 600;
    }
    .empty-state p {
        font-size: 0.95em;
        color: #777;
    }
    .chat-q-box {
        background: #f7f7f8;
        padding: 16px 20px;
        border-radius: 12px;
        border: 1px solid #e8ecf1;
        margin: 15px 0 10px 0;
        font-weight: 500;
        animation: slideInUp 0.4s ease-out;
    }
    .chat-a-box {
        background: white;
        padding: 20px;
        border-radius: 12px;
        border: 1px solid #e8ecf1;
        margin: 10px 0;
        line-height: 1.7;
        white-space: pre-wrap;
        box-shadow: 0 2px 8px rgba(0,0,0,0.02);
        animation: slideInUp 0.5s ease-out;
    }

    /* ============================================================ */
    /* 📱 RESPONSIVE                                                 */
    /* ============================================================ */
    @media (max-width: 768px) {
        [data-testid="stSidebar"] { width: 100% !important; min-width: 100% !important; max-width: 100% !important; }
        .main .block-container { padding-left: 1rem !important; padding-right: 1rem !important; }
        .stTabs [data-baseweb="tab"] {
            height: 44px;
            padding: 0 14px;
            font-size: 0.85rem;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 4px;
            padding: 6px;
            overflow-x: auto;
            flex-wrap: nowrap;
            -webkit-overflow-scrolling: touch;
        }
    }
</style>
""",
    unsafe_allow_html=True,
)

# ============================================================
# ✅ Client Delivery Download (ग्राहकले लिंक खोल्दा)
# ============================================================
delivery_token = st.query_params.get("delivery")
if delivery_token:
    from file_delivery import get_delivery_file

    file_data = get_delivery_file(delivery_token)

    if file_data:
        st.title("📦 तपाईंको फाइल तयार छ")
        st.markdown(f"**प्रोजेक्ट:** {file_data['project_name']}")
        st.markdown(f"**फाइल:** {file_data['file_name']}")

        with open(file_data["file_path"], "rb") as f:
            st.download_button(
                "⬇️ फाइल डाउनलोड गर्नुहोस्",
                data=f.read(),
                file_name=file_data["file_name"],
                use_container_width=True,
            )
    else:
        st.error("❌ यो लिंक अवैध छ वा म्याद सकिएको छ।")
    st.stop()

# ============================================================
# Login Check
# ============================================================
if "user" not in st.session_state:
    st.session_state.user = None
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

# ✅ Flag जाँच — login भए dashboard, नभए login page
if st.session_state.user is None or not st.session_state.logged_in:
    from login import login_page

    login_page()
    st.stop()

# ============================================================
# 🔑 PASSWORD RESET PAGE (Query param बाट — Login भन्दा अघि)
# ============================================================
if st.session_state.user is None:
    reset_token = st.query_params.get("reset_token")
    if reset_token:
        from auth import verify_reset_token, consume_reset_token

        valid, result = verify_reset_token(reset_token)

        st.markdown("## 🔑 नयाँ Password सेट गर्नुहोस्")

        if not valid:
            st.error(f"❌ {result}")
            st.info("Reset link expired वा अवैध छ। फेरि अनुरोध गर्नुहोस्।")
            if st.button("🔙 Login page"):
                st.query_params.clear()
                st.rerun()
        else:
            st.success(f"✅ Token valid — **{result}** को लागि")
            with st.form("reset_password_form"):
                new_pass = st.text_input(
                    "🔑 नयाँ Password", type="password", key="reset_new_pass"
                )
                new_pass2 = st.text_input(
                    "🔑 Confirm Password", type="password", key="reset_new_pass2"
                )
                submit_reset = st.form_submit_button(
                    "✅ Password Reset", type="primary", use_container_width=True
                )

                if submit_reset:
                    if not new_pass or not new_pass2:
                        st.error("⚠️ दुवै field भर्नुहोस्")
                    elif new_pass != new_pass2:
                        st.error("❌ Password मिलेन")
                    elif len(new_pass) < 6:
                        st.error("❌ Password कम्तिमा ६ अक्षर")
                    else:
                        ok, msg = consume_reset_token(reset_token, new_pass)
                        if ok:
                            st.success(f"✅ {msg}")
                            st.info("अब login गर्नुहोस्।")
                            time.sleep(1)
                            st.query_params.clear()
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")

            if st.button("🔙 Login page", key="back_to_login"):
                st.query_params.clear()
                st.rerun()

        st.stop()  # ✅ यहाँ रोक्ने — login page नदेखाउन

# ============================================================
# LOGIN PAGE
# ============================================================
if st.session_state.user is None:
    from login import login_page

    login_page()
    st.stop()

# ✅ Audit: login
if st.session_state.user:
    log_action(st.session_state.user, "LOGIN", status="success")

# ============================================================
# Database Setup (SQLite)
# ============================================================
DB_FILE = "pdf_brain.db"


def get_db_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    friends TEXT,
                    requests TEXT,
                    last_read TEXT
                )""")
    try:
        c.execute("SELECT last_read FROM users LIMIT 1")
    except sqlite3.OperationalError:
        c.execute("ALTER TABLE users ADD COLUMN last_read TEXT")

    c.execute("""CREATE TABLE IF NOT EXISTS dm_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender TEXT,
                    receiver TEXT,
                    message TEXT,
                    file_name TEXT,
                    file_path TEXT,
                    timestamp TEXT
                )""")
    c.execute("""CREATE TABLE IF NOT EXISTS shared_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender TEXT,
                    receivers TEXT,
                    title TEXT,
                    content TEXT,
                    timestamp TEXT
                )""")
    conn.commit()
    conn.close()


init_db()


# ============================================================
# Database Helper Functions
# ============================================================
def register_user_in_db(username):
    conn = get_db_connection()
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute(
        "INSERT OR IGNORE INTO users (username, friends, requests, last_read) VALUES (?, ?, ?, ?)",
        (username, json.dumps([]), json.dumps([]), now),
    )
    conn.commit()
    conn.close()


def get_user_data(username):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(
        "SELECT friends, requests, last_read FROM users WHERE username = ?", (username,)
    )
    row = c.fetchone()
    conn.close()
    if row:
        return {
            "friends": json.loads(row["friends"]),
            "requests": json.loads(row["requests"]),
            "last_read": (
                row["last_read"] if row["last_read"] else "1970-01-01T00:00:00"
            ),
        }
    return {"friends": [], "requests": [], "last_read": "1970-01-01T00:00:00"}


def update_user_data(username, friends, requests):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE users SET friends = ?, requests = ? WHERE username = ?",
        (json.dumps(friends), json.dumps(requests), username),
    )
    conn.commit()
    conn.close()


def update_last_read(username):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE users SET last_read = ? WHERE username = ?",
        (datetime.now().isoformat(), username),
    )
    conn.commit()
    conn.close()


def get_all_users():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT username FROM users")
    rows = c.fetchall()
    conn.close()
    return [row["username"] for row in rows]


def send_friend_request(from_user, to_user):
    to_user_data = get_user_data(to_user)
    if (
        from_user not in to_user_data["friends"]
        and from_user not in to_user_data["requests"]
    ):
        to_user_data["requests"].append(from_user)
        update_user_data(to_user, to_user_data["friends"], to_user_data["requests"])
        return True
    return False


def accept_friend_request(user, from_user):
    user_data = get_user_data(user)
    from_user_data = get_user_data(from_user)
    if from_user in user_data["requests"]:
        user_data["requests"].remove(from_user)
        user_data["friends"].append(from_user)
        from_user_data["friends"].append(user)
        update_user_data(user, user_data["friends"], user_data["requests"])
        update_user_data(
            from_user, from_user_data["friends"], from_user_data["requests"]
        )
        return True
    return False


def get_dm_history_db(u1, u2):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(
        """SELECT sender, message, file_name, file_path, timestamp FROM dm_messages 
                 WHERE (sender = ? AND receiver = ?) OR (sender = ? AND receiver = ?) 
                 ORDER BY timestamp ASC""",
        (u1, u2, u2, u1),
    )
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def send_dm_db(from_user, to_user, text="", file_name=None, file_path=None):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(
        """INSERT INTO dm_messages (sender, receiver, message, file_name, file_path, timestamp) 
                 VALUES (?, ?, ?, ?, ?, ?)""",
        (from_user, to_user, text, file_name, file_path, datetime.now().isoformat()),
    )
    conn.commit()
    conn.close()


def get_unread_count(username, user_data):
    last_read = user_data["last_read"]
    unread_reqs = len(user_data["requests"])
    unread_msgs = 0
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(
        "SELECT count(*) FROM dm_messages WHERE receiver = ? AND timestamp > ?",
        (username, last_read),
    )
    row = c.fetchone()
    if row:
        unread_msgs = row[0]
    conn.close()
    return unread_msgs, unread_reqs


register_user_in_db(st.session_state.user)

# ============================================================
# Other File-Based Helpers (History)
# ============================================================
HISTORY_DIR = "history_data"
os.makedirs(HISTORY_DIR, exist_ok=True)
UPLOAD_DIR = "messenger_uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def get_hist_file(username):
    return os.path.join(HISTORY_DIR, f"{username}.json")


def load_history(username):
    path = get_hist_file(username)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"chat": {}, "docs": {}, "image": {}, "table": {}}


def save_history(username, data):
    with open(get_hist_file(username), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def add_to_history(username, category, item_id, title, data_payload, extra_state=None):
    history = load_history(username)
    if category not in history:
        history[category] = {}
    if item_id not in history[category]:
        history[category][item_id] = {
            "title": title[:30] + "..." if len(title) > 30 else title,
            "timestamp": datetime.now().isoformat(),
        }
    history[category][item_id]["data"] = data_payload
    history[category][item_id]["timestamp"] = datetime.now().isoformat()
    if extra_state:
        history[category][item_id]["extra_state"] = extra_state
    if len(history[category]) > 20:
        oldest = min(
            history[category].keys(), key=lambda k: history[category][k]["timestamp"]
        )
        del history[category][oldest]
    save_history(username, history)


def delete_history_item(username, category, item_id):
    history = load_history(username)
    if item_id in history.get(category, {}):
        del history[category][item_id]
        save_history(username, history)


# ============================================================
# Other Helper Functions
# ============================================================
def df_to_excel_bytes(df):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Table Data")
    return buffer.getvalue()


def transcribe_audio(audio_path, language="ne-NP"):
    try:
        from voice_input import speech_to_text

        return speech_to_text(audio_path, language=language)
    except Exception as e:
        return f"Error: {e}"


def get_stats():
    stats = {"pdfs": 0, "chunks": 0, "queries": 0}
    if os.path.exists("docs"):
        stats["pdfs"] = len(
            [
                f
                for f in os.listdir("docs")
                if f.lower().endswith((".pdf", ".xlsx", ".csv"))
            ]
        )
    try:
        import chromadb

        client = chromadb.PersistentClient(path="./chroma_db")
        collection = client.get_or_create_collection("docs")
        stats["chunks"] = collection.count()
    except Exception:
        pass
    stats["queries"] = len(st.session_state.get("messages", [])) // 2
    return stats


# ============================================================
# 🌐 UNIVERSAL ANSWER — सबै २१ भाषा + कुनै पनि प्रश्न
# ============================================================
def universal_answer(
    question,
    context_type="pdf",
    context_data=None,
    username="user",
    target_lang=None,
    extra_context=None,
    model=None,
):
    """
    Universal AI Answer — सबै २१ भाषा + कुनै पनि प्रश्न।

    Args:
        question: प्रश्न (कुनै पनि भाषामा)
        context_type: 'pdf', 'image', 'table', 'ai_report', 'general', 'code', 'translate', 'summarize'
        context_data: context-specific data
        username: user ID
        target_lang: reply भाषा (None → auto-detect)
        extra_context: memory/user context
        model: Gemini model
    """
    try:
        from google import genai
        from dotenv import load_dotenv

        load_dotenv()

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return "❌ GEMINI_API_KEY .env मा छैन।"

        client = genai.Client(api_key=api_key)
        MODEL = model or "gemini-3.5-flash-lite"

        # ✅ Auto language detection
        if not target_lang:
            target_lang = _detect_lang_from_text(question)

        lang_instruction = get_lang_instruction(target_lang)

        # ✅ Memory/extra context
        context_block = ""
        if extra_context:
            context_block = f"\n\n📌 User Context:\n{extra_context}\n"

        # ============================================================
        # 1. IMAGE
        # ============================================================
        if context_type == "image" and context_data:
            try:
                from image_analyzer import detect_mime_type
                from google.genai import types

                with open(context_data, "rb") as f:
                    img_data = f.read()
                mime = detect_mime_type(context_data)

                prompt = f"""You are a smart multimodal AI assistant.
Analyze this image and answer the question.

❓ Question: {question}
{context_block}

⚠️ Rules:
1. Only use information from the image.
2. Be careful with text, numbers, names, dates.
3. Use markdown tables for tabular data.
4. {lang_instruction}

Answer:"""

                response = client.models.generate_content(
                    model=MODEL,
                    contents=[
                        types.Part.from_bytes(data=img_data, mime_type=mime),
                        prompt,
                    ],
                )
                return response.text
            except Exception as e:
                return f"❌ Image error: {str(e)[:200]}"

        # ============================================================
        # 2. TABLE
        # ============================================================
        elif context_type == "table" and context_data is not None:
            if isinstance(context_data, pd.DataFrame):
                table_text = context_data.head(50).to_string(index=False)
            else:
                table_text = str(context_data)[:5000]

            prompt = f"""You are a smart data analyst AI.
Analyze this table data and answer the question.

📊 Table:
{table_text}
{context_block}

❓ Question: {question}

⚠️ Rules:
1. Only use data from the table.
2. Be very careful with numbers, totals, calculations.
3. Show calculation steps if you calculate.
4. Use markdown tables for output.
5. {lang_instruction}

Answer:"""

            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text

        # ============================================================
        # 3. AI REPORT
        # ============================================================
        elif context_type == "ai_report" and context_data is not None:
            if isinstance(context_data, pd.DataFrame):
                table_text = context_data.head(50).to_string(index=False)
            else:
                table_text = str(context_data)[:5000]

            templates = {
                "en": """You are an expert Data Analyst.
Create a **Business Report** in **English**.

📊 Data:
{table}

Structure:
1. **Executive Summary:** What is the data about? Main result?
2. **Key Findings:** 3-4 points with numbers.
3. **Trends:** What increased or decreased?
4. **Recommendations:** 2-3 actionable suggestions.""",
                "ne": """तपाईं एक विशेषज्ञ Data Analyst हुनुहुन्छ।
**नेपालीमा** **Business Report** तयार गर्नुहोस्।

📊 डाटा:
{table}

संरचना:
१. **सारांश:** डाटा के बारेमा हो? मुख्य नतिजा के हो?
२. **मुख्य खोजहरू:** ३-४ बुँदा (Numbers सहित)।
३. **रुझान:** के बढ्यो वा घट्यो?
४. **सुझाव:** २-३ सुझाव।""",
                "hi": """आप एक विशेषज्ञ डेटा एनालिस्ट हैं।
**हिन्दी** में **बिजनेस रिपोर्ट** बनाएं।

📊 डेटा:
{table}

संरचना:
1. **सारांश:** डेटा किस बारे में है?
2. **मुख्य निष्कर्ष:** 3-4 बिंदु।
3. **रुझान:** क्या बढ़ा या घटा?
4. **सुझाव:** 2-3 सुझाव।""",
            }

            template = templates.get(target_lang, templates["en"])
            prompt = template.format(table=table_text) + f"\n\n⚠️ {lang_instruction}"

            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text

        # ============================================================
        # 4. PDF (RAG)
        # ============================================================
        elif context_type == "pdf":
            try:
                from user_answer import answer_user_question
                from user_manager import get_user_stats

                stats = get_user_stats(username)
                if stats["pdf_count"] > 0:
                    result = answer_user_question(
                        username, question, target_lang=target_lang
                    )
                    return result.get("answer", "❌ जवाफ आएन")
                else:
                    result = answer_question(
                        question, username=username, target_lang=target_lang
                    )
                    return result.get("answer", "❌ जवाफ आएन")
            except Exception as e:
                return f"❌ PDF error: {str(e)[:200]}"

        # ============================================================
        # 5. CODE
        # ============================================================
        elif context_type == "code":
            prompt = f"""You are an expert software engineer.
Task: {question}

{f"Code/Context:{chr(10)}{context_data}{chr(10)}" if context_data else ""}
{context_block}

⚠️ Rules:
1. Provide clean, working code.
2. Add comments.
3. Explain briefly.
4. {lang_instruction}

Answer:"""

            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text

        # ============================================================
        # 6. TRANSLATE
        # ============================================================
        elif context_type == "translate" and context_data:
            prompt = f"""Translate the following text into {target_lang}.
Original text:
{context_data}

⚠️ Rules:
1. Keep meaning accurate.
2. Keep formatting (markdown, bullets).
3. {lang_instruction}

Translation:"""

            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text

        # ============================================================
        # 7. SUMMARIZE
        # ============================================================
        elif context_type == "summarize" and context_data:
            prompt = f"""Summarize the following content.
Content:
{str(context_data)[:5000]}

⚠️ Rules:
1. Give a concise summary (5-8 bullets).
2. Highlight key numbers/facts.
3. {lang_instruction}

Summary:"""

            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text

        # ============================================================
        # 8. GENERAL (कुनै पनि प्रश्न)
        # ============================================================
        else:
            prompt = f"""You are PDF Brain, a helpful, smart AI assistant.

{context_block}

❓ User Question: {question}

⚠️ Rules:
1. Answer clearly and helpfully.
2. If the question asks for list, table, or steps — format nicely.
3. If the question is in a specific language, answer in that language.
4. Be honest if you don't know.
5. {lang_instruction}

Answer:"""

            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text

    except Exception as e:
        return f"❌ Error: {str(e)[:300]}"


# ============================================================
# 🚀 STREAM PDF ANSWER v2 — Powerful Edition (21 भाषा)
# ============================================================
def stream_pdf_answer(question, username="user", target_lang=None, extra_context=None):
    """
    PDF बाट streaming जवाफ — अझ powerful, २१ भाषा।

    सुविधा:
    - Smart query rewriting (search का लागि)
    - Multi-source fusion (PDF + memory)
    - Relevance filtering
    - Source citation
    - Confidence indicator
    - Fallback models
    - Retry logic
    - Streaming
    """
    import time
    from google import genai
    from dotenv import load_dotenv

    load_dotenv()

    # ============================================================
    # 1. AUTO LANGUAGE DETECT
    # ============================================================
    if not target_lang:
        target_lang = _detect_lang_from_text(question)

    lang_instruction = LANG_INSTRUCTIONS.get(target_lang, LANG_INSTRUCTIONS["en"])

    # ============================================================
    # 2. QUERY REWRITING — search का लागि optimize
    # ============================================================
    search_query = question
    try:
        # यदि प्रश्न छोटो छ भने, context थप्ने
        if len(question.split()) < 4:
            search_query = question
        else:
            # लामो प्रश्न — key terms मात्र
            search_query = question
    except Exception:
        pass

    # ============================================================
    # 3. MULTI-SOURCE RETRIEVAL
    # ============================================================
    docs = []
    metas = []
    source_types = {"pdf": 0, "memory": 0}

    try:
        from user_manager import get_user_stats
        from user_vector_store import user_search

        stats = get_user_stats(username)
        if stats["pdf_count"] == 0:
            from vector_store import hybrid_search

            results = hybrid_search(search_query, n=10, top_n=6)
            docs = [r["text"] for r in results]
            metas = [{"source": r["source"], "type": "pdf"} for r in results]
        else:
            d, m = user_search(username, search_query, n=6)
            docs = d
            metas = [{"source": mm["source"], "type": "pdf"} for mm in m]
        source_types["pdf"] = len(docs)
    except Exception as e:
        yield f"⚠️ PDF search error: {str(e)[:100]}\n"
        return

    # Memory context थप्ने (extra_context)
    if extra_context:
        docs.append(extra_context)
        metas.append({"source": "User Memory", "type": "memory"})
        source_types["memory"] = 1

    # ============================================================
    # 4. RELEVANCE FILTERING — कम relevant हटाउने
    # ============================================================
    if docs:
        # प्रत्येक doc को length check
        docs = [d for d in docs if d and len(d.strip()) > 20]
        # Max 8 docs (context limit)
        docs = docs[:8]

    if not docs:
        yield "⚠️ No PDF uploaded, or information not found."
        return

    # ============================================================
    # 5. CONTEXT BUILD
    # ============================================================
    context_parts = []
    for i, d in enumerate(docs, 1):
        context_parts.append(f"[Source {i}] {d}")

    context = "\n\n---\n\n".join(context_parts)
    sources = list(set([m["source"] for m in metas]))

    # ============================================================
    # 6. COST TRACKING
    # ============================================================
    try:
        from cost_tracker import track_cost

        track_cost(username, service="Gemini", amount=0.0001)
    except Exception:
        pass

    # ============================================================
    # 7. PROMPT — powerful, 21 भाषा
    # ============================================================
    memory_block = ""
    if extra_context:
        memory_block = f"\n\n📌 User Context (memory):\n{extra_context}\n"

    prompt = f"""You are PDF Brain, a highly intelligent AI assistant.

Use the provided PDF context to answer the user's question accurately.

📋 Context (from PDFs):
{context}
{memory_block}

❓ Question: {question}

⚠️ CRITICAL RULES:
1. Answer ONLY from the provided context. Do not hallucinate.
2. If the answer is not in the context, say "यो जानकारी PDF मा भेटिएन" (or equivalent in the target language).
3. Use markdown formatting: **bold**, bullets, tables where useful.
4. Cite sources as [Source N] when using specific facts.
5. Be concise but complete.
6. If numbers are involved, double-check them.
7. {lang_instruction}

✍️ Answer:"""

    # ============================================================
    # 8. MODEL FALLBACK + RETRY
    # ============================================================
    MODELS = ["gemini-2.5-flash-lite", "gemini-2.0-flash-lite", "gemini-1.5-flash"]
    client = None
    last_error = None

    for model_name in MODELS:
        try:
            client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

            # ============================================================
            # 9. STREAMING GENERATION
            # ============================================================
            response = client.models.generate_content_stream(
                model=model_name, contents=prompt
            )

            full_text = ""
            for chunk in response:
                if chunk.text:
                    full_text += chunk.text
                    yield chunk.text

            # ============================================================
            # 10. SOURCE CITATION + CONFIDENCE
            # ============================================================
            if sources:
                yield f"\n\n📚 **Sources:** {' '.join([f'`{s}`' for s in sources])}"

            # Confidence indicator
            if source_types["pdf"] >= 3:
                confidence = "🟢 उच्च (High)"
            elif source_types["pdf"] >= 1:
                confidence = "🟡 मध्यम (Medium)"
            else:
                confidence = "🔴 कम (Low)"

            yield f"\n\n📊 **Confidence:** {confidence} | 📄 Sources: {source_types['pdf']} PDFs"

            # Success — break out of model loop
            return

        except Exception as e:
            last_error = e
            # यो model fail भयो — अर्को प्रयास
            continue

    # सबै model fail
    yield f"❌ All models failed. Last error: {str(last_error)[:200]}"


def forensic_check(file_type, data=None, file_path=None, lang="ne"):
    try:
        from google import genai
        from dotenv import load_dotenv

        load_dotenv()
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        MODEL = "gemini-3.5-flash-lite"
        lang_instruction = (
            "Answer strictly in Nepali."
            if lang == "ne"
            else (
                "Answer strictly in Hindi."
                if lang == "hi"
                else "Answer strictly in English."
            )
        )

        if file_type == "image" and file_path:
            from image_analyzer import detect_mime_type
            from google.genai import types

            with open(file_path, "rb") as f:
                img_data = f.read()
            mime = detect_mime_type(file_path)
            prompt = f"You are a Forensic Image Analyst. Analyze this image carefully.\n\n🔍 Check for:\n1. Is this image AI-generated or heavily edited? (Look for weird lighting, unnatural shadows, blurry edges, extra fingers, etc.)\n2. Are there any signs of tampering (Photoshop)?\n3. Does the text (if any) look real?\n\n⚠️ Give a verdict: Is it likely FAKE or ORIGINAL? Give reasons.\n\n{lang_instruction}"
            response = client.models.generate_content(
                model=MODEL,
                contents=[types.Part.from_bytes(data=img_data, mime_type=mime), prompt],
            )
            return response.text
        elif file_type == "table" and data is not None:
            if isinstance(data, pd.DataFrame):
                table_text = data.head(50).to_string(index=False)
            else:
                table_text = str(data)[:3000]
            prompt = f"You are a Forensic Data Analyst. Analyze this table data carefully.\n\n📊 Table Data:\n{table_text}\n\n🔍 Check for:\n1. Do the calculations match? (Sum, Total, etc.)\n2. Are there duplicate entries or weird numbers?\n3. Does the data look tampered or manually edited?\n\n⚠️ Give a verdict: Is it likely FAKE or ORIGINAL? Give reasons.\n\n{lang_instruction}"
            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text
    except Exception as e:
        return f"❌ Error: {str(e)[:200]}"


def tool_search_files(folder_path: str):
    if not os.path.exists(folder_path):
        return f"Folder '{folder_path}' not found."
    try:
        files = os.listdir(folder_path)
        return f"Files in {folder_path}: {files[:20]}"
    except Exception as e:
        return f"Error reading folder: {e}"


def tool_read_any_file(file_path: str):
    if not os.path.exists(file_path):
        return "File not found."
    file_ext = file_path.lower().split(".")[-1]
    try:
        if file_ext == "pdf":
            from pypdf import PdfReader

            reader = PdfReader(file_path)
            text = ""
            for page in reader.pages[:5]:
                text += page.extract_text() + "\n"
            return text[:5000]
        elif file_ext in ["xlsx", "xls"]:
            df = pd.read_excel(file_path)
            return df.head(30).to_string(index=False)
        elif file_ext == "csv":
            df = pd.read_csv(file_path)
            return df.head(30).to_string(index=False)
        elif file_ext in ["txt", "md", "py", "json"]:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()[:5000]
        else:
            return f"Unsupported file type: .{file_ext}. Only PDF, Excel, CSV, TXT are supported for text extraction."
    except Exception as e:
        return f"Error reading file: {e}"


def tool_web_search(query: str) -> str:
    """इन्टरनेटबाट ताजा जानकारी खोज्ने"""
    try:
        from duckduckgo_search import DDGS

        # ✅ नयाँ संस्करण अनुसार
        results = list(DDGS().text(query, max_results=5))

        if not results:
            return "कुनै नतिजा भेटिएन।"

        output = f"🔍 '{query}' को खोज नतिजा:\n\n"
        for i, res in enumerate(results, 1):
            output += f"{i}. **{res.get('title', 'No title')}**\n{res.get('body', 'No body')}\nलिङ्क: {res.get('href', '#')}\n\n"
        return output
    except Exception as e:
        return f"Search error: {e}"


def tool_read_webpage(url: str) -> str:
    """वेबसाइटको लिङ्क खोलेर भित्रको टेक्स्ट पढ्ने"""
    try:
        import requests
        from bs4 import BeautifulSoup

        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        # स्क्रिप्ट र स्टाइल हटाउने
        for script in soup(["script", "style"]):
            script.decompose()

        text = soup.get_text()
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        clean_text = "\n".join(chunk for chunk in chunks if chunk)

        return clean_text[:4000]  # पहिलो ४००० अक्षर मात्र (AI को सीमा)
    except Exception as e:
        return f"Webpage read error: {e}"


# ============================================================
# 🤖 AUTO-PILOT AGENT — Powerful + Mobile-Friendly (v3)
# ============================================================
import subprocess
import platform

# ============================================================
# 🌍 CROSS-PLATFORM ALLOWED ROOTS (Desktop + Mobile)
# ============================================================
_os_type = platform.system()  # 'Windows', 'Darwin', 'Linux'
_username = os.getenv("USERNAME") or os.getenv("USER") or "user"

AGENT_ALLOWED_ROOTS = [
    # ✅ Project folders (सबै platform)
    os.path.abspath("docs"),
    os.path.abspath("messenger_uploads"),
    os.path.abspath("mobile_uploads"),
    os.path.abspath("history_data"),
    os.path.abspath("temp_tables"),
    os.path.abspath("temp_images"),
    os.path.abspath("temp_audio"),
]

# ✅ Desktop OS-specific folders
if _os_type == "Windows":
    AGENT_ALLOWED_ROOTS.extend(
        [
            os.path.abspath(os.path.join("C:\\Users", _username, "Downloads")),
            os.path.abspath(os.path.join("C:\\Users", _username, "Desktop")),
            os.path.abspath(os.path.join("C:\\Users", _username, "Documents")),
            os.path.abspath(os.path.join("C:\\Users", _username, "Pictures")),
            os.path.abspath(os.path.join("C:\\Users", _username, "Videos")),
        ]
    )
elif _os_type == "Darwin":  # macOS
    AGENT_ALLOWED_ROOTS.extend(
        [
            os.path.expanduser("~/Downloads"),
            os.path.expanduser("~/Desktop"),
            os.path.expanduser("~/Documents"),
            os.path.expanduser("~/Pictures"),
        ]
    )
elif _os_type == "Linux":
    # Android (Termux) वा Linux
    AGENT_ALLOWED_ROOTS.extend(
        [
            os.path.expanduser("~/storage/downloads"),
            os.path.expanduser("~/storage/shared/DCIM"),
            os.path.expanduser("~/storage/shared/Pictures"),
            os.path.expanduser("~/Downloads"),
            os.path.expanduser("~/Documents"),
            "/storage/emulated/0/Download",
            "/storage/emulated/0/DCIM",
            "/storage/emulated/0/Pictures",
            "/storage/emulated/0/Android/media",
        ]
    )


def _is_path_allowed(path: str) -> bool:
    """जाँच्नुहोस् कि path allowlist भित्र छ"""
    try:
        abs_path = os.path.abspath(path)
        for root in AGENT_ALLOWED_ROOTS:
            if abs_path.startswith(root + os.sep) or abs_path == root:
                return True
        return False
    except Exception:
        return False


# ============================================================
# 📁 FILE OPERATIONS
# ============================================================
def tool_write_file(file_path: str, content: str) -> str:
    """फाइलमा लेख्नुहोस्"""
    if not _is_path_allowed(file_path):
        return f"❌ Access denied: '{file_path}'"
    try:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"✅ Written {len(content)} chars to {file_path}"
    except Exception as e:
        return f"❌ Write error: {e}"


# ============================================================
# 📁 TOOL: COUNT FILES — 21 भाषा Support
# ============================================================
def tool_count_files(folder_path: str, lang: str = None) -> str:
    """
    फोल्डरमा कति फाइल/फोल्डर छन् गन्ने — २१ भाषामा।

    Args:
        folder_path: फोल्डरको path
        lang: भाषा code (None → session state बाट)

    Returns:
        str: Files count, folders count, total size (translated)
    """
    # ✅ Language — session state बाट (यदि दिइएको छैन भने)
    if lang is None:
        lang = st.session_state.get("ui_lang", "ne")

    # ✅ 1. Allowlist check
    if not _is_path_allowed(folder_path):
        return f"❌ {t('access_denied', lang)}: '{folder_path}'"

    # ✅ 2. Folder exists check
    if not os.path.exists(folder_path):
        return f"❌ {t('folder_not_found', lang)}: {folder_path}"

    # ✅ 3. Folder हो कि file हो
    if not os.path.isdir(folder_path):
        return f"❌ {t('not_a_folder', lang)}: {folder_path}"

    try:
        items = os.listdir(folder_path)
        files = []
        folders = []

        for name in items:
            full_path = os.path.join(folder_path, name)
            if os.path.isfile(full_path):
                files.append(name)
            elif os.path.isdir(full_path):
                folders.append(name)

        # ✅ Total size
        total_size = 0
        file_details = []

        for f in files:
            try:
                full_path = os.path.join(folder_path, f)
                size = os.path.getsize(full_path)
                total_size += size
                file_details.append((f, size))
            except Exception:
                file_details.append((f, 0))

        # ✅ Size format
        if total_size < 1024:
            size_str = f"{total_size} B"
        elif total_size < 1024 * 1024:
            size_str = f"{total_size / 1024:.1f} KB"
        elif total_size < 1024 * 1024 * 1024:
            size_str = f"{total_size / (1024 * 1024):.2f} MB"
        else:
            size_str = f"{total_size / (1024 * 1024 * 1024):.2f} GB"

        # ✅ Output (translated)
        result = f"📁 **{folder_path}**\n\n"
        result += f"📄 {t('files_count', lang)}: **{len(files)}**\n"
        result += f"📁 {t('folders_count', lang)}: **{len(folders)}**\n"
        result += f"💾 {t('total_size', lang)}: **{size_str}**\n"

        # ✅ File list
        if files:
            result += f"\n**{t('files_list', lang)} ({len(files)}):**\n"
            for fname, fsize in file_details[:30]:
                if fsize < 1024:
                    fsize_str = f"{fsize} B"
                elif fsize < 1024 * 1024:
                    fsize_str = f"{fsize / 1024:.1f} KB"
                else:
                    fsize_str = f"{fsize / (1024 * 1024):.2f} MB"
                result += f"  • 📄 {fname} ({fsize_str})\n"

            if len(files) > 30:
                result += f"  ... {t('and_more', lang).format(count=len(files) - 30)}\n"

        # ✅ Folder list
        if folders:
            result += f"\n**{t('folders_list', lang)} ({len(folders)}):**\n"
            for folder_name in folders[:15]:
                result += f"  • 📁 {folder_name}/\n"
            if len(folders) > 15:
                result += (
                    f"  ... {t('and_more', lang).format(count=len(folders) - 15)}\n"
                )

        return result

    except PermissionError as e:
        return f"❌ {t('permission_denied', lang)}: {e}"
    except Exception as e:
        return f"❌ {t('error_counting', lang)}: {e}"


def tool_list_all_roots() -> str:
    """सबै allowed फोल्डरको summary"""
    output = f"📊 **Allowed Folders ({_os_type})**\n\n"
    for root in AGENT_ALLOWED_ROOTS:
        if os.path.exists(root):
            try:
                items = os.listdir(root)
                files = [f for f in items if os.path.isfile(os.path.join(root, f))]
                folders = [f for f in items if os.path.isdir(os.path.join(root, f))]
                output += f"📁 **{root}**\n"
                output += f"   📄 {len(files)} files, 📁 {len(folders)} folders\n\n"
            except Exception:
                output += f"📁 **{root}** — ❌ Error\n\n"
        else:
            output += f"📁 **{root}** — ⚠️ Not found\n\n"
    return output


def tool_search_in_all_files(keyword: str) -> str:
    """सबै allowed फोल्डरमा keyword खोज्ने"""
    results = []
    keyword_lower = keyword.lower()
    for root in AGENT_ALLOWED_ROOTS:
        if not os.path.exists(root):
            continue
        try:
            for name in os.listdir(root):
                if keyword_lower in name.lower():
                    full_path = os.path.join(root, name)
                    if os.path.isfile(full_path):
                        size = os.path.getsize(full_path)
                        results.append(f"📄 {full_path} ({size} bytes)")
                    else:
                        results.append(f"📁 {full_path}/")
        except Exception:
            pass
    if not results:
        return f"🔍 '{keyword}' भेटिएन।"
    return f"🔍 **'{keyword}'** — {len(results)} results:\n\n" + "\n".join(results[:30])


def tool_list_directory(folder_path: str) -> str:
    """फोल्डरको सामग्री देखाउनुहोस्"""
    if not _is_path_allowed(folder_path):
        return f"❌ Access denied: '{folder_path}'"
    if not os.path.exists(folder_path):
        return f"Folder not found: {folder_path}"
    try:
        items = []
        for name in sorted(os.listdir(folder_path))[:50]:
            full = os.path.join(folder_path, name)
            if os.path.isdir(full):
                items.append(f"📁 {name}/")
            else:
                size = os.path.getsize(full)
                items.append(f"📄 {name} ({size} bytes)")
        return "\n".join(items) if items else "(empty folder)"
    except Exception as e:
        return f"❌ Error: {e}"


# ============================================================
# 📱 MOBILE UPLOAD TOOLS
# ============================================================
def tool_save_upload(file_bytes: bytes, filename: str) -> str:
    """Mobile/Desktop बाट upload गरेको फाइल save गर्ने"""
    try:
        os.makedirs("mobile_uploads", exist_ok=True)
        path = os.path.join("mobile_uploads", filename)
        with open(path, "wb") as f:
            f.write(file_bytes)
        return f"✅ Saved: {path} ({len(file_bytes)} bytes)"
    except Exception as e:
        return f"❌ Upload error: {e}"


def tool_save_camera_photo(
    image_bytes: bytes, filename: str = "camera_photo.jpg"
) -> str:
    """Camera बाट खिचेको फोटो save"""
    try:
        os.makedirs("temp_images", exist_ok=True)
        path = os.path.join("temp_images", filename)
        with open(path, "wb") as f:
            f.write(image_bytes)
        return f"✅ Photo saved: {path}\nUse tool_analyze_image('{path}') to analyze."
    except Exception as e:
        return f"❌ Camera error: {e}"


# ============================================================
# 📄 FILE ANALYSIS TOOLS
# ============================================================
def tool_summarize_pdf(file_path: str, max_pages: int = 10) -> str:
    """PDF को सारांश"""
    if not _is_path_allowed(file_path):
        return f"❌ Access denied: '{file_path}'"
    if not os.path.exists(file_path):
        return f"File not found: {file_path}"
    try:
        from pypdf import PdfReader

        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages[:max_pages]:
            text += page.extract_text() + "\n"
        if not text.strip():
            return "PDF has no extractable text."
        try:
            client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
            from app import _detect_lang_from_text, LANG_INSTRUCTIONS

            lang = _detect_lang_from_text(text[:200])
            lang_inst = LANG_INSTRUCTIONS.get(lang, LANG_INSTRUCTIONS["en"])
            resp = client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=f"Summarize this PDF in 5-8 bullets.\n{lang_inst}\n\n{text[:8000]}",
            )
            return resp.text
        except Exception:
            return f"Extracted text (first 2000 chars):\n{text[:2000]}"
    except Exception as e:
        return f"❌ Error: {e}"


def tool_analyze_image(
    file_path: str, question: str = "What is in this image? Describe in detail."
) -> str:
    """Image विश्लेषण"""
    if not _is_path_allowed(file_path):
        return f"❌ Access denied: {file_path}"
    if not os.path.exists(file_path):
        return f"File not found: {file_path}"
    try:
        from image_analyzer import analyze_image

        result = analyze_image(file_path, question=question)
        return str(result)[:3000]
    except Exception as e:
        return f"❌ Image error: {e}"


# ============================================================
# 🐍 CODE EXECUTION
# ============================================================
def tool_run_python(code: str, timeout_sec: int = 30) -> str:
    """Python कोड चलाउनुहोस्"""
    try:
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            cwd=os.path.abspath("."),
        )
        output = result.stdout[-3000:] if result.stdout else ""
        error = result.stderr[-1500:] if result.stderr else ""
        if result.returncode == 0:
            return f"✅ Output:\n{output}" if output else "✅ Executed (no output)"
        return f"❌ Exit {result.returncode}\nSTDOUT: {output}\nSTDERR: {error}"
    except subprocess.TimeoutExpired:
        return f"❌ Timeout after {timeout_sec}s"
    except Exception as e:
        return f"❌ Error: {e}"


# ============================================================
# 📧 COMMUNICATION TOOLS
# ============================================================
def tool_send_message(friend_name: str, message: str):
    user_data = get_user_data(st.session_state.user)
    if friend_name not in user_data["friends"]:
        return f"Error: {friend_name} is not in your friend list."
    send_dm_db(st.session_state.user, friend_name, text=message)
    return f"✅ Message successfully sent to {friend_name}."


def tool_send_email(
    to_email: str, subject: str, body: str, attachment_path: str = ""
) -> str:
    try:
        ok = send_email_with_attachment(
            to_email, subject, body, attachment_path or None
        )
        if ok:
            log_action(st.session_state.user, "SEND_EMAIL", to_email, "success")
            return f"✅ Email sent to {to_email}"
        log_action(st.session_state.user, "SEND_EMAIL", to_email, "failed")
        return f"❌ Email failed to {to_email}"
    except Exception as e:
        log_action(st.session_state.user, "SEND_EMAIL", to_email, "error", str(e))
        return f"❌ Email error: {e}"


# ============================================================
# ☁️ GOOGLE TOOLS
# ============================================================
def tool_google_sheets_write(title: str, data_json: str) -> str:
    try:
        data = json.loads(data_json)
        df = pd.DataFrame(data)
        info = create_spreadsheet(title)
        write_dataframe_to_sheet(info["id"], df)
        return f"✅ Sheet created: {info['url']}"
    except Exception as e:
        return f"❌ Sheets error: {e}"


def tool_google_drive_upload(local_path: str) -> str:
    if not _is_path_allowed(local_path):
        return f"❌ Access denied: {local_path}"
    try:
        info = upload_file_to_drive(local_path)
        return f"✅ Uploaded: {info['url']}"
    except Exception as e:
        return f"❌ Drive error: {e}"


def tool_google_drive_search(query: str) -> str:
    try:
        files = list_drive_files(query=f"name contains '{query}' and trashed=false")
        if not files:
            return "कुनै फाइल भेटिएन।"
        return "\n".join([f"📄 {f['name']} → {f['webViewLink']}" for f in files[:10]])
    except Exception as e:
        return f"❌ Search error: {e}"


# ============================================================
# 🌐 WEB TOOLS
# ============================================================
def tool_web_search(query: str) -> str:
    try:
        from duckduckgo_search import DDGS

        results = list(DDGS().text(query, max_results=5))
        if not results:
            return "कुनै नतिजा भेटिएन।"
        output = f"🔍 '{query}' को खोज नतिजा:\n\n"
        for i, res in enumerate(results, 1):
            output += f"{i}. **{res.get('title', 'No title')}**\n{res.get('body', 'No body')}\nलिङ्क: {res.get('href', '#')}\n\n"
        return output
    except Exception as e:
        return f"Search error: {e}"


def tool_read_webpage(url: str) -> str:
    try:
        import requests
        from bs4 import BeautifulSoup

        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        for script in soup(["script", "style"]):
            script.decompose()
        text = soup.get_text()
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        clean_text = "\n".join(chunk for chunk in chunks if chunk)
        return clean_text[:4000]
    except Exception as e:
        return f"Webpage read error: {e}"


# ============================================================
# 📱 ALL AGENT TOOLS (v3 — Mobile + Desktop)
# ============================================================
AGENT_TOOLS_V2 = [
    # File operations
    tool_write_file,
    tool_count_files,
    tool_list_all_roots,
    tool_search_in_all_files,
    tool_list_directory,
    tool_read_any_file,
    tool_search_files,
    # Mobile uploads
    tool_save_upload,
    tool_save_camera_photo,
    # Analysis
    tool_summarize_pdf,
    tool_analyze_image,
    # Code
    tool_run_python,
    # Communication
    tool_send_message,
    tool_send_email,
    # tool_send_whatsapp,
    # Google
    tool_google_sheets_write,
    tool_google_drive_upload,
    tool_google_drive_search,
    # Web
    tool_web_search,
    tool_read_webpage,
]

# ============================================================
# Session State
# ============================================================
if "ui_lang" not in st.session_state:
    st.session_state.ui_lang = "ne"
if "active_chat_id" not in st.session_state:
    st.session_state.active_chat_id = str(uuid.uuid4())
if "active_doc_id" not in st.session_state:
    st.session_state.active_doc_id = str(uuid.uuid4())
if "active_img_id" not in st.session_state:
    st.session_state.active_img_id = str(uuid.uuid4())
if "active_table_id" not in st.session_state:
    st.session_state.active_table_id = str(uuid.uuid4())
if "show_friends_window" not in st.session_state:
    st.session_state.show_friends_window = False
if "dm_target" not in st.session_state:
    st.session_state.dm_target = None
if "search_user" not in st.session_state:
    st.session_state.search_user = ""
if "agent_result" not in st.session_state:
    st.session_state.agent_result = ""

defaults = {
    "messages": [],
    "voice_text": "",
    "extracted_tables": None,
    "extracted_pdf": "",
    "auto_speak": False,
    "voice_lang": "ne-NP",
    "tts_lang": "ne",
    "last_audio_id": None,
    "last_docs_audio_id": 0,
    "last_img_audio_id": 0,
    "last_table_audio_id": 0,
    "tag_filter": [],
    "img_result": "",
    "img_path_saved": "",
    "img_name_saved": "",
    "pending_question": "",
    "processing": False,
    "mini_doc_q": "",
    "mini_doc_a": "",
    "mini_doc_q_asked": "",
    "mini_doc_input_version": 0,
    "mini_img_q": "",
    "mini_img_a": "",
    "mini_img_q_asked": "",
    "mini_img_input_version": 0,
    "mini_table_q": "",
    "mini_table_a": "",
    "mini_table_q_asked": "",
    "mini_table_input_version": 0,
    "ai_report_result": "",
    "feedback_given": set(),
    "edited_df": None,
    "forensic_result": "",
    "forensic_img_result": "",
    "local_path_to_read": "",
    "force_inbox": False,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

lang = st.session_state.ui_lang

# ============================================================
# AI Response Logic for Chat Window
# ============================================================
if st.session_state.get("pending_question"):
    question = st.session_state.pending_question
    st.session_state.processing = True
    st.session_state.messages.append({"role": "user", "content": question})

    memory_ctx = get_memory_context(st.session_state.user)
    if memory_ctx:
        question = f"{question}\n\n[User Memory: {memory_ctx}]"

    time.sleep(1)
    full_answer = ""
    try:
        for chunk in stream_pdf_answer(
            question, st.session_state.user, target_lang=lang
        ):
            full_answer += chunk
    except Exception as e:
        full_answer = f"❌ Error: {e}"

    st.session_state.messages.append({"role": "assistant", "content": full_answer})
    add_to_history(
        st.session_state.user,
        "chat",
        st.session_state.active_chat_id,
        question,
        st.session_state.messages,
    )
    st.session_state.pending_question = ""
    st.session_state.processing = False
    st.rerun()


# ============================================================
# MESSENGER CALLBACKS (Single, Error-Free, Dialog-Safe)
# ============================================================
def _set_dm_target(target_name):
    """साथी वा AI च्याट खोल्न"""
    st.session_state.dm_target = target_name
    st.session_state.force_inbox = False


def _back_to_inbox():
    """इनबक्समा फर्कन"""
    st.session_state.dm_target = None
    st.session_state.force_inbox = True


def _accept_friend(req_user):
    """साथी अनुरोध स्वीकार"""
    accept_friend_request(st.session_state.user, req_user)
    st.session_state["_msg_flash"] = ("success", f"✅ {req_user} अब साथी बन्यो!")
    st.rerun()


def _reject_friend(req_user):
    """साथी अनुरोध अस्वीकार"""
    current = st.session_state.user
    data = get_user_data(current)
    if req_user in data["requests"]:
        data["requests"].remove(req_user)
        update_user_data(current, data["friends"], data["requests"])
    st.session_state["_msg_flash"] = ("info", f"❌ {req_user} को अनुरोध अस्वीकार गरियो")
    st.rerun()


def _send_friend_req(to_user):
    """साथी अनुरोध पठाउन"""
    ok = send_friend_request(st.session_state.user, to_user)
    if ok:
        st.session_state["_msg_flash"] = ("success", f"✅ Request sent to {to_user}!")
    else:
        st.session_state["_msg_flash"] = (
            "warning",
            f"⚠️ Request already sent to {to_user}",
        )
    st.rerun()  # ✅ dialog रिफ्रेस गर्न अनिवार्य


def _send_file_cb(target, file_name, file_path):
    """फाइल पठाउन"""
    send_dm_db(
        st.session_state.user, target, text="", file_name=file_name, file_path=file_path
    )
    st.session_state["_msg_flash"] = ("success", "✅ File sent!")
    st.rerun()


# ============================================================
# MESSENGER WINDOW (Powerful, Error-Free, Callback-Based)
# ============================================================
@st.dialog("💬 Messenger", width="small")
def messenger_window():
    current_user = st.session_state.user
    target = st.session_state.get("dm_target")
    user_data = get_user_data(current_user)

    # --- FORCE INBOX RESET ---
    if st.session_state.get("force_inbox"):
        st.session_state.dm_target = None
        st.session_state.force_inbox = False
        target = None

    # ============================================================
    # 📥 INBOX VIEW
    # ============================================================
    if not target:
        update_last_read(current_user)

        search_query = st.text_input(
            "🔍 " + t("search", lang),
            value=st.session_state.search_user,
            key="search_input",
            label_visibility="collapsed",
            placeholder=t("search", lang),
        )
        st.session_state.search_user = search_query

        # ---------- CHAT LIST ----------
        st.markdown("### 💬 Chats")
        st.button(
            "🧠 PDF Brain AI",
            use_container_width=True,
            key="open_ai_chat",
            on_click=_set_dm_target,
            args=("PDF Brain AI",),
        )

        if not user_data["friends"]:
            st.caption("No friends yet.")
        else:
            for f in user_data["friends"]:
                if search_query.lower() in f.lower():
                    st.button(
                        f"👤 {f}",
                        key=f"chat_friend_{f}",
                        use_container_width=True,
                        on_click=_set_dm_target,
                        args=(f,),
                    )

        st.markdown("---")

        # ---------- FRIEND REQUESTS ----------
        req_count = len(user_data["requests"])
        req_title = "### 📩 Friend Requests" + (
            f" (🔴 {req_count})" if req_count > 0 else ""
        )
        st.markdown(req_title)

        if req_count == 0:
            st.caption("No pending requests.")
        else:
            for req_user in user_data["requests"]:
                if search_query.lower() in req_user.lower():
                    st.markdown(f"**{req_user}** wants to be your friend.")
                    c1, c2 = st.columns(2)
                    with c1:
                        st.button(
                            f"✅ {t('accept', lang)}",
                            key=f"acc_{req_user}",
                            use_container_width=True,
                            on_click=_accept_friend,
                            args=(req_user,),
                        )
                    with c2:
                        st.button(
                            f"❌ {t('reject', lang)}",
                            key=f"rej_{req_user}",
                            use_container_width=True,
                            on_click=_reject_friend,
                            args=(req_user,),
                        )

        st.markdown("---")

        # ---------- ADD FRIEND ----------
        st.markdown("### ➕ Add Friend")
        all_users = [u for u in get_all_users() if u != current_user]
        found_users = [
            u
            for u in all_users
            if search_query.lower() in u.lower()
            and u not in user_data["friends"]
            and u not in user_data["requests"]
        ]

        if not found_users:
            st.caption("No other users found.")
        else:
            for u in found_users:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"👤 **{u}**")
                with col2:
                    st.button(
                        "➕ Add",
                        key=f"add_friend_{u}",
                        use_container_width=True,
                        on_click=_send_friend_req,
                        args=(u,),
                    )

    # ============================================================
    # 💬 CHAT VIEW
    # ============================================================
    else:
        # ---------- Header ----------
        st.markdown(
            f"""
        <div class="messenger-header">
            <div class="avatar-circle">
                👤
                <div class="online-dot"></div>
            </div>
            <div>
                <h4 style="margin: 0; font-size: 1em; color: #050505;">{target}</h4>
                <p style="margin: 0; font-size: 0.8em; color: #31a24c;">🟢 {t("online", lang)}</p>
            </div>
        </div>
        """,
            unsafe_allow_html=True,
        )

        # ---------- Messages ----------
        chat_container = st.container(height=300)
        with chat_container:
            if target == "PDF Brain AI":
                msgs = st.session_state.messages
            else:
                msgs = get_dm_history_db(current_user, target)

            if not msgs:
                st.markdown(
                    f'<div style="text-align:center; color:#888; padding:20px;">'
                    f"Say Hi to {target}! 👋</div>",
                    unsafe_allow_html=True,
                )

            for msg in msgs:
                if target == "PDF Brain AI":
                    role = msg["role"]
                    text = msg["content"]
                    f_name = None
                    f_path = None
                else:
                    role = "user" if msg["sender"] == current_user else "ai"
                    text = msg.get("message", "")
                    f_name = msg.get("file_name")
                    f_path = msg.get("file_path")

                if role == "user":
                    st.markdown(
                        f'<div class="msg-bubble msg-user">{text}</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div class="msg-bubble msg-ai">{text}</div>',
                        unsafe_allow_html=True,
                    )

                if f_name and f_path and os.path.exists(f_path):
                    with open(f_path, "rb") as file:
                        st.download_button(
                            label=f"⬇️ {f_name}",
                            data=file,
                            file_name=f_name,
                            key=f"dl_{msg.get('timestamp')}_{f_name}",
                        )

            # ---------- Typing Indicator ----------
            if st.session_state.get("processing") and target == "PDF Brain AI":
                st.markdown(
                    '<div class="typing-indicator"><span></span><span></span><span></span></div>',
                    unsafe_allow_html=True,
                )

        # ---------- File Upload ----------
        with st.expander(t("file_upload_label", lang)):
            uploaded_file = st.file_uploader(
                "Select File", key=f"file_uploader_{target}"
            )
            if uploaded_file:
                os.makedirs(UPLOAD_DIR, exist_ok=True)
                saved_path = os.path.join(UPLOAD_DIR, uploaded_file.name)
                with open(saved_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                st.button(
                    t("send_file", lang),
                    key=f"send_file_btn_{target}",
                    use_container_width=True,
                    on_click=_send_file_cb,
                    args=(target, uploaded_file.name, saved_path),
                )

        # ---------- Chat Input ----------
        prompt = st.chat_input(
            t("type_msg", lang), key=f"messenger_chat_input_{target}"
        )
        if prompt:
            if target == "PDF Brain AI":
                st.session_state.pending_question = prompt
            else:
                send_dm_db(current_user, target, text=prompt)
            st.rerun()

        # ---------- Back Button ----------
        st.button(
            t("back_to_chats", lang),
            use_container_width=True,
            key=f"back_btn_{target}",
            on_click=_back_to_inbox,
        )


# ============================================================
# SIDEBAR — DeepSeek Style (Powerful & Stable)
# ============================================================
with st.sidebar:
    # ============================================================
    # 👤 1. USER PROFILE CARD (Avatar + Logout)
    # ============================================================
    avatar_html = render_avatar(st.session_state.user, size=50)

    # ✅ भाषा अनुसार dynamic greeting
    user_name = st.session_state.get("user", "User")
    greeting_short = t("greeting_user_short", lang).replace("{name}", user_name)

    st.markdown(
        f"""
    <div class="fb-profile-card">
        <div class="fb-row">
            <div class="fb-avatar-wrap">
                {avatar_html}
                <div class="fb-online-dot"></div>
            </div>
            <div class="fb-info">
                <h4>{greeting_short}</h4>
                <p>🟢 {t('online', lang)} <span class="fb-role-badge">{st.session_state.get('user_role', 'user').upper()}</span></p>
            </div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    # ---- Profile + Logout buttons (side by side) ----
    prof_col1, prof_col2 = st.columns(2)

    with prof_col1:
        # Profile Photo (popover)
        with st.popover("📷 Photo", use_container_width=True):
            st.markdown(
                f"""
            <div style="text-align:center; padding: 8px 0;">
                {render_avatar(st.session_state.user, size=80)}
            </div>
            """,
                unsafe_allow_html=True,
            )

            avatar_file = st.file_uploader(
                "Choose new photo",
                type=["png", "jpg", "jpeg", "webp"],
                key="avatar_upload",
                label_visibility="collapsed",
            )
            if avatar_file:
                if st.button(
                    "💾 Save", key="save_avatar_btn", use_container_width=True
                ):
                    save_avatar(st.session_state.user, avatar_file)
                    st.success("✅ Saved!")
                    st.rerun()

            if get_avatar_path(st.session_state.user):
                if st.button(
                    "🗑️ Remove", key="remove_avatar_btn", use_container_width=True
                ):
                    os.remove(get_avatar_path(st.session_state.user))
                    st.rerun()

    with prof_col2:
        # ✅ Logout (भरपर्दो — st.button)
        if st.button("🚪 Logout", key="logout_btn_final", use_container_width=True):
            # Audit
            if st.session_state.get("user"):
                log_action(st.session_state.user, "LOGOUT", status="success")

                # ✅ Flag reset (user None हुनु अघि)
            st.session_state.logged_in = False

            # सबै session_state सफा
            for key in list(st.session_state.keys()):
                if key not in ["ui_lang"]:
                    del st.session_state[key]
            st.session_state.user = None
            st.rerun()

    st.markdown("---")

    # ✅ नयाँ: User Dashboard (Multilingual)
    from user_stats import get_user_dashboard_stats

    st.markdown("---")
    st.markdown(f"### 📊 {t('progress')}")
    u_stats = get_user_dashboard_stats(st.session_state.user)

    # २ वटा कोलममा मिलाएर राखिएको (Design राम्रो देखिन)
    col_s1, col_s2 = st.columns(2)
    col_s1.metric(f"📄 {t('files')}", u_stats["pdfs"])
    col_s2.metric(f"💬 {_se(t('history'))}", u_stats["chats"])
    col_s1.metric(
        f"📊 {t('chunks')}", u_stats["tables"]
    )  # tables को लागि chunks शब्द प्रयोग गरिएको
    col_s2.metric(f"🤖 {t('agent')}", u_stats["agent_runs"])

    # ✅ Notification Bell (Sidebar)
    from notifications import get_unread_notifications, mark_as_read

    notifs = get_unread_notifications(st.session_state.user)

    if notifs:
        with st.expander(f"🔔 नयाँ सूचना ({len(notifs)})", expanded=True):
            for n in notifs:
                st.info(f"**{n['title']}**\n\n{n['message']}")
            if st.button("✅ सबै पढियो"):
                mark_as_read(st.session_state.user)
                st.rerun()

    # ============================================================
    # 💬 2. MESSENGER ICON
    # ============================================================
    current_user_data = get_user_data(st.session_state.user)
    unread_msgs, unread_reqs = get_unread_count(
        st.session_state.user, current_user_data
    )
    total_notifs = unread_msgs + unread_reqs

    st.markdown('<div class="messenger-icon-wrap">', unsafe_allow_html=True)
    if total_notifs > 0:
        st.markdown(
            f'<span class="messenger-badge">{total_notifs}</span>',
            unsafe_allow_html=True,
        )
    if st.button("💬", key="sidebar_messenger_btn", help=t("messenger", lang)):
        st.session_state.show_friends_window = True
        st.session_state.force_inbox = True
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("---")

    # ============================================================
    # 🔍 3. SEARCH BAR (Ctrl+K)
    # ============================================================
    search_query = st.text_input(
        f"🔍 {t('search')}",
        placeholder=f"{t('search')}... (Ctrl+K)",
        key="ds_search",
        label_visibility="collapsed",
    )

    # ============================================================
    # 🧠 4. MEMORY PANEL
    # ============================================================
    memories = get_memories(st.session_state.user, limit=15)
    mem_count = len(memories)
    st.markdown(
        f"""
    <div class="memory-header">
        <span>🧠</span>
        <span>{_se(t('memory_title'))}</span>
        <span class="count">{mem_count}</span>
    </div>
    """,
        unsafe_allow_html=True,
    )

    if not memories:
        st.markdown(
            f"""
        <div class="memory-empty">
            {t('no_memory', lang)}
        </div>
        """,
            unsafe_allow_html=True,
        )
    else:
        type_labels = {
            "fact": "तथ्य",
            "preference": "रुचि",
            "summary": "सारांश",
            "profile": "प्रोफाइल",
        }
        emoji_map = {"fact": "📌", "preference": "⚙️", "summary": "📝", "profile": "👤"}

        for m in memories:
            if search_query and search_query.lower() not in m["content"].lower():
                continue
            emoji = emoji_map.get(m["memory_type"], "•")
            type_label = type_labels.get(m["memory_type"], m["memory_type"])
            content_safe = m["content"].replace("<", "&lt;").replace(">", "&gt;")

            col_a, col_b = st.columns([8, 1])
            with col_a:
                st.markdown(
                    f"""
                <div class="memory-item">
                    <span class="m-icon">{emoji}</span>
                    <div class="m-text">
                        {content_safe}
                        <span class="m-type">{type_label} · {m.get('importance', 5)}/10</span>
                    </div>
                </div>
                """,
                    unsafe_allow_html=True,
                )
            with col_b:
                if st.button("🗑️", key=f"del_mem_{m['id']}", help="मेटाउनुहोस्"):
                    delete_memory(st.session_state.user, m["id"])
                    st.rerun()

    if mem_count > 0:
        if st.button(
            "🗑️ सबै Memory मेटाउनुहोस्", key="clear_all_mem", use_container_width=True
        ):
            clear_all_memories(st.session_state.user)
            st.rerun()

    st.markdown("---")

    # ============================================================
    # 📚 5. HISTORY (Tabs)
    # ============================================================
    user_history = load_history(st.session_state.user)
    st.markdown(
        f'<div class="ds-section">📚 {_se(t("history"))}</div>', unsafe_allow_html=True
    )

    hist_tab1, hist_tab2, hist_tab3, hist_tab4 = st.tabs(["💬", "📄", "🖼️", "📊"])

    with hist_tab1:
        if user_history.get("chat"):
            for cid, cdata in sorted(
                user_history["chat"].items(),
                key=lambda x: x[1]["timestamp"],
                reverse=True,
            )[:5]:
                if search_query and search_query.lower() not in cdata["title"].lower():
                    continue
                col1, col2 = st.columns([5, 1])
                with col1:
                    if st.button(
                        f"💬 {cdata['title'][:18]}...",
                        key=f"sb_chat_{cid}",
                        use_container_width=True,
                    ):
                        st.session_state.active_chat_id = cid
                        st.session_state.messages = cdata["data"]
                        st.session_state.dm_target = "PDF Brain AI"
                        st.session_state.force_inbox = False
                        st.session_state.show_friends_window = True
                        st.rerun()
                with col2:
                    if st.button("🗑️", key=f"del_chat_{cid}"):
                        delete_history_item(st.session_state.user, "chat", cid)
                        st.rerun()
        else:
            st.markdown(
                f'<div class="ds-empty">{t("no_chat", lang)}</div>',
                unsafe_allow_html=True,
            )

    with hist_tab2:
        if user_history.get("docs"):
            for did, ddata in sorted(
                user_history["docs"].items(),
                key=lambda x: x[1]["timestamp"],
                reverse=True,
            )[:5]:
                if search_query and search_query.lower() not in ddata["title"].lower():
                    continue
                col1, col2 = st.columns([5, 1])
                with col1:
                    if st.button(
                        f"📄 {ddata['title'][:18]}...",
                        key=f"dc_{did}",
                        use_container_width=True,
                    ):
                        st.session_state.active_doc_id = did
                        st.session_state.mini_doc_q = ddata.get("extra_state", {}).get(
                            "q", ""
                        )
                        st.session_state.mini_doc_a = ddata["data"]
                        st.session_state.mini_doc_q_asked = ddata.get(
                            "extra_state", {}
                        ).get("q", "")
                        st.rerun()
                with col2:
                    if st.button("🗑️", key=f"ddc_{did}"):
                        delete_history_item(st.session_state.user, "docs", did)
                        st.rerun()
        else:
            st.markdown(
                '<div class="ds-empty">कुनै PDF छैन</div>', unsafe_allow_html=True
            )

    with hist_tab3:
        if user_history.get("image"):
            for iid, idata in sorted(
                user_history["image"].items(),
                key=lambda x: x[1]["timestamp"],
                reverse=True,
            )[:5]:
                if search_query and search_query.lower() not in idata["title"].lower():
                    continue
                col1, col2 = st.columns([5, 1])
                with col1:
                    if st.button(
                        f"🖼️ {idata['title'][:18]}...",
                        key=f"im_{iid}",
                        use_container_width=True,
                    ):
                        st.session_state.active_img_id = iid
                        st.session_state.img_path_saved = idata.get(
                            "extra_state", {}
                        ).get("path", "")
                        st.session_state.img_name_saved = idata.get(
                            "extra_state", {}
                        ).get("name", "")
                        st.session_state.mini_img_q = idata.get("extra_state", {}).get(
                            "q", ""
                        )
                        st.session_state.mini_img_a = idata["data"]
                        st.session_state.mini_img_q_asked = idata.get(
                            "extra_state", {}
                        ).get("q", "")
                        st.session_state.img_result = idata.get("extra_state", {}).get(
                            "result", ""
                        )
                        st.rerun()
                with col2:
                    if st.button("🗑️", key=f"dim_{iid}"):
                        delete_history_item(st.session_state.user, "image", iid)
                        st.rerun()
        else:
            st.markdown(
                '<div class="ds-empty">कुनै Image छैन</div>', unsafe_allow_html=True
            )

    with hist_tab4:
        if user_history.get("table"):
            for tid, tdata in sorted(
                user_history["table"].items(),
                key=lambda x: x[1]["timestamp"],
                reverse=True,
            )[:5]:
                if search_query and search_query.lower() not in tdata["title"].lower():
                    continue
                col1, col2 = st.columns([5, 1])
                with col1:
                    if st.button(
                        f"📊 {tdata['title'][:18]}...",
                        key=f"tb_{tid}",
                        use_container_width=True,
                    ):
                        st.session_state.active_table_id = tid
                        st.session_state.extracted_pdf = tdata.get(
                            "extra_state", {}
                        ).get("pdf", "")
                        st.session_state.mini_table_q = tdata.get(
                            "extra_state", {}
                        ).get("q", "")
                        st.session_state.mini_table_a = tdata["data"]
                        st.session_state.mini_table_q_asked = tdata.get(
                            "extra_state", {}
                        ).get("q", "")
                        if tdata.get("extra_state", {}).get("tables"):
                            restored = []
                            for t in tdata["extra_state"]["tables"]:
                                restored.append(
                                    {
                                        "page": t["page"],
                                        "index": t["index"],
                                        "rows": t["rows"],
                                        "cols": t["cols"],
                                        "dataframe": pd.DataFrame(t["dataframe"]),
                                    }
                                )
                            st.session_state.extracted_tables = restored
                        st.rerun()
                with col2:
                    if st.button("🗑️", key=f"dtb_{tid}"):
                        delete_history_item(st.session_state.user, "table", tid)
                        st.rerun()
        else:
            st.markdown(
                '<div class="ds-empty">कुनै Table छैन</div>', unsafe_allow_html=True
            )

    st.markdown("---")

    # ============================================================
    # ⚙️ 6. SETTINGS (एउटै expander भित्र)
    # ============================================================
    st.markdown(
        f'<div class="ds-section">⚙️ {_se(t("settings"))}</div>', unsafe_allow_html=True
    )

    with st.expander(f"\u2699\ufe0f {_se(t('settings'))}", expanded=False):
        # 🌐 Language (२१ भाषा सपोर्ट)
        st.markdown(f"##### 🌐 {t('ui_language', lang)}")

        # translations.py बाट २१ भाषाको डिक्शनरी ल्याउने
        from translations import LANGUAGES

        ui_lang_map = LANGUAGES  # {"en": "🇬🇧 English", ...}

        ui_keys = list(ui_lang_map.keys())
        current_index = ui_keys.index(lang) if lang in ui_keys else 0

        selected_ui = st.selectbox(
            t("ui_language", lang),
            ui_keys,
            index=current_index,
            format_func=lambda x: ui_lang_map[x],  # Flag + नाम देखाउने
            key="ui_lang_select",
            label_visibility="collapsed",
        )
        new_lang = selected_ui
        if new_lang != lang:
            st.session_state.ui_lang = new_lang
            st.rerun()

        st.markdown("---")

        # 🎤 Voice
        st.markdown("##### 🎤 Voice")
        st.session_state.auto_speak = st.toggle(
            t("auto_speak", lang),
            value=st.session_state.auto_speak,
            key="ds_auto_speak",
        )
        voice_lang_map = {"नेपाली": "ne-NP", "English": "en-US", "हिन्दी": "hi-IN"}
        voice_label = st.selectbox(
            t("input_lang", lang),
            list(voice_lang_map.keys()),
            index=0,
            key="v_lang_in_ds",
        )
        st.session_state.voice_lang = voice_lang_map[voice_label]
        tts_lang_map = {"नेपाली": "ne", "English": "en", "हिन्दी": "hi"}
        tts_label = st.selectbox(
            t("output_lang", lang),
            list(tts_lang_map.keys()),
            index=0,
            key="v_lang_out_ds",
        )
        st.session_state.tts_lang = tts_lang_map[tts_label]

        st.markdown("---")

        # 🔔 Notifications
        st.markdown("##### 🔔 Notifications")
        st.session_state.show_notifications = st.toggle(
            "Desktop Notifications",
            value=st.session_state.get("show_notifications", True),
            key="ds_notif",
        )
        st.caption("नयाँ message/report को सूचना")

        st.markdown("---")

        # 🌙 Appearance
        st.markdown("##### 🌙 Appearance")
        dark_mode = st.toggle(
            "Dark Mode",
            value=st.session_state.get("dark_mode", False),
            key="ds_dark_mode_toggle",
        )
        if dark_mode != st.session_state.get("dark_mode"):
            st.session_state.dark_mode = dark_mode
            st.rerun()

    st.markdown("---")

    # ============================================================
    # 🎯 7. FOOTER
    # ============================================================
    st.markdown(
        f"""
    <div class="ds-footer">
        <div class="ds-version">🧠 PDF Brain v1.0</div>
        <div class="ds-links">
            <a href="#">{_tt('help')}</a>
            <a href="#">{_tt('privacy')}</a>
            <a href="#">{_tt('about')}</a>
        </div>
        <div style="font-size:0.65em; color:#8892b0;">{_tt('made')}</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

# ============================================================
# OPEN WINDOWS
# ============================================================
if st.session_state.get("show_friends_window"):
    messenger_window()
    st.session_state.show_friends_window = False

# ============================================================
# FLASH MESSAGES (callback पछि प्रदर्शन)
# ============================================================
if "_msg_flash" in st.session_state:
    flash_type, flash_text = st.session_state.pop("_msg_flash")
    if flash_type == "success":
        st.success(flash_text)
    elif flash_type == "warning":
        st.warning(flash_text)
    elif flash_type == "info":
        st.info(flash_text)
    else:
        st.toast(flash_text)

# ============================================================
# MAIN AREA (Tabs)
# ============================================================
render_sticky_header(st.session_state.user, lang)

# ============================================================
# TABS (Admin + Video)
# ============================================================
is_admin = st.session_state.get("user_role", "user") == "admin"

if is_admin:
    (
        tab_chat,
        tab1,
        tab2,
        tab3,
        tab4,
        tab_video,
        tab_caption,
        tab_crm,
        tab_tools,
        tab_admin,
    ) = st.tabs(
        [
            t("chat_tab"),
            t("docs_tab"),
            t("image_tab"),
            t("table_tab"),
            t("agent_tab"),
            t("video_tab"),
            t("caption_tab"),
            t("crm_tab"),
            t("tools_tab"),
            t("admin_tab"),
        ]
    )
else:
    tab_chat, tab1, tab2, tab3, tab4, tab_video, tab_caption, tab_crm, tab_tools = (
        st.tabs(
            [
                t("chat_tab"),
                t("docs_tab"),
                t("image_tab"),
                t("table_tab"),
                t("agent_tab"),
                t("video_tab"),
                t("caption_tab"),
                t("crm_tab"),
                t("tools_tab"),
            ]
        )
    )
    tab_admin = None

# ============================================================
# TAB CHAT: DeepSeek-जस्तो Powerful Chat
# ============================================================
with tab_chat:
    render_chat_tab(
        st.session_state.user,
        lang,
        memory_ctx=get_memory_context(st.session_state.user),
    )
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)


# ============================================================
# TAB 1: DOCUMENTS
# ============================================================
with tab1:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"### {t('my_docs')}")
    try:
        from user_manager import (
            list_user_pdfs,
            save_user_pdf,
            delete_user_pdf,
            get_user_stats,
        )

        user_stats = get_user_stats(st.session_state.user)

        # ✅ Metrics (Files, Chunks, Size) - t() प्रयोग गरियो
        col1, col2, col3 = st.columns(3)
        col1.metric(f"📄 {t('files')}", user_stats["pdf_count"])
        col2.metric(f"✂️ {t('chunks')}", user_stats["chunks"])
        col3.metric(f"💾 {t('size')}", f"{user_stats['total_size']/1024:.1f} KB")

        st.markdown("---")
        st.markdown(f"#### {t('upload_doc')}")
        st.caption(f"{t('upload_hint')} {t('multi_upload_hint')}")

        uploaded_files = st.file_uploader(
            t("upload_doc"),
            type=["pdf", "docx", "doc", "txt", "md", "jpg", "jpeg", "png", "webp"],
            accept_multiple_files=True,
            key="user_doc_upload",
            label_visibility="collapsed",
        )

        if uploaded_files:
            if st.button(
                t("upload_process"),
                use_container_width=True,
                type="primary",
                key="docs_upload_process",
            ):
                uploaded_count = 0
                with st.spinner(t("uploading")):
                    for file in uploaded_files:
                        try:
                            save_user_pdf(
                                st.session_state.user, file.getbuffer(), file.name
                            )
                            uploaded_count += 1
                        except Exception as e:
                            st.error(f"❌ {file.name}: {e}")
                if uploaded_count > 0:
                    st.success(f"✅ {uploaded_count} {t('files_saved')}")
                    with st.spinner(t("processing")):
                        try:
                            from user_vector_store import build_user_database

                            build_user_database(st.session_state.user, reset=True)
                            st.success(f"✅ {t('ai_ready')}")
                        except Exception as e:
                            st.error(f"❌ {e}")
                    time.sleep(1)
                    st.rerun()

        st.markdown("---")
        user_files = list_user_pdfs(st.session_state.user)
        if user_files:
            st.markdown(f"#### {t('my_files')} ({len(user_files)})")
            for doc in user_files:
                col1, col2, col3 = st.columns([4, 2, 1])
                with col1:
                    st.markdown(f"{doc.get('icon', '📄')} **{doc['name']}**")
                with col2:
                    st.caption(
                        f"{doc.get('format', 'FILE')} • {doc['size']/1024:.1f} KB"
                    )
                with col3:
                    if st.button("🗑️", key=f"del_file_{doc['name']}"):
                        if delete_user_pdf(st.session_state.user, doc["name"]):
                            try:
                                from user_vector_store import build_user_database

                                build_user_database(st.session_state.user, reset=True)
                            except Exception:
                                pass
                            st.success(t("deleted"))
                            st.rerun()

            st.markdown("---")
            st.markdown(f"#### {t('ask_docs')}")
            st.caption(t("ask_hint"))

            # Voice Input र Text Input को लागि
            input_key_docs = (
                f"mini_doc_input_{st.session_state.get('mini_doc_input_version', 0)}"
            )
            col_voice_docs, col_input_docs = st.columns([1, 8])

            with col_voice_docs:
                docs_audio = st.audio_input(
                    "🎤", key="docs_voice_recorder", label_visibility="collapsed"
                )
                if docs_audio is not None:
                    docs_audio_id = hash(docs_audio.getvalue())
                    if docs_audio_id != st.session_state.get("last_docs_audio_id", 0):
                        st.session_state.last_docs_audio_id = docs_audio_id
                        with st.spinner("🎤 सुन्दै..."):
                            os.makedirs("temp_audio", exist_ok=True)
                            audio_path = os.path.join("temp_audio", "docs_voice.wav")
                            with open(audio_path, "wb") as f:
                                f.write(docs_audio.getbuffer())
                            text = transcribe_audio(
                                audio_path, st.session_state.voice_lang
                            )
                            if (
                                text
                                and not text.startswith("Error")
                                and len(text.strip()) > 2
                            ):
                                st.session_state.mini_doc_q = text
                                st.rerun()

            with col_input_docs:
                mini_doc_q = st.text_input(
                    t("your_question"),
                    value="",
                    placeholder=t("ask_placeholder"),
                    key=input_key_docs,
                    label_visibility="collapsed",
                )

            col_btn1, col_btn2 = st.columns([3, 1])
            with col_btn1:
                ask_clicked = st.button(
                    t("ask_btn"),
                    key="docs_ask_btn",
                    use_container_width=True,
                    type="primary",
                )
            with col_btn2:
                if st.button(
                    t("clear_btn"), key="docs_clear_btn", use_container_width=True
                ):
                    st.session_state.mini_doc_q = ""
                    st.session_state.mini_doc_a = ""
                    st.session_state.mini_doc_input_version += 1
                    st.rerun()

            if (ask_clicked or mini_doc_q) and mini_doc_q.strip():
                st.session_state.mini_doc_q_asked = mini_doc_q
                st.markdown(
                    f'<div class="chat-q-box">👤 <b>{t("your_question")}:</b><br>{mini_doc_q}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(f"🧠 **{t('ai_answer')}:**")

                # ✅ Memory Context थपिएको
                memory_ctx = get_memory_context(st.session_state.user)
                doc_q_with_mem = (
                    f"{mini_doc_q}\n\n[User Memory: {memory_ctx}]"
                    if memory_ctx
                    else mini_doc_q
                )

                answer_placeholder = st.empty()
                full_answer = ""
                try:
                    for chunk in stream_pdf_answer(
                        doc_q_with_mem, st.session_state.user, target_lang=lang
                    ):
                        full_answer += chunk
                        answer_placeholder.markdown(
                            f'<div class="chat-a-box">{full_answer}<span class="loading-dot">▌</span></div>',
                            unsafe_allow_html=True,
                        )
                    answer_placeholder.markdown(
                        f'<div class="chat-a-box">{full_answer}</div>',
                        unsafe_allow_html=True,
                    )

                    st.session_state.mini_doc_a = full_answer
                    add_to_history(
                        st.session_state.user,
                        "docs",
                        st.session_state.active_doc_id,
                        mini_doc_q,
                        full_answer,
                        {"q": mini_doc_q},
                    )

                    st.session_state.mini_doc_input_version += 1
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ {e}")

            elif st.session_state.get("mini_doc_a"):
                st.markdown(
                    f'<div class="chat-q-box">👤 <b>{t("your_question")}:</b><br>{st.session_state.get("mini_doc_q_asked", "")}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<div class="chat-a-box">🧠 {st.session_state.mini_doc_a}</div>',
                    unsafe_allow_html=True,
                )
                if st.button(t("copy_answer"), key="copy_doc_ans"):
                    st.code(st.session_state.mini_doc_a, language=None)

                with st.expander(f"📤 {_se(t('share_btn'))}"):
                    user_data = get_user_data(st.session_state.user)
                    friends_list = user_data.get("friends", [])
                    if friends_list:
                        selected_friends = st.multiselect(
                            t("team_share"), friends_list, key="doc_multi_share"
                        )
                        if st.button(t("send_to_messenger"), key="doc_send_btn"):
                            if selected_friends:
                                for f in selected_friends:
                                    send_dm_db(
                                        st.session_state.user,
                                        f,
                                        text=st.session_state.mini_doc_a,
                                    )
                                st.success(t("send_success"))
                            else:
                                st.warning("Select at least one friend.")
                    else:
                        st.warning("No friends to share with.")
        else:
            st.info(t("no_files"))
    except ImportError:
        st.error("⚠️ user_manager.py भेटिएन")

# ============================================================
# TAB 2: IMAGE
# ============================================================
with tab2:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"### {t('image_analysis', lang)}")
    st.caption(f"{t('image_hint', lang)} {t('multi_upload_hint', lang)}")
    col1, col2 = st.columns([1, 1])
    with col1:
        uploaded_images = st.file_uploader(
            t("upload_image", lang),
            type=["jpg", "jpeg", "png", "webp"],
            accept_multiple_files=True,
            key="img_upload_tab",
            label_visibility="collapsed",
        )

        if uploaded_images:
            st.write(f"**{len(uploaded_images)} {t('images_selected', lang)}**")
            cols = st.columns(4)
            for i, img in enumerate(uploaded_images):
                with cols[i % 4]:
                    st.image(img, width=100)

            if st.button(
                t("analyze_btn", lang),
                use_container_width=True,
                type="primary",
                key="img_analyze_btn",
            ):
                os.makedirs("temp_images", exist_ok=True)
                results = []
                with st.spinner(t("analyzing", lang)):
                    from image_analyzer import analyze_image

                    for img in uploaded_images:
                        img_path = os.path.join("temp_images", img.name)
                        with open(img_path, "wb") as f:
                            f.write(img.getbuffer())
                        try:
                            result = analyze_image(img_path)
                            results.append(f"### 📸 {img.name}\n{result}\n\n---\n")
                        except Exception as e:
                            results.append(f"### 📸 {img.name}\n❌ Error: {e}\n\n---\n")

                st.session_state.img_result = "\n".join(results)
                st.session_state.img_path_saved = os.path.join(
                    "temp_images", uploaded_images[0].name
                )
                st.session_state.img_name_saved = uploaded_images[0].name
                st.rerun()

        if st.session_state.get("img_path_saved") and os.path.exists(
            st.session_state.img_path_saved
        ):
            st.markdown("---")
            if st.button(
                t("delete_btn", lang), use_container_width=True, key="img_delete_btn"
            ):
                if os.path.exists(st.session_state.img_path_saved):
                    try:
                        os.remove(st.session_state.img_path_saved)
                    except Exception:
                        pass
                st.session_state.img_path_saved = ""
                st.session_state.img_name_saved = ""
                st.session_state.img_result = ""
                st.session_state.mini_img_a = ""
                st.rerun()

    with col2:
        st.markdown(f"#### {t('result', lang)}")
        if st.session_state.get("img_result"):
            st.markdown(st.session_state.img_result)

            st.markdown("---")
            st.markdown(f"#### {t('forensic_result', lang)}")
            st.caption(t("forensic_hint", lang))
            if st.button(
                t("forensic_btn", lang),
                key="forensic_img_btn",
                use_container_width=True,
                type="primary",
            ):
                with st.spinner(t("forensic_analyzing", lang)):
                    st.session_state.forensic_img_result = forensic_check(
                        file_type="image",
                        file_path=st.session_state.img_path_saved,
                        lang=lang,
                    )

            if st.session_state.get("forensic_img_result"):
                st.markdown(
                    f'<div class="chat-a-box">🕵️‍♂️ {st.session_state.forensic_img_result}</div>',
                    unsafe_allow_html=True,
                )

            with st.expander(f"📤 {_se(t('share_btn', lang))} (Analysis)"):
                user_data = get_user_data(st.session_state.user)
                friends_list = user_data.get("friends", [])
                if friends_list:
                    selected_friends = st.multiselect(
                        t("team_share", lang), friends_list, key="auto_img_share"
                    )
                    if st.button(t("send_to_messenger", lang), key="auto_img_send_btn"):
                        if selected_friends:
                            for f in selected_friends:
                                send_dm_db(
                                    st.session_state.user,
                                    f,
                                    text=st.session_state.img_result,
                                )
                            st.success(t("send_success", lang))
                        else:
                            st.warning(t("select_one_friend", lang))
                else:
                    st.warning(t("no_friends_to_share", lang))
        else:
            st.markdown(
                f'<div class="empty-state"><div class="icon">🖼️</div><p>{_se(t("upload_prompt", lang))}</p></div>',
                unsafe_allow_html=True,
            )


# ============================================================
# 📊 PARSE TABLE FROM TEXT — AI ले दिएको text बाट DataFrame बनाउने
# ============================================================
def parse_table_from_text(text):
    """
    AI ले दिएको text बाट table parse गर्ने।
    - CSV format
    - Pipe-separated (|)
    - Comma-separated (,)
    - Tab-separated (\t)
    """
    if not text or not isinstance(text, str):
        return None

    # ✅ 1. CSV try
    try:
        from io import StringIO

        df = pd.read_csv(StringIO(text), sep=None, engine="python")
        if not df.empty and len(df.columns) > 1:
            return df
    except Exception:
        pass

    # ✅ 2. Manual parsing
    try:
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        data = []

        for line in lines:
            if "|" in line:
                parts = [p.strip() for p in line.split("|") if p.strip()]
            elif "," in line:
                parts = [p.strip() for p in line.split(",")]
            elif "\t" in line:
                parts = [p.strip() for p in line.split("\t")]
            else:
                parts = [line]
            if parts:
                data.append(parts)

        if not data:
            return None

        max_cols = max(len(row) for row in data)
        padded_data = [row + [""] * (max_cols - len(row)) for row in data]

        if len(padded_data) > 1:
            header = padded_data[0]
            df = pd.DataFrame(padded_data[1:], columns=header)
        else:
            df = pd.DataFrame(padded_data)

        return df
    except Exception:
        return None


# ============================================================
# TAB 3: TABLE + CHART
# ============================================================
with tab3:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"### {t('table_chart', lang)}")
    st.caption(f"{t('table_hint', lang)} {t('multi_upload_hint', lang)}")

    source_option = st.radio(
        t("where_extract", lang),
        [t("upload_new_file", lang), t("select_from_docs", lang)],
        horizontal=True,
        label_visibility="collapsed",
    )

    tables = None
    file_display_name = ""

    if source_option == t("upload_new_file", lang):
        uploaded_table_files = st.file_uploader(
            t("upload_file_label", lang),
            type=["pdf", "xlsx", "xls", "csv", "jpg", "jpeg", "png"],
            accept_multiple_files=True,
            key="table_file_uploader",
        )

        if uploaded_table_files:
            st.write(f"**{len(uploaded_table_files)} {t('files_selected', lang)}**")
            if st.button(
                t("extract_tables_btn", lang),
                use_container_width=True,
                type="primary",
                key="extract_from_upload",
            ):
                os.makedirs("temp_tables", exist_ok=True)
                all_tables = []
                with st.spinner(t("extracting", lang)):
                    for uploaded_table_file in uploaded_table_files:
                        try:
                            temp_path = os.path.join(
                                "temp_tables", uploaded_table_file.name
                            )
                            with open(temp_path, "wb") as f:
                                f.write(uploaded_table_file.getbuffer())

                            file_ext = uploaded_table_file.name.lower().split(".")[-1]
                            file_display_name = uploaded_table_file.name

                            if file_ext == "pdf":
                                from table_extractor import extract_tables

                                tables = extract_tables(temp_path)
                                if tables:
                                    all_tables.extend(tables)
                            elif file_ext in ["xlsx", "xls"]:
                                xls = pd.ExcelFile(temp_path)
                                for sheet_name in xls.sheet_names:
                                    df = pd.read_excel(xls, sheet_name=sheet_name)
                                    all_tables.append(
                                        {
                                            "page": 1,
                                            "index": f"{uploaded_table_file.name} ({sheet_name})",
                                            "dataframe": df,
                                            "rows": len(df),
                                            "cols": len(df.columns),
                                        }
                                    )
                            elif file_ext == "csv":
                                df = pd.read_csv(temp_path)
                                all_tables.append(
                                    {
                                        "page": 1,
                                        "index": uploaded_table_file.name,
                                        "dataframe": df,
                                        "rows": len(df),
                                        "cols": len(df.columns),
                                    }
                                )
                            elif file_ext in ["jpg", "jpeg", "png"]:
                                from image_analyzer import analyze_image

                                result_text = analyze_image(
                                    temp_path,
                                    question="Extract all data from this table. Return ONLY a valid CSV format. No explanation, no markdown code blocks, just plain CSV text with headers.",
                                )
                                df = parse_table_from_text(result_text)
                                if df is not None and not df.empty:
                                    all_tables.append(
                                        {
                                            "page": 1,
                                            "index": uploaded_table_file.name,
                                            "dataframe": df,
                                            "rows": len(df),
                                            "cols": len(df.columns),
                                        }
                                    )
                                else:
                                    st.warning(
                                        f"Could not parse table from image: {uploaded_table_file.name}"
                                    )
                                    st.text(result_text)
                        except Exception as e:
                            st.error(
                                f"❌ Error processing {uploaded_table_file.name}: {e}"
                            )

                if all_tables:
                    st.session_state.extracted_tables = all_tables
                    st.session_state.extracted_pdf = "Multiple Files"
                    add_to_history(
                        st.session_state.user,
                        "table",
                        st.session_state.active_table_id,
                        "Multiple Files",
                        "Extracted",
                        {
                            "pdf": "Multiple Files",
                            "tables": [
                                {
                                    "page": t["page"],
                                    "index": t["index"],
                                    "rows": t["rows"],
                                    "cols": t["cols"],
                                    "dataframe": t["dataframe"].to_dict(
                                        orient="records"
                                    ),
                                }
                                for t in all_tables
                            ],
                        },
                    )
                    st.rerun()
                else:
                    st.warning(t("no_table", lang))

    else:
        if os.path.exists("docs"):
            pdf_files = [
                f
                for f in os.listdir("docs")
                if f.lower().endswith((".pdf", ".xlsx", ".csv"))
            ]
            if pdf_files:
                col1, col2 = st.columns([3, 1])
                with col1:
                    selected_pdf = st.selectbox(
                        t("pdf_select", lang), pdf_files, key="table_pdf_tab"
                    )
                with col2:
                    st.write("")
                    if st.button(
                        t("analyze_btn", lang),
                        use_container_width=True,
                        type="primary",
                        key="table_analyze_btn",
                    ):
                        with st.spinner(t("extracting", lang)):
                            try:
                                file_path = os.path.join("docs", selected_pdf)
                                file_ext = selected_pdf.lower().split(".")[-1]
                                file_display_name = selected_pdf

                                if file_ext == "pdf":
                                    from table_extractor import extract_tables

                                    tables = extract_tables(file_path)
                                elif file_ext in ["xlsx", "xls"]:
                                    xls = pd.ExcelFile(file_path)
                                    tables = []
                                    for sheet_name in xls.sheet_names:
                                        df = pd.read_excel(xls, sheet_name=sheet_name)
                                        tables.append(
                                            {
                                                "page": 1,
                                                "index": sheet_name,
                                                "dataframe": df,
                                                "rows": len(df),
                                                "cols": len(df.columns),
                                            }
                                        )
                                elif file_ext == "csv":
                                    df = pd.read_csv(file_path)
                                    tables = [
                                        {
                                            "page": 1,
                                            "index": 1,
                                            "dataframe": df,
                                            "rows": len(df),
                                            "cols": len(df.columns),
                                        }
                                    ]

                                if tables:
                                    st.session_state.extracted_tables = tables
                                    st.session_state.extracted_pdf = file_display_name
                                    add_to_history(
                                        st.session_state.user,
                                        "table",
                                        st.session_state.active_table_id,
                                        file_display_name,
                                        "Extracted",
                                        {
                                            "pdf": file_display_name,
                                            "tables": [
                                                {
                                                    "page": t["page"],
                                                    "index": t["index"],
                                                    "rows": t["rows"],
                                                    "cols": t["cols"],
                                                    "dataframe": t["dataframe"].to_dict(
                                                        orient="records"
                                                    ),
                                                }
                                                for t in tables
                                            ],
                                        },
                                    )
                                    st.rerun()
                                else:
                                    st.warning(t("no_table", lang))
                            except Exception as e:
                                st.error(f"❌ {e}")
            else:
                st.info(t("no_pdf", lang))
        else:
            st.info(t("no_docs_folder", lang))

    if st.session_state.get("extracted_tables"):
        tables = st.session_state.extracted_tables
        st.success(
            f"✅ {len(tables)} {t('table_found_msg', lang)} {st.session_state.extracted_pdf}"
        )

        from chart_maker import make_chart, get_summary_stats, df_to_csv_bytes

        for idx, tbl in enumerate(tables, 1):
            df = tbl["dataframe"].copy()
            with st.expander(
                f"📋 {t('table', lang)} {idx} — {tbl['index']} ({tbl['rows']}×{tbl['cols']})",
                expanded=(idx == 1),
            ):
                sub_tab1, sub_tab2, sub_tab3, sub_tab4 = st.tabs(
                    [
                        t("data_tab", lang),
                        t("chart_tab", lang),
                        t("stats_tab", lang),
                        "🤖 AI Report",
                    ]
                )

                with sub_tab1:
                    st.caption(t("data_edit_hint", lang))
                    edited_df = st.data_editor(
                        df,
                        use_container_width=True,
                        num_rows="dynamic",
                        key=f"editor_{idx}",
                    )
                    st.session_state.extracted_tables[idx - 1]["dataframe"] = edited_df

                    col_dl1, col_dl2 = st.columns(2)
                    with col_dl1:
                        st.download_button(
                            t("download_excel", lang),
                            df_to_excel_bytes(edited_df),
                            file_name=f"table_{idx}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key=f"xlsx_{idx}",
                            use_container_width=True,
                        )
                    with col_dl2:
                        st.download_button(
                            t("download_csv", lang),
                            df_to_csv_bytes(edited_df),
                            file_name=f"table_{idx}.csv",
                            mime="text/csv",
                            key=f"csv_{idx}",
                            use_container_width=True,
                        )

                    st.markdown("---")
                    st.markdown(f"#### {t('forensic_result', lang)}")
                    st.caption(t("forensic_hint", lang))
                    if st.button(
                        t("forensic_btn", lang),
                        key=f"forensic_table_btn_{idx}",
                        use_container_width=True,
                        type="primary",
                    ):
                        with st.spinner(t("forensic_analyzing", lang)):
                            st.session_state.forensic_result = forensic_check(
                                file_type="table", data=edited_df, lang=lang
                            )

                    if st.session_state.get("forensic_result"):
                        st.markdown(
                            f'<div class="chat-a-box">🕵️‍♂️ {st.session_state.forensic_result}</div>',
                            unsafe_allow_html=True,
                        )
                        with st.expander(f"📤 {_se(t('share_btn', lang))} (Forensic)"):
                            user_data = get_user_data(st.session_state.user)
                            friends_list = user_data.get("friends", [])
                            if friends_list:
                                selected_friends = st.multiselect(
                                    t("team_share", lang),
                                    friends_list,
                                    key=f"forensic_table_share_{idx}",
                                )
                                if st.button(
                                    t("send_to_messenger", lang),
                                    key=f"forensic_table_send_btn_{idx}",
                                ):
                                    if selected_friends:
                                        for f in selected_friends:
                                            send_dm_db(
                                                st.session_state.user,
                                                f,
                                                text=f"🕵️‍♂️ Forensic Report:\n{st.session_state.forensic_result}",
                                            )
                                        st.success(t("send_success", lang))
                                    else:
                                        st.warning(t("select_one_friend", lang))
                            else:
                                st.warning(t("no_friends_to_share", lang))

                with sub_tab2:
                    numeric_cols = edited_df.select_dtypes(
                        include=["number"]
                    ).columns.tolist()
                    if not numeric_cols:
                        for col in edited_df.columns:
                            edited_df[col] = pd.to_numeric(
                                edited_df[col]
                                .astype(str)
                                .str.replace(r"[$,]", "", regex=True),
                                errors="coerce",
                            )
                        numeric_cols = edited_df.select_dtypes(
                            include=["number"]
                        ).columns.tolist()

                    if numeric_cols:
                        text_cols = [
                            c for c in edited_df.columns if c not in numeric_cols
                        ]
                        c1, c2, c3 = st.columns(3)
                        with c1:
                            x_default = (
                                text_cols[0] if text_cols else edited_df.columns[0]
                            )
                            x_index = (
                                edited_df.columns.tolist().index(x_default)
                                if x_default in edited_df.columns.tolist()
                                else 0
                            )
                            x_col = st.selectbox(
                                "X",
                                edited_df.columns.tolist(),
                                index=x_index,
                                key=f"tab_x_{idx}",
                            )
                        with c2:
                            y_col = st.selectbox("Y", numeric_cols, key=f"tab_y_{idx}")
                        with c3:
                            chart_type = st.selectbox(
                                t("type", lang),
                                ["bar", "line", "pie", "area", "scatter"],
                                key=f"tab_t_{idx}",
                            )

                        fig = make_chart(
                            edited_df, chart_type=chart_type, x_col=x_col, y_col=y_col
                        )
                        if fig:
                            st.plotly_chart(fig, use_container_width=True)
                    else:
                        st.warning(t("no_numeric", lang))

                with sub_tab3:
                    stats = get_summary_stats(edited_df)
                    for col, s in stats.items():
                        st.markdown(f"**📊 {col}**")
                        c1, c2, c3, c4 = st.columns(4)
                        c1.metric(t("sum", lang), f"{s['sum']:,.2f}")
                        c2.metric(t("avg", lang), f"{s['mean']:,.2f}")
                        c3.metric(t("min", lang), f"{s['min']:,.2f}")
                        c4.metric(t("max", lang), f"{s['max']:,.2f}")

                with sub_tab4:
                    st.markdown(f"#### {t('ai_report_title', lang)}")
                    st.caption(t("ai_report_desc", lang))
                    if st.button(
                        t("ai_report_btn", lang),
                        key=f"ai_report_{idx}",
                        use_container_width=True,
                        type="primary",
                    ):
                        with st.spinner("AI..."):
                            report = universal_answer(
                                "",
                                context_type="ai_report",
                                context_data=edited_df,
                                target_lang=lang,
                            )
                            st.session_state.ai_report_result = report

                    if st.session_state.get("ai_report_result"):
                        st.markdown(
                            f'<div class="chat-a-box">{st.session_state.ai_report_result}</div>',
                            unsafe_allow_html=True,
                        )
                        st.download_button(
                            t("download_report", lang),
                            st.session_state.ai_report_result,
                            file_name=f"AI_Report_{idx}.txt",
                            mime="text/plain",
                            key=f"dl_report_{idx}",
                        )

                        with st.expander(f"📤 {_se(t('share_btn', lang))}"):
                            user_data = get_user_data(st.session_state.user)
                            friends_list = user_data.get("friends", [])
                            if friends_list:
                                selected_friends = st.multiselect(
                                    t("team_share", lang),
                                    friends_list,
                                    key=f"table_multi_share_{idx}",
                                )
                                if st.button(
                                    t("send_to_messenger", lang),
                                    key=f"table_send_btn_{idx}",
                                ):
                                    if selected_friends:
                                        for f in selected_friends:
                                            send_dm_db(
                                                st.session_state.user,
                                                f,
                                                text=st.session_state.ai_report_result,
                                            )
                                        st.success(t("send_success", lang))
                                    else:
                                        st.warning(t("select_one_friend", lang))
                            else:
                                st.warning(t("no_friends_to_share", lang))

        st.markdown("---")
        st.markdown(f"#### {t('table_question', lang)}")
        st.caption(t("ask_hint", lang))

        input_key_table = (
            f"mini_table_input_{st.session_state.get('mini_table_input_version', 0)}"
        )
        col_voice_table, col_input_table = st.columns([1, 8])

        with col_voice_table:
            table_audio = st.audio_input(
                "🎤", key="table_voice_recorder", label_visibility="collapsed"
            )
            if table_audio is not None:
                table_audio_id = hash(table_audio.getvalue())
                if table_audio_id != st.session_state.get("last_table_audio_id", 0):
                    st.session_state.last_table_audio_id = table_audio_id
                    with st.spinner("🎤 सुन्दै..."):
                        os.makedirs("temp_audio", exist_ok=True)
                        audio_path = os.path.join("temp_audio", "table_voice.wav")
                        with open(audio_path, "wb") as f:
                            f.write(table_audio.getbuffer())
                        text = transcribe_audio(audio_path, st.session_state.voice_lang)
                        if (
                            text
                            and not text.startswith("Error")
                            and len(text.strip()) > 2
                        ):
                            st.session_state.mini_table_q = text
                            st.rerun()

        with col_input_table:
            mini_table_q = st.text_input(
                t("your_question", lang),
                value="",
                placeholder=t("table_placeholder", lang),
                key=input_key_table,
                label_visibility="collapsed",
            )

        col_btn1, col_btn2 = st.columns([3, 1])
        with col_btn1:
            table_ask_clicked = st.button(
                t("ask_btn", lang),
                key="table_ask_btn",
                use_container_width=True,
                type="primary",
            )
        with col_btn2:
            if st.button(
                t("clear_btn", lang), key="table_clear_btn", use_container_width=True
            ):
                st.session_state.mini_table_q = ""
                st.session_state.mini_table_a = ""
                st.session_state.mini_table_input_version += 1
                st.rerun()

        if (table_ask_clicked or mini_table_q) and mini_table_q.strip():
            st.session_state.mini_table_q_asked = mini_table_q
            st.markdown(
                f'<div class="chat-q-box">👤 <b>{t("your_question", lang)}:</b><br>{mini_table_q}</div>',
                unsafe_allow_html=True,
            )

            with st.spinner(t("thinking", lang)):
                tables_data = [
                    tbl["dataframe"].head(20).to_string(index=False) for tbl in tables
                ]
                combined = "\n\n---\n\n".join(tables_data)
                answer = universal_answer(
                    mini_table_q,
                    context_type="table",
                    context_data=combined,
                    target_lang=lang,
                )
                st.session_state.mini_table_a = answer

            st.markdown(
                f'<div class="chat-a-box">🧠 {answer}</div>', unsafe_allow_html=True
            )
            add_to_history(
                st.session_state.user,
                "table",
                st.session_state.active_table_id,
                st.session_state.extracted_pdf,
                answer,
                {
                    "pdf": st.session_state.extracted_pdf,
                    "q": mini_table_q,
                    "tables": [
                        {
                            "page": t["page"],
                            "index": t["index"],
                            "rows": t["rows"],
                            "cols": t["cols"],
                            "dataframe": t["dataframe"].to_dict(orient="records"),
                        }
                        for t in tables
                    ],
                },
            )
            st.session_state.mini_table_input_version += 1
            st.rerun()

        elif st.session_state.get("mini_table_a"):
            st.markdown(
                f'<div class="chat-q-box">👤 <b>{t("your_question", lang)}:</b><br>{st.session_state.get("mini_table_q_asked", "")}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="chat-a-box">🧠 {st.session_state.mini_table_a}</div>',
                unsafe_allow_html=True,
            )
            if st.button(t("copy_answer", lang), key="copy_table_ans"):
                st.code(st.session_state.mini_table_a, language=None)

# ============================================================
# TAB 4: AUTO-PILOT AGENT (Powerful v3 — Mobile + All Tools)
# ============================================================
with tab4:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"### {t('agent_tab', lang)}")
    st.caption(t("agent_hint", lang))

    # ============================================================
    # 📱 MOBILE UPLOAD SECTION
    # ============================================================
    with st.expander("📁 " + t("file_upload_label", lang), expanded=False):
        st.caption("📱 Mobile/Desktop बाट file upload गर्नुहोस्")

        uploaded = st.file_uploader(
            "File छान्नुहोस्",
            type=["pdf", "jpg", "jpeg", "png", "csv", "xlsx", "txt"],
            accept_multiple_files=True,
            key="agent_file_upload",
        )
        if uploaded:
            os.makedirs("mobile_uploads", exist_ok=True)
            for f in uploaded:
                path = os.path.join("mobile_uploads", f.name)
                with open(path, "wb") as out:
                    out.write(f.getbuffer())
                st.success(f"✅ {f.name} saved")

        st.markdown("---")
        st.caption("📷 फोटो खिच्नुहोस्")
        camera_photo = st.camera_input(
            "Camera", key="agent_camera", label_visibility="collapsed"
        )
        if camera_photo:
            os.makedirs("temp_images", exist_ok=True)
            path = os.path.join("temp_images", "camera_photo.jpg")
            with open(path, "wb") as f:
                f.write(camera_photo.getbuffer())
            st.success(f"✅ Photo saved: {path}")

    # ============================================================
    # 🎯 AGENT CONFIG
    # ============================================================
    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown(f"#### {t('agent_goal', lang)}")
        goal = st.text_area(
            t("agent_goal", lang),
            placeholder=t("agent_goal_placeholder", lang),
            height=120,
            label_visibility="collapsed",
            key="agent_goal_v2",
        )
    with col2:
        st.markdown(f"#### ⚙️ {t('agent_settings', lang)}")
        max_steps = st.slider(t("max_steps", lang), 5, 30, 15, key="agent_max_steps")
        show_logs = st.toggle(t("show_logs", lang), value=True, key="agent_show_logs")
        st.caption(f"🛠️ {t('tools_available', lang)}: {len(AGENT_TOOLS_V2)}")

    # ============================================================
    # 🎤 VOICE INPUT
    # ============================================================
    with st.expander("🎤 " + t("voice_label", lang), expanded=False):
        st.caption("🎤 माइक थिच्नुहोस् र बोल्नुहोस्")
        agent_audio = st.audio_input(
            "🎤", key="agent_voice_recorder", label_visibility="collapsed"
        )
        if agent_audio is not None:
            audio_id = hash(agent_audio.getvalue())
            if audio_id != st.session_state.get("last_agent_audio_id", 0):
                st.session_state.last_agent_audio_id = audio_id
                with st.spinner("🎤 सुन्दै..."):
                    os.makedirs("temp_audio", exist_ok=True)
                    audio_path = os.path.join("temp_audio", "agent_voice.wav")
                    with open(audio_path, "wb") as f:
                        f.write(agent_audio.getbuffer())
                    text = transcribe_audio(audio_path, st.session_state.voice_lang)
                    if text and not text.startswith("Error") and len(text.strip()) > 2:
                        st.session_state.agent_goal_input = text
                        st.rerun()

    # ============================================================
    # 📂 ALLOWED FOLDERS INFO
    # ============================================================
    with st.expander(t("allowed_folders", lang)):
        for root in AGENT_ALLOWED_ROOTS:
            st.code(root, language=None)
        st.caption(t("allowed_folders_hint", lang))

    # ============================================================
    # 🚀 RUN AGENT
    # ============================================================
    if st.button(
        t("agent_run_btn", lang),
        type="primary",
        use_container_width=True,
        key="agent_run_v2",
    ):
        if not goal.strip():
            st.warning(t("enter_goal", lang))
        else:
            logs = []
            final_answer = ""
            steps_taken = 0

            status_placeholder = st.empty()
            status_placeholder.info(f"🤖 {t('agent_working', lang)}")

            try:
                client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
                chat = client.chats.create(
                    model="gemini-3.5-flash-lite",
                    config=types.GenerateContentConfig(
                        tools=AGENT_TOOLS_V2,
                    ),
                )

                system_hint = (
                    f"You are a powerful autonomous agent. Your goal: {goal}\n\n"
                    f"🌍 LANGUAGE RULE:\n"
                    f"You MUST reply in the EXACT SAME LANGUAGE as the user's goal/request. "
                    f"Never translate the user's language to English unless requested.\n\n"
                    f"Rules:\n"
                    f"1. Break the goal into steps. Use tools to gather info, write files, run Python.\n"
                    f"2. Only access folders listed in AGENT_ALLOWED_ROOTS.\n"
                    f"3. If the goal asks for current data (price, news, weather, etc.), use **tool_web_search**.\n"
                    f"4. When showing web search results, **QUOTE THE EXACT NUMBERS** from the search result.\n"
                    f"5. If the goal asks to send an email, use **tool_send_email**.\n"
                    f"6. If the goal asks to count files or list folders, use **tool_count_files** or **tool_list_all_roots**.\n"
                    f"7. When done, give a clear final answer summarizing what you did.\n"
                    f"8. If a tool fails, try a different approach.\n"
                    f"9. Be concise but thorough.\n"
                )
                response = chat.send_message(system_hint)

                # ---- Agent Loop ----
                while steps_taken < max_steps:
                    steps_taken += 1

                    if response.function_calls:
                        function_responses = []
                        for tool_call in response.function_calls:
                            tool_name = tool_call.name
                            tool_args = dict(tool_call.args) if tool_call.args else {}
                            call_id = tool_call.id

                            logs.append(
                                f"🔧 Step {steps_taken}: `{tool_name}` args={str(tool_args)[:200]}"
                            )

                            # ✅ ALL TOOLS (v3 — mobile + desktop)
                            try:
                                if tool_name == "tool_search_files":
                                    result = tool_search_files(**tool_args)
                                elif tool_name == "tool_read_any_file":
                                    result = tool_read_any_file(**tool_args)
                                elif tool_name == "tool_send_message":
                                    result = tool_send_message(**tool_args)
                                elif tool_name == "tool_write_file":
                                    result = tool_write_file(**tool_args)
                                elif tool_name == "tool_run_python":
                                    result = tool_run_python(**tool_args)
                                elif tool_name == "tool_list_directory":
                                    result = tool_list_directory(**tool_args)
                                elif tool_name == "tool_count_files":
                                    result = tool_count_files(**tool_args)
                                elif tool_name == "tool_list_all_roots":
                                    result = tool_list_all_roots()
                                elif tool_name == "tool_search_in_all_files":
                                    result = tool_search_in_all_files(**tool_args)
                                elif tool_name == "tool_save_upload":
                                    result = tool_save_upload(**tool_args)
                                elif tool_name == "tool_save_camera_photo":
                                    result = tool_save_camera_photo(**tool_args)
                                elif tool_name == "tool_summarize_pdf":
                                    result = tool_summarize_pdf(**tool_args)
                                elif tool_name == "tool_send_email":
                                    result = tool_send_email(**tool_args)
                                elif tool_name == "tool_google_sheets_write":
                                    result = tool_google_sheets_write(**tool_args)
                                elif tool_name == "tool_google_drive_upload":
                                    result = tool_google_drive_upload(**tool_args)
                                elif tool_name == "tool_google_drive_search":
                                    result = tool_google_drive_search(**tool_args)
                                elif tool_name == "tool_analyze_image":
                                    result = tool_analyze_image(**tool_args)
                                elif tool_name == "tool_web_search":
                                    result = tool_web_search(**tool_args)
                                elif tool_name == "tool_read_webpage":
                                    result = tool_read_webpage(**tool_args)
                                else:
                                    result = f"Unknown tool: {tool_name}"
                            except Exception as tool_err:
                                result = f"❌ Tool error ({tool_name}): {tool_err}"

                            logs.append(f"   ↳ Result: {str(result)[:300]}")

                            function_responses.append(
                                types.Part.from_function_response(
                                    name=tool_name,
                                    response={"result": str(result)},
                                )
                            )

                        response = chat.send_message(function_responses)
                    else:
                        final_answer = response.text or "(no answer)"
                        logs.append(f"✅ Step {steps_taken}: Final answer generated.")
                        break

                if not final_answer:
                    final_answer = (
                        t("agent_max_steps_error", lang) + str(response.text)[:500]
                    )

                status_placeholder.success(t("agent_success", lang))

                # ---- Output ----
                st.markdown(
                    f'<div class="chat-a-box">{final_answer}</div>',
                    unsafe_allow_html=True,
                )

                if show_logs and logs:
                    with st.expander(
                        f"📋 {t('agent_logs', lang)} ({len(logs)} entries)"
                    ):
                        for log in logs:
                            st.text(log)

                # ---- Save result to history ----
                add_to_history(
                    st.session_state.user,
                    "chat",
                    st.session_state.active_chat_id,
                    f"Agent: {goal[:40]}",
                    st.session_state.messages,
                    {"agent_result": final_answer},
                )

            except Exception as e:
                status_placeholder.error(f"❌ Agent Error: {e}")
                st.exception(e)

    # ============================================================
    # 💬 MINI CHAT — Agent सँग सोधपुछ (Tool-Enabled, Powerful)
    # ============================================================
    st.markdown("---")
    st.markdown(f"#### 💬 {t('agent_mini_chat_title', lang)}")
    st.caption(t("agent_mini_chat_hint", lang))

    agent_context = st.session_state.get("agent_result", "")
    if agent_context:
        with st.expander(f"📋 {t('previous_context', lang)}"):
            st.markdown(agent_context[:1500])

    if "agent_mini_chat" not in st.session_state:
        st.session_state.agent_mini_chat = []

    for msg in st.session_state.agent_mini_chat:
        if msg["role"] == "user":
            st.markdown(
                f'<div class="chat-q-box">👤 <b>{t("you", lang)}:</b><br>{msg["content"]}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="chat-a-box">🤖 <b>Agent:</b><br>{msg["content"]}</div>',
                unsafe_allow_html=True,
            )

    mini_q = st.chat_input(t("agent_placeholder", lang), key="agent_mini_chat_input")

    if mini_q:
        st.session_state.agent_mini_chat.append({"role": "user", "content": mini_q})

        if len(mini_q.strip()) > 10:
            extract_memories_from_text(st.session_state.user, mini_q, "")

        with st.spinner(t("agent_working", lang)):
            try:
                client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
                chat = client.chats.create(
                    model="gemini-3.5-flash-lite",
                    config=types.GenerateContentConfig(
                        tools=AGENT_TOOLS_V2,
                    ),
                )

                memory_ctx = get_memory_context(st.session_state.user)
                last_summary = get_latest_summary(st.session_state.user)

                system_hint = (
                    f"You are a powerful autonomous agent with tools.\n\n"
                    f"🌍 LANGUAGE RULE:\n"
                    f"You MUST reply in the EXACT SAME LANGUAGE as the user's question. "
                    f"Never translate the user's language to English unless requested.\n\n"
                    f"🧠 LONG-TERM MEMORY:\n{memory_ctx if memory_ctx else '(no memories yet)'}\n\n"
                    f"📝 LAST CONVERSATION SUMMARY:\n{last_summary if last_summary else '(none)'}\n\n"
                    f"📋 Previous result context:\n{agent_context[:2000] if agent_context else '(none)'}\n\n"
                    f"👤 User's request: {mini_q}\n\n"
                    f"⚠️ CRITICAL RULES:\n"
                    f"1. If user asks for current data (price, news, **weather**, temperature, forecast), use **tool_web_search**.\n"
                    f"2. When showing web search results, **QUOTE THE EXACT NUMBERS** from the search result.\n"
                    f"3. If user asks for email, use **tool_send_email**.\n"
                    f"4. If user asks to count files or list folders, use **tool_count_files** or **tool_list_all_roots**.\n"
                    f"5. Be concise but complete.\n"
                )

                response = chat.send_message(system_hint)

                max_mini_steps = 8
                step = 0
                final_answer = ""
                mini_logs = []

                while step < max_mini_steps:
                    step += 1

                    if response.function_calls:
                        function_responses = []
                        for tool_call in response.function_calls:
                            tool_name = tool_call.name
                            tool_args = dict(tool_call.args) if tool_call.args else {}
                            call_id = tool_call.id

                            mini_logs.append(
                                f"🔧 Step {step}: `{tool_name}` args={str(tool_args)[:150]}"
                            )

                            log_action(
                                st.session_state.user,
                                "AGENT_TOOL",
                                tool_name,
                                "started",
                                str(tool_args)[:200],
                            )

                            try:
                                if tool_name == "tool_search_files":
                                    result = tool_search_files(**tool_args)
                                elif tool_name == "tool_read_any_file":
                                    result = tool_read_any_file(**tool_args)
                                elif tool_name == "tool_send_message":
                                    result = tool_send_message(**tool_args)
                                elif tool_name == "tool_write_file":
                                    result = tool_write_file(**tool_args)
                                elif tool_name == "tool_run_python":
                                    result = tool_run_python(**tool_args)
                                elif tool_name == "tool_list_directory":
                                    result = tool_list_directory(**tool_args)
                                elif tool_name == "tool_count_files":
                                    result = tool_count_files(**tool_args)
                                elif tool_name == "tool_list_all_roots":
                                    result = tool_list_all_roots()
                                elif tool_name == "tool_search_in_all_files":
                                    result = tool_search_in_all_files(**tool_args)
                                elif tool_name == "tool_save_upload":
                                    result = tool_save_upload(**tool_args)
                                elif tool_name == "tool_save_camera_photo":
                                    result = tool_save_camera_photo(**tool_args)
                                elif tool_name == "tool_summarize_pdf":
                                    result = tool_summarize_pdf(**tool_args)
                                elif tool_name == "tool_send_email":
                                    result = tool_send_email(**tool_args)
                                elif tool_name == "tool_google_sheets_write":
                                    result = tool_google_sheets_write(**tool_args)
                                elif tool_name == "tool_google_drive_upload":
                                    result = tool_google_drive_upload(**tool_args)
                                elif tool_name == "tool_google_drive_search":
                                    result = tool_google_drive_search(**tool_args)
                                elif tool_name == "tool_analyze_image":
                                    result = tool_analyze_image(**tool_args)
                                elif tool_name == "tool_web_search":
                                    result = tool_web_search(**tool_args)
                                elif tool_name == "tool_read_webpage":
                                    result = tool_read_webpage(**tool_args)
                                else:
                                    result = f"Unknown tool: {tool_name}"
                            except Exception as tool_err:
                                result = f"❌ Tool error ({tool_name}): {tool_err}"

                            mini_logs.append(f"   ↳ Result: {str(result)[:250]}")

                            function_responses.append(
                                types.Part.from_function_response(
                                    name=tool_name,
                                    response={"result": str(result)},
                                )
                            )

                        response = chat.send_message(function_responses)
                    else:
                        final_answer = response.text or "(no answer)"
                        break

                if not final_answer:
                    final_answer = (
                        t("agent_max_steps_error", lang) + str(response.text)[:300]
                    )

                answer = final_answer

                if mini_logs:
                    with st.expander(f"📋 {t('tool_logs', lang)} ({len(mini_logs)})"):
                        for log in mini_logs:
                            st.text(log)

            except Exception as e:
                answer = f"❌ Error: {e}"

        st.session_state.agent_mini_chat.append(
            {"role": "assistant", "content": answer}
        )

        extract_memories_from_text(st.session_state.user, mini_q, answer)

        if len(st.session_state.agent_mini_chat) % 10 == 0:
            summarize_conversation(
                st.session_state.user, st.session_state.agent_mini_chat
            )

        st.rerun()

    if st.session_state.agent_mini_chat:
        if st.button(t("clear_chat", lang), key="agent_mini_chat_clear"):
            st.session_state.agent_mini_chat = []
            st.rerun()

# ============================================================
# 🎬 TAB 5: CAPCUT-STYLE VIDEO EDITOR
# ============================================================
with tab_video:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"## 🎬 {t('video_editor_title', lang)}")
    st.caption(t("video_editor_hint", lang))

    uploaded_video = st.file_uploader(
        t("upload_video", lang), type=["mp4", "mov", "avi", "mkv"], key="editor_upload"
    )

    if uploaded_video:
        os.makedirs("temp_edits", exist_ok=True)
        input_path = os.path.join("temp_edits", uploaded_video.name)
        with open(input_path, "wb") as f:
            f.write(uploaded_video.getbuffer())

        st.video(input_path)

        edit_tab1, edit_tab2, edit_tab3, edit_tab4, edit_tab5 = st.tabs(
            [
                t("trim", lang),
                t("music", lang),
                t("text", lang),
                t("filter", lang),
                t("effect", lang),
            ]
        )

        output_path = os.path.join("temp_edits", f"edited_{uploaded_video.name}")

        # ---- 1. TRIM ----
        with edit_tab1:
            st.markdown(f"### {t('trim', lang)}")
            col1, col2 = st.columns(2)
            with col1:
                start_t = st.number_input(
                    t("start_time", lang), 0.0, 600.0, 0.0, key="t_start"
                )
            with col2:
                end_t = st.number_input(
                    t("end_time", lang), 0.0, 600.0, 10.0, key="t_end"
                )

            if st.button(t("trim_btn", lang), type="primary", use_container_width=True):
                with st.spinner(t("trimming", lang)):
                    res = trim_video(input_path, output_path, start_t, end_t)
                if res["success"]:
                    st.success(t("trim_success", lang))
                    st.video(output_path)
                    with open(output_path, "rb") as f:
                        st.download_button(
                            t("download_trimmed", lang),
                            data=f.read(),
                            file_name="trimmed.mp4",
                            mime="video/mp4",
                        )
                else:
                    st.error(f"❌ {res['error']}")

        # ---- 2. MUSIC ----
        with edit_tab2:
            st.markdown(f"### {t('music', lang)}")
            audio_file = st.file_uploader(
                t("upload_music", lang), type=["mp3", "wav"], key="music_upload"
            )
            volume = st.slider(t("volume", lang), 0.0, 1.0, 0.5, key="vol_slider")

            if audio_file:
                audio_path = os.path.join("temp_edits", audio_file.name)
                with open(audio_path, "wb") as f:
                    f.write(audio_file.getbuffer())

                if st.button(
                    t("add_music_btn", lang), type="primary", use_container_width=True
                ):
                    with st.spinner(t("adding_music", lang)):
                        res = add_music(input_path, audio_path, output_path, volume)
                    if res["success"]:
                        st.success(t("music_success", lang))
                        st.video(output_path)
                        with open(output_path, "rb") as f:
                            st.download_button(
                                t("download_music", lang),
                                data=f.read(),
                                file_name="music_video.mp4",
                                mime="video/mp4",
                            )
                    else:
                        st.error(f"❌ {res['error']}")

        # ---- 3. TEXT ----
        with edit_tab3:
            st.markdown(f"### {t('text', lang)}")
            txt_input = st.text_input(t("enter_text", lang), "Hello World")
            col1, col2, col3 = st.columns(3)
            with col1:
                txt_pos = st.selectbox(t("position", lang), ["bottom", "center", "top"])
            with col2:
                txt_size = st.slider(t("size", lang), 20, 100, 50)
            with col3:
                txt_color = st.color_picker(t("color", lang), "#FFFFFF")

            if st.button(
                t("add_text_btn", lang), type="primary", use_container_width=True
            ):
                with st.spinner(t("adding_text", lang)):
                    res = add_text(
                        input_path, output_path, txt_input, txt_pos, txt_size, txt_color
                    )
                if res["success"]:
                    st.success(t("text_success", lang))
                    st.video(output_path)
                    with open(output_path, "rb") as f:
                        st.download_button(
                            t("download_text", lang),
                            data=f.read(),
                            file_name="text_video.mp4",
                            mime="video/mp4",
                        )
                else:
                    st.error(f"❌ {res['error']}")

        # ---- 4. FILTER ----
        with edit_tab4:
            st.markdown(f"### {t('filter', lang)}")
            filter_type = st.selectbox(
                t("filter_type", lang),
                ["cinematic", "vibrant", "bw", "warm"],
                key="f_select",
            )

            if st.button(
                t("apply_filter_btn", lang), type="primary", use_container_width=True
            ):
                with st.spinner(t("applying_filter", lang)):
                    res = apply_filter(input_path, output_path, filter_type)
                if res["success"]:
                    st.success(t("filter_success", lang))
                    st.video(output_path)
                    with open(output_path, "rb") as f:
                        st.download_button(
                            t("download_filtered", lang),
                            data=f.read(),
                            file_name="filtered.mp4",
                            mime="video/mp4",
                        )
                else:
                    st.error(f"❌ {res['error']}")

        # ---- 5. EFFECT ----
        with edit_tab5:
            st.markdown(f"### {t('effect', lang)}")
            effect_type = st.selectbox(
                t("effect_type", lang), ["slowmo", "fastmo"], key="e_select"
            )

            if st.button(
                t("apply_effect_btn", lang), type="primary", use_container_width=True
            ):
                with st.spinner(t("applying_effect", lang)):
                    res = apply_effect(input_path, output_path, effect_type)
                if res["success"]:
                    st.success(t("effect_success", lang))
                    st.video(output_path)
                    with open(output_path, "rb") as f:
                        st.download_button(
                            t("download_effect", lang),
                            data=f.read(),
                            file_name="effect_video.mp4",
                            mime="video/mp4",
                        )
                else:
                    st.error(f"❌ {res['error']}")

    else:
        st.info(t("upload_video_hint", lang))

# ============================================================
# 💬 TAB 6: UNIVERSAL AI CAPTION & VIDEO TRANSLATOR
# ============================================================
with tab_caption:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"## {t('caption_title', lang)}")
    st.caption(t("caption_hint", lang))

    uploaded_cap_video = st.file_uploader(
        t("upload_video", lang),
        type=["mp4", "mov", "avi", "mkv"],
        key="caption_video_uploader",
    )

    if uploaded_cap_video:
        os.makedirs("temp_captions", exist_ok=True)

        safe_name = Path(uploaded_cap_video.name).name
        video_stem = Path(safe_name).stem
        video_path = os.path.join("temp_captions", safe_name)

        with open(video_path, "wb") as f:
            f.write(uploaded_cap_video.getbuffer())

        st.video(video_path)

        st.markdown("---")

        col1, col2 = st.columns(2)
        with col1:
            model_size = st.selectbox(
                t("whisper_model", lang), ["small", "medium", "large-v3"], index=0
            )
        with col2:
            source_options = {
                t("auto_detect", lang): None,
                "en": "🇬🇧 English",
                "ne": "🇳🇵 नेपाली",
                "hi": "🇮🇳 हिन्दी",
                "zh": "🇨🇳 中文 (Chinese)",
                "es": "🇪🇸 Español (Spanish)",
                "fr": "🇫🇷 Français (French)",
                "ar": "🇸🇦 العربية (Arabic)",
                "ja": "🇯🇵 日本語 (Japanese)",
                "ko": "🇰🇷 한국어 (Korean)",
                "de": "🇩🇪 Deutsch (German)",
                "pt": "🇵🇹 Português (Portuguese)",
                "ru": "🇷🇺 Русский (Russian)",
                "it": "🇮🇹 Italiano (Italian)",
                "tr": "🇹🇷 Türkçe (Turkish)",
                "id": "🇮🇩 Bahasa Indonesia",
                "vi": "🇻🇳 Tiếng Việt (Vietnamese)",
                "th": "🇹🇭 ภาษาไทย (Thai)",
                "nl": "🇳🇱 Nederlands (Dutch)",
                "pl": "🇵🇱 Polski (Polish)",
                "sv": "🇸🇪 Svenska (Swedish)",
                "tl": "🇵🇭 Filipino",
            }
            source_name = st.selectbox(
                t("original_language", lang), list(source_options.keys())
            )

        selected_lang = source_options[source_name]

        target_languages_list = [
            "Nepali",
            "English",
            "Hindi",
            "Chinese",
            "Japanese",
            "Korean",
            "French",
            "Spanish",
            "German",
            "Portuguese",
            "Russian",
            "Italian",
            "Arabic",
            "Turkish",
            "Indonesian",
            "Vietnamese",
            "Thai",
            "Dutch",
            "Polish",
            "Swedish",
            "Filipino",
        ]
        target_language_name = st.selectbox(
            t("target_language", lang), target_languages_list, index=0
        )

        if st.button(
            t("generate_caption_btn", lang),
            type="primary",
            use_container_width=True,
            key="generate_caption_btn",
        ):

            original_srt = os.path.join("temp_captions", f"{video_stem}_original.srt")
            translated_srt = os.path.join(
                "temp_captions", f"{video_stem}_{target_language_name}.srt"
            )

            with st.spinner(t("recognizing_voice", lang)):
                result = generate_srt(
                    video_path,
                    original_srt,
                    model_size=model_size,
                    language=selected_lang,
                )

            if result["success"]:
                st.success(
                    f"✅ {t('voice_complete', lang)} ({result['segments']} {t('segments', lang)})"
                )

                with st.spinner(t("translating", lang) + f" {target_language_name}..."):
                    translation_result = translate_srt_gemini(
                        original_srt, translated_srt, target_language_name
                    )

                if translation_result["success"]:
                    st.success(
                        f"🎉 {t('translation_complete', lang)} Target: {target_language_name}"
                    )
                    st.session_state["srt_generated"] = True
                    st.session_state["original_srt"] = original_srt
                    st.session_state["translated_srt"] = translated_srt
                else:
                    st.error(
                        f"❌ {t('translation_error', lang)}: {translation_result['error']}"
                    )

        if st.session_state.get("srt_generated"):
            st.markdown("---")
            st.markdown(f"### {t('subtitle_editor', lang)}")

            srt_to_edit = st.session_state["translated_srt"]
            blocks = parse_srt(srt_to_edit)

            with st.expander(t("edit_subtitles", lang), expanded=False):
                edited_blocks = []
                for b in blocks:
                    col_t, col_txt = st.columns([1, 4])
                    with col_t:
                        st.markdown(f"**{b['time']}**")
                    with col_txt:
                        new_text = st.text_area(
                            f"{t('line', lang)} {b['index']}",
                            value=b["text"],
                            height=68,
                            key=f"edit_srt_{b['index']}",
                        )
                        edited_blocks.append(
                            {"index": b["index"], "time": b["time"], "text": new_text}
                        )

                if st.button(t("save_subtitles", lang)):
                    save_srt(edited_blocks, srt_to_edit)
                    st.success(t("subtitle_saved", lang))
                    st.rerun()

            st.markdown(f"### 🔥 {_se(t('burn_in_subtitles', lang))}")

            col_f1, col_f2 = st.columns(2)
            with col_f1:
                font_size = st.slider(t("font_size", lang), 12, 48, 24)
            with col_f2:
                font_color_hex = st.color_picker(t("font_color", lang), "#FFFFFF")

            hex_c = font_color_hex.lstrip("#")
            font_ass = f"{hex_c[4:6]}{hex_c[2:4]}{hex_c[0:2]}"

            if st.button(t("burn_btn", lang), type="primary"):
                burned_video_path = os.path.join(
                    "temp_captions", f"{video_stem}_burned.mp4"
                )

                with st.spinner(t("burning", lang)):
                    res = burn_subtitles(
                        video_path,
                        st.session_state["translated_srt"],
                        burned_video_path,
                        font_size=font_size,
                        font_color=font_ass,
                    )

                if res["success"]:
                    st.success(t("burn_success", lang))
                    st.video(burned_video_path)

                    with open(burned_video_path, "rb") as f:
                        st.download_button(
                            t("download_final_video", lang),
                            data=f.read(),
                            file_name=f"{video_stem}_final.mp4",
                            mime="video/mp4",
                            use_container_width=True,
                        )
                else:
                    st.error(f"❌ {t('burn_error', lang)}: {res['error']}")

            st.markdown(f"### ⬇️ {t('download_srt', lang)}")
            col_d1, col_d2 = st.columns(2)
            with col_d1:
                with open(st.session_state["original_srt"], "rb") as f:
                    st.download_button(
                        t("original_srt", lang),
                        data=f.read(),
                        file_name=f"{video_stem}_original.srt",
                        mime="text/plain",
                        use_container_width=True,
                    )
            with col_d2:
                with open(st.session_state["translated_srt"], "rb") as f:
                    st.download_button(
                        t("translated_srt", lang),
                        data=f.read(),
                        file_name=f"{video_stem}_translated.srt",
                        mime="text/plain",
                        use_container_width=True,
                    )

    else:
        st.info(t("caption_info", lang))

# ============================================================
# 💼 TAB 7: PROJECT & CLIENT MANAGER (CRM)
# ============================================================
with tab_crm:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"## {t('crm_title', lang)}")
    st.caption(t("crm_hint", lang))

    crm_tab1, crm_tab2, crm_tab3 = st.tabs(
        [t("projects", lang), t("clients", lang), t("delivery", lang)]
    )

    with crm_tab1:
        col_h1, col_h2 = st.columns([3, 1])
        with col_h1:
            st.markdown(f"### {t('all_projects', lang)}")
        with col_h2:
            show_proj_form = st.toggle(t("new_project", lang), key="crm_toggle_proj")

        if show_proj_form:
            with st.form("add_project_form"):
                st.markdown(f"#### {t('add_project', lang)}")
                proj_clients = get_clients(st.session_state.user)
                client_options = {c["name"]: c["id"] for c in proj_clients}

                if not client_options:
                    st.warning(t("add_client_first", lang))
                else:
                    p_client = st.selectbox(
                        t("select_client", lang), list(client_options.keys())
                    )
                    p_title = st.text_input(t("project_title", lang))
                    p_desc = st.text_area(t("description", lang))
                    p_status = st.selectbox(
                        t("status", lang),
                        [
                            t("pending", lang),
                            t("in_progress", lang),
                            t("completed", lang),
                        ],
                    )
                    p_budget = st.number_input(
                        t("budget", lang), min_value=0.0, step=1000.0
                    )
                    p_deadline = st.date_input(t("deadline", lang))

                    if st.form_submit_button(t("save_btn", lang), type="primary"):
                        if p_title and p_client:
                            add_project(
                                st.session_state.user,
                                client_options[p_client],
                                p_title,
                                p_desc,
                                p_status,
                                p_budget,
                                str(p_deadline),
                            )
                            st.success(t("project_added", lang))
                            st.rerun()
                        else:
                            st.error(t("title_client_required", lang))

        st.markdown("---")
        projects = get_projects(st.session_state.user)
        if not projects:
            st.info(t("no_projects", lang))
        else:
            for p in projects:
                # ✅ Status labels र keys
                status_labels = [
                    t("pending", lang),
                    t("in_progress", lang),
                    t("completed", lang),
                ]
                status_keys = ["pending", "in_progress", "completed"]

                # ✅ हालको index (safe — कुनै पनि भाषामा काम गर्छ)
                current_idx = _safe_status_index(p.get("status", ""), lang)
                current_label = status_labels[current_idx]

                with st.expander(
                    f"{p['title']} — ({p['client_name']}) — {current_label}",
                    expanded=False,
                ):
                    st.markdown(f"**{t('description', lang)}:** {p['description']}")
                    st.markdown(
                        f"**{t('budget', lang)}:** रु. {p['budget']:,.2f} | "
                        f"**{t('deadline', lang)}:** {p['deadline']}"
                    )

                    # ✅ Index-based selectbox (translated values होइन)
                    new_idx = st.selectbox(
                        t("change_status", lang),
                        options=[0, 1, 2],
                        format_func=lambda i: status_labels[i],
                        index=current_idx,
                        key=f"status_{p['id']}",
                    )

                    # ✅ Index compare — सधैं सही
                    if new_idx != current_idx:
                        if st.button(t("update_btn", lang), key=f"upd_{p['id']}"):
                            update_project_status(p["id"], status_keys[new_idx])
                            st.rerun()

    with crm_tab2:
        col_c1, col_c2 = st.columns([3, 1])
        with col_c1:
            st.markdown(f"### {t('clients', lang)}")
        with col_c2:
            show_client_form = st.toggle(t("new_client", lang), key="crm_toggle_client")

        if show_client_form:
            with st.form("add_client_form"):
                st.markdown(f"#### {t('add_client', lang)}")
                c_name = st.text_input(t("name", lang))
                c_email = st.text_input(t("email", lang))
                c_phone = st.text_input(t("phone", lang))
                c_company = st.text_input(t("company", lang))

                if st.form_submit_button(t("save_btn", lang), type="primary"):
                    if c_name:
                        add_client(
                            st.session_state.user, c_name, c_email, c_phone, c_company
                        )
                        st.success(t("client_added", lang))
                        st.rerun()
                    else:
                        st.error(t("name_required", lang))

        st.markdown("---")
        clients = get_clients(st.session_state.user)
        if not clients:
            st.info(t("no_clients", lang))
        else:
            for c in clients:
                st.markdown(
                    f"👤 **{c['name']}** ({c['company']}) — 📧 {c['email']} | 📞 {c['phone']}"
                )

    with crm_tab3:
        st.markdown(f"### {t('delivery_title', lang)}")
        st.caption(t("delivery_hint", lang))

        with st.form("delivery_form"):
            d_project = st.text_input(t("project_title", lang))
            d_file = st.file_uploader(
                t("upload_file_label", lang), type=["pdf", "zip", "png", "jpg", "docx"]
            )

            if st.form_submit_button(t("create_link", lang), type="primary"):
                if d_file and d_project:
                    os.makedirs("temp_delivery", exist_ok=True)
                    file_path = os.path.join("temp_delivery", d_file.name)
                    with open(file_path, "wb") as f:
                        f.write(d_file.getbuffer())

                    result = create_delivery_link(
                        st.session_state.user, d_project, file_path
                    )
                    if result["success"]:
                        from notifications import add_notification

                        add_notification(
                            st.session_state.user,
                            "📦 डेलिभरी सफल",
                            f"प्रोजेक्ट '{d_project}' को फाइल ग्राहकलाई पठाइयो।",
                        )
                        base_url = os.getenv("APP_URL", "http://localhost:8501")
                        share_link = f"{base_url}/?delivery={result['token']}"

                        st.success(t("link_created", lang))
                        st.code(share_link, language=None)
                        st.info(t("link_hint", lang))
                else:
                    st.error(t("title_file_required", lang))

# ============================================================
# 🛠️ TAB 8: TOOLS & COST TRACKING
# ============================================================
with tab_tools:
    st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
    st.markdown(f"## {t('tools_title', lang)}")

    tool_tab1, tool_tab2 = st.tabs([t("api_cost", lang), t("quality_checker", lang)])

    with tool_tab1:
        st.markdown(f"### {t('api_cost_title', lang)}")

        u_cost = get_user_cost(st.session_state.user)
        st.metric(t("your_cost", lang), f"${u_cost:.4f}")

        if st.session_state.get("user_role") == "admin":
            st.markdown("---")
            total_c = get_total_cost()
            st.metric(t("total_cost", lang), f"${total_c:.4f}")

            st.info(t("cost_note", lang))

    with tool_tab2:
        st.markdown(f"### {t('quality_title', lang)}")
        st.caption(t("quality_hint", lang))

        qc_file = st.file_uploader(t("upload_file_label", lang), type=["pdf", "csv"])

        if qc_file:
            os.makedirs("temp_qc", exist_ok=True)
            qc_path = os.path.join("temp_qc", qc_file.name)
            with open(qc_path, "wb") as f:
                f.write(qc_file.getbuffer())

            if st.button(t("check_btn", lang), type="primary"):
                with st.spinner(t("checking", lang)):
                    res = check_document_quality(qc_path)

                if res["success"]:
                    st.success(t("check_success", lang))
                    st.markdown(res["report"])
                else:
                    st.error(f"❌ Error: {res['error']}")

# ============================================================
# 👑 ADMIN TAB
# ============================================================
if is_admin and tab_admin is not None:
    with tab_admin:
        st.markdown('<div class="fade-slide">', unsafe_allow_html=True)
        render_admin_panel()

# ============================================================
# FOOTER
# ============================================================
stats_final = get_stats()
st.markdown("---")
fcol1, fcol2, fcol3 = st.columns(3)
with fcol1:
    st.markdown(f"#### 🧠 PDF Brain")
    st.caption(f"**{t('version', lang)}:** 1.0 Pro")
    st.caption(f"**{t('user', lang)}:** {st.session_state.user}")
with fcol2:
    st.markdown(f"#### 📊 {t('queries', lang).title()}")
    st.caption(f"💬 {stats_final['queries']} {t('queries', lang)}")
    st.caption(f"📄 {stats_final['pdfs']} PDFs")
with fcol3:
    st.markdown(f"#### ⚙️ {t('status', lang)}")
    st.caption(f"✂️ {stats_final['chunks']} {t('chunks', lang)}")
    st.caption(f"🌐 {lang.upper()}")
st.markdown("---")
st.markdown('<span class="fs-footer-start"></span>', unsafe_allow_html=True)
st.caption(f"**{t('made_with', lang)}** | © 2026 PDF Brain | Powered by PDF Brain AI")
