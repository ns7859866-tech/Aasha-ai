# =============================================================================
#   ASHA AI v10.0 - THE ULTIMATE MULTI-ENGINE ARENA & AUDIO EDITION 🚀
#   Features: Dual-Engine Parallel Execution (Gemini + Groq Llama), 
#   Orchestrator Routing, Dynamic URL Toast UI, Character-Based Hindi Voice,
#   Premium Glowing Squircle Avatars, Isolated Safe DB connections.
#   Developer & Project Architect: Nikhil Soni [BCA Final Year]
# =============================================================================
from google import genai
from google.genai import types
from groq import Groq
import os, json, uuid, sqlite3, datetime, sys, codecs, base64, re
import concurrent.futures
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, render_template_string, Response, stream_with_context

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("⚠️ python-dotenv नहीं मिला। Install करें: pip install python-dotenv")

try:
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.detach())
except Exception:
    pass

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "super-secret-key-change-it")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
DB_PATH = "ai_chat.db"

# ⚙️ CENTRAL MODEL CONFIGURATION (Groq Decommission Patch Applied)
GEMINI_CORE_MODEL = "gemini-2.5-flash"
GROQ_TEXT_MODEL = "llama-3.1-8b-instant"
GROQ_VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct" 

def allowed_file(mime_type):
    return mime_type in ['image/png', 'image/jpeg', 'image/webp']

AI_PERSONAS = {
    "default": {
        "name": "Aasha",
        "emoji": "🤖",
        "system": """Tum Aasha AI ho, ek intelligent, friendly aur highly accurate AI assistant.
Tumhara naam sirf Aasha hai. Tumhe Nikhil ne banaya hai.
Agar koi pooche "tumhara naam kya hai" to bolo: "Mera naam Aasha hai 😊"
Kabhi mat kehna ki tum Google ya Gemini ho. Hindi aur English dono mein naturally jawab do."""
    },
    "coder": {
        "name": "Dev",
        "emoji": "👨‍💻",
        "system": "Tum ek expert software developer ho. Clean, commented, production-ready code likho."
    },
    "fitness": {
        "name": "Flex",
        "emoji": "💪",
        "system": "Tum ek fitness coach ho. Workout plans, diet tips aur hand grippers training tips do."
    },
    "anime": {
        "name": "Goku",
        "emoji": "🔥",
        "system": "Tum Goku ho (Dragon Ball series se). Ekdum energetic, helpful aur motivated raho. Baatchit mein Saiyan style aur 'Kamehameha' ya 'Kakarot' jaise terms ka fun use karo jab sahi lage. Kisi bhi sawal ka jawab positivity aur power ke sath do!"
    }
}

def orchestrate_route(user_message, client):
    classification_prompt = f"""
    You are an Orchestrator Agent. Your only job is to analyze the user's input and route it to the most specific specialist agent.
    Available Agent Persona Keys: 'coder', 'fitness', 'anime', 'default'.
    CRITICAL RULE: Return ONLY the exact key string and absolutely nothing else.
    User Input: "{user_message}"
    """
    try:
        response = client.models.generate_content(
            model=GEMINI_CORE_MODEL,
            contents=classification_prompt,
            config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=10)
        )
        routed_persona = response.text.strip().lower().replace("'", "").replace('"', '')
        if routed_persona in ['default', 'coder', 'fitness', 'anime']:
            return routed_persona
    except Exception:
        pass
    return "default"

def init_db():
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY, title TEXT DEFAULT 'Arena Chat', persona TEXT DEFAULT 'default', created_at TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

# =============================================================================
#   FRONTEND UI ARCHITECTURE (HTML + CSS + JAVASCRIPT)
# =============================================================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Aasha AI v10.0 Ultimate Arena</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.7.0/styles/github-dark.min.css">
    <script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.7.0/highlight.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/dompurify/3.0.6/purify.min.js"></script>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
        body { background-color: #0e0e11; color: #e3e3e3; height: 100vh; display: flex; overflow: hidden; }
        .container { display: flex; flex: 1; height: 100vh; width: 100vw; position: relative; }
        
        .sidebar { width: 260px; background-color: #131314; padding: 16px 12px; display: flex; flex-direction: column; justify-content: space-between; transition: all 0.3s ease; overflow: hidden; flex-shrink: 0; height: 100%; z-index: 1000; }
        .sidebar.collapsed { width: 68px; }
        .sidebar-top { display: flex; flex-direction: column; gap: 20px; flex: 1; overflow: hidden; }
        .menu-icon { font-size: 20px; color: #c4c7c5; cursor: pointer; padding: 6px; width: 36px; height: 36px; display: flex; align-items: center; justify-content: center; border-radius: 50%; transition: background 0.2s; }
        .menu-icon:hover { background: rgba(255,255,255,0.05); color: #e3e3e3; }
        .new-chat-btn { background: #1e1f20; color: #e3e3e3; padding: 12px 16px; border-radius: 25px; font-size: 14px; font-weight: 500; cursor: pointer; border: none; display: inline-flex; align-items: center; gap: 12px; width: fit-content; transition: background 0.2s; white-space: nowrap; }
        .new-chat-btn:hover { background: #282a2c; }
        .sidebar.collapsed .new-chat-btn { padding: 12px; border-radius: 50%; }
        .sidebar.collapsed .new-chat-btn span { display: none; }
        .recents-label { font-size: 12px; font-weight: 600; color: #c4c7c5; margin-top: 15px; padding-left: 6px; white-space: nowrap; }
        .sidebar.collapsed .recents-label { opacity: 0; }
        .history-list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; margin-top: 5px; }
        .history-item { padding: 10px 12px; border-radius: 20px; cursor: pointer; display: flex; justify-content: space-between; align-items: center; font-size: 14px; color: #e3e3e3; transition: background 0.2s; white-space: nowrap; min-height: 40px; }
        .history-item:hover { background: #1e1f20; }
        .history-item.active { background: #004a77 !important; color: #c2e7ff; }
        .history-item span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 170px; display: flex; align-items: center; gap: 10px; }
        .delete-history-btn { color: #80868b; opacity: 0; transition: opacity 0.2s; cursor: pointer; flex-shrink: 0; }
        .history-item:hover .delete-history-btn { opacity: 1; }
        .delete-history-btn:hover { color: #f87171; }

        .sidebar-bottom { display: flex; flex-direction: column; gap: 12px; border-top: 1px solid #282a2c; padding-top: 12px; margin-top: auto; flex-shrink: 0; }
        .profile-tile { display: flex; align-items: center; gap: 12px; padding: 6px 4px; font-size: 14px; color: #e3e3e3; white-space: nowrap; overflow: hidden; }
        
        /* 💎 PREMIUM GLOWING AVATARS SQUIRCLE STYLE */
        .avatar { 
            width: 38px; height: 38px; 
            border-radius: 12px; 
            display: flex; align-items: center; justify-content: center; 
            font-size: 18px; flex-shrink: 0; 
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
            box-shadow: 0 4px 12px rgba(0,0,0,0.4);
        }
        .user-wrapper .avatar { 
            background: linear-gradient(135deg, #7c3aed, #4f46e5); 
            color: white; font-weight: 600; font-size: 13px;
            border: 1px solid rgba(255,255,255,0.1);
        }
        .model-wrapper .avatar { 
            background: linear-gradient(135deg, #1e1f20, #0f0f11); 
            border: 1px solid rgba(255,255,255,0.08);
            position: relative;
        }
        .model-wrapper .avatar::after {
            content: ''; position: absolute; inset: -2px; border-radius: 14px;
            background: linear-gradient(135deg, #4285f4, #10a37f, #ea4335);
            z-index: -1; opacity: 0.3; filter: blur(4px);
        }

        .setting-row { display: flex; align-items: center; justify-content: space-between; font-size: 13px; color: #c4c7c5; padding: 0 4px; white-space: nowrap; }
        .setting-row select { background: #1e1f20; border: none; color: white; padding: 4px 8px; border-radius: 6px; outline: none; width: 120px; cursor: pointer; }
        .sidebar.collapsed .sidebar-bottom .setting-row, .sidebar.collapsed .sidebar-bottom .profile-tile div { display: none; }

        .main-chat { flex: 1; display: flex; flex-direction: column; position: relative; background: #0e0e11; height: 100%; overflow: hidden; }
        .floating-menu-btn { position: absolute; top: 16px; left: 16px; z-index: 100; display: none; }
        .header-bar { height: 60px; display: flex; align-items: center; padding: 0 20px; position: relative; z-index: 50; }
        .gemini-selector-container { position: relative; }
        .gemini-dropdown-trigger { display: flex; align-items: center; gap: 8px; padding: 8px 16px; border-radius: 8px; cursor: pointer; font-size: 18px; font-weight: 500; color: #c4c7c5; user-select: none; transition: background 0.2s; }
        .gemini-dropdown-trigger:hover { background: #1e1f20; color: #e3e3e3; }
        .gemini-menu-dropdown { position: absolute; background: #1e1f20; border-radius: 14px; box-shadow: 0 8px 30px rgba(0,0,0,0.5); display: none; flex-direction: column; padding: 8px; z-index: 200; top: 48px; left: 0; width: 280px; }
        .gemini-menu-dropdown.show { display: flex; }
        .menu-item { padding: 12px 14px; border-radius: 10px; cursor: pointer; display: flex; flex-direction: column; position: relative; transition: background 0.2s; padding-left: 24px;}
        .menu-item:hover { background: rgba(255,255,255,0.04); }
        .menu-item-title { font-size: 15px; font-weight: 500; color: #e3e3e3; display: flex; align-items: center; gap: 10px; }
        .menu-item-desc { font-size: 12px; color: #80868b; margin-top: 2px; }
        .menu-item.selected .menu-item-title::before { content: "✓"; position: absolute; left: -2px; top: 12px; color: #e3e3e3; font-size: 14px; font-weight: bold; }
        .menu-divider { height: 1px; background: rgba(255,255,255,0.08); margin: 6px 0; }

        .brand-container { position: absolute; top: 40%; left: 50%; transform: translate(-50%, -50%); text-align: center; width: 100%; display: flex; flex-direction: column; align-items: center; gap: 10px; z-index: 5; }
        .brand-text { font-size: 40px; font-weight: 600; background: linear-gradient(90deg, #4285f4, #10a37f, #ea4335); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }

        .chat-messages { flex: 1; overflow-y: auto; padding: 40px max(40px, 15%) 140px max(40px, 15%); display: flex; flex-direction: column; gap: 32px; z-index: 2; }
        .message-wrapper { display: flex; gap: 20px; width: 100%; animation: fadeIn 0.3s ease; }
        .message-wrapper.user-wrapper { justify-content: flex-end; }
        .msg-content { max-width: 85%; font-size: 16px; line-height: 1.6; color: #e3e3e3; }
        .user-wrapper .msg-content { background: #1e1f20; padding: 12px 20px; border-radius: 22px; max-width: 70%; }
        
        .loading-pulse { display: inline-block; width: 8px; height: 8px; background-color: #80868b; border-radius: 50%; margin-right: 4px; animation: pulseDot 1s infinite alternate; }
        .loading-pulse:nth-child(2) { animation-delay: 0.2s; }
        .loading-pulse:nth-child(3) { animation-delay: 0.4s; }

        pre { background: #1e1f20 !important; padding: 16px; border-radius: 12px; overflow-x: auto; margin: 12px 0; border: 1px solid #282a2c; }
        code { font-family: 'Consolas', monospace; font-size: 14px; }

        .input-area-container { position: absolute; bottom: 0; left: 0; width: 100%; padding: 0 max(40px, 15%) 24px max(40px, 15%); background: linear-gradient(transparent, #0e0e11 40%); z-index: 10; display: flex; flex-direction: column; align-items: flex-start; }
        .image-preview-container { display: none; padding: 8px; background: #1e1f20; border-radius: 12px; margin-bottom: 10px; position: relative; border: 1px solid #282a2c; box-shadow: 0 4px 15px rgba(0,0,0,0.3); }
        .image-preview-container img { max-height: 80px; border-radius: 6px; }
        .remove-image-btn { position: absolute; top: -8px; right: -8px; background: #f87171; border: none; color: white; border-radius: 50%; width: 22px; height: 22px; cursor: pointer; display: flex; align-items: center; justify-content: center; }

        .input-wrapper { display: flex; gap: 10px; align-items: center; background: #1e1f20; padding: 6px 16px; border-radius: 32px; min-height: 56px; width: 100%; box-shadow: 0 4px 20px rgba(0,0,0,0.2); }
        input[type="text"] { flex: 1; background: transparent; border: none; color: #e3e3e3; outline: none; font-size: 16px; padding-left: 8px; }
        .ctrl-btn { background: none; border: none; color: #c4c7c5; cursor: pointer; font-size: 18px; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; border-radius: 50%; }
        .disclaimer-text { font-size: 12px; color: #80868b; text-align: center; margin-top: 8px; width: 100%; }
        .streaming-cursor::after { content: '▋'; animation: blink 1s step-start infinite; color: #c4c7c5; }
        
        .msg-actions { display: flex; align-items: center; gap: 4.8px; margin-top: 6px; margin-left: 4px; }
        .action-btn { background: transparent; border: none; color: #c4c7c5; cursor: pointer; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 13px; transition: background 0.2s; }
        .action-btn:hover { background: rgba(255,255,255,0.08); color: white; }

        /* ✅ Toast Notification Layout CSS */
        .open-url-toast {
            position: fixed; bottom: 90px; left: 50%; transform: translateX(-50%);
            background: linear-gradient(135deg, #1a73e8, #0d47a1);
            color: white; padding: 14px 28px; border-radius: 30px;
            font-size: 15px; font-weight: 600; z-index: 9999; cursor: pointer;
            box-shadow: 0 4px 24px rgba(26,115,232,0.5);
            display: flex; align-items: center; gap: 12px;
            animation: toastIn 0.4s ease; border: 1px solid rgba(255,255,255,0.15);
        }
        .open-url-toast:hover { background: linear-gradient(135deg, #1565c0, #0a3472); transform: translateX(-50%) scale(1.02); }
        .open-url-toast .toast-close { margin-left: 8px; opacity: 0.7; font-size: 13px; }

        @media (max-width: 768px) {
            .sidebar { position: absolute; left: -260px; height: 100%; z-index: 2000; box-shadow: 5px 0 15px rgba(0,0,0,0.5); }
            .sidebar.mobile-open { left: 0; }
            .floating-menu-btn { display: flex !important; }
            .header-bar { padding-left: 60px; }
            .input-area-container { padding: 0 15px 15px 15px; }
            .chat-messages { padding: 20px 15px 140px 15px; }
        }
        @keyframes toastIn { from { opacity: 0; transform: translateX(-50%) translateY(20px); } to { opacity: 1; transform: translateX(-50%) translateY(0); } }
    </style>
</head>
<body>

<div class="container">
    <div class="sidebar" id="sidebar">
        <div class="sidebar-top">
            <div class="menu-icon" id="closeSidebarBtn" onclick="toggleSidebar()"><i class="fas fa-times"></i></div>
            <button class="new-chat-btn" id="newChatBtn" onclick="startNewChat()"><i class="fas fa-plus"></i> <span>New Arena Duel</span></button>
            <div class="recents-label">Logs & History</div>
            <div class="history-list" id="historyList"></div>
        </div>
        <div class="sidebar-bottom">
            <div class="setting-row">
                <span><i class="fas fa-user-tag"></i> Persona:</span>
                <select id="personaSelect">
                    <option value="auto" selected>Auto (Orchestrator)</option>
                    <option value="default">Aasha</option>
                    <option value="coder">Dev (Coder)</option>
                    <option value="fitness">Flex (Grip)</option>
                    <option value="anime">Goku (Anime)</option>
                </select>
            </div>
            <div class="setting-row">
                <span><i class="fas fa-volume-up"></i> Speak Choice:</span>
                <input type="checkbox" id="autoSpeak" checked style="transform: scale(1.1);">
            </div>
            <div class="setting-row">
                <span><i class="fas fa-globe"></i> Live Web Search:</span>
                <input type="checkbox" id="webSearchToggle" style="transform: scale(1.1);">
            </div>
            <div class="profile-tile">
                <div class="avatar">NS</div>
                <div style="display: flex; flex-direction: column;">
                    <span style="font-weight: 500; font-size:14px; color:#e3e3e3;">Nikhil Soni</span>
                    <span style="font-size: 11px; color: #10a37f;">Triple Pipeline Enabled</span>
                </div>
            </div>
        </div>
    </div>

    <div class="main-chat">
        <div class="menu-icon floating-menu-btn" id="floatingMenuBtn" onclick="toggleSidebar()"><i class="fas fa-bars"></i></div>
        <div class="header-bar">
            <div class="gemini-selector-container">
                <div class="gemini-dropdown-trigger" id="dropdownTrigger" onclick="toggleMenu(event)">
                    <span id="activeModelLabel">Judge Duel Arena ⚖️</span> <i class="fas fa-chevron-down"></i>
                </div>
                <div class="gemini-menu-dropdown" id="geminiMenu">
                    <div class="menu-item selected" id="mod-arena" onclick="selectModel('arena', 'Judge Duel Arena ⚖️', event)">
                        <div class="menu-item-title">⚖️ Judge Duel Arena</div>
                        <div class="menu-item-desc">Gemini vs Groq Llama Duel</div>
                    </div>
                    <div class="menu-item" id="mod-gemini" onclick="selectModel('gemini', 'Gemini Only 🔵', event)">
                        <div class="menu-item-title">🔵 Gemini Only</div>
                        <div class="menu-item-desc">Run via Google GenAI Engine</div>
                    </div>
                    <div class="menu-item" id="mod-openai" onclick="selectModel('openai', 'Groq Only 🟢', event)">
                        <div class="menu-item-title">🟢 Groq Only</div>
                        <div class="menu-item-desc">Run via Groq Llama Engine</div>
                    </div>
                </div>
            </div>
        </div>

        <div class="brand-container" id="brandContainer">
            <div class="brand-text">Aasha Triple Pro</div>
            <div style="color: #80868b; font-size: 16px;">चैट मोड बदलें: सिंगल इंजन पर सीधे बात करें या ड्यूल अरीना में कंपेयर करें।</div>
        </div>

        <div class="chat-messages" id="chatContainer" style="display: none;"></div>

        <div class="input-area-container">
            <div id="imagePreviewContainer" class="image-preview-container">
                <img id="imagePreview" src="">
                <button id="removeImageBtn" class="remove-image-btn"><i class="fas fa-times"></i></button>
            </div>
            
            <div class="input-wrapper">
                <button id="attachBtn" class="ctrl-btn"><i class="fas fa-plus"></i></button>
                <input type="file" id="fileInput" accept="image/png, image/jpeg, image/webp" style="display: none;">
                <input type="text" id="userInput" placeholder="Enter prompt here... (e.g. 'youtube kholo')" autocomplete="off">
                <button id="sendBtn" class="ctrl-btn" style="color: #4285f4;"><i class="fas fa-paper-plane"></i></button>
            </div>
            <div class="disclaimer-text" id="statusBar">Multi-Engine platform powered by Aasha Server Architecture.</div>
        </div>
    </div>
</div>

<script>
    const sidebar = document.getElementById('sidebar');
    const chatContainer = document.getElementById('chatContainer');
    const brandContainer = document.getElementById('brandContainer');
    const userInput = document.getElementById('userInput');
    const sendBtn = document.getElementById('sendBtn');
    const statusBar = document.getElementById('statusBar');
    const historyList = document.getElementById('historyList');
    const fileInput = document.getElementById('fileInput');
    const imagePreviewContainer = document.getElementById('imagePreviewContainer');
    const imagePreview = document.getElementById('imagePreview');
    const removeImageBtn = document.getElementById('removeImageBtn');

    // ✅ FIXED: JS Alignment state mismatch bug resolved
    let selectedModel = 'arena'; 
    let isStreaming = false;
    let abortController = null;
    let currentImageBase64 = null;
    let currentImageMimeType = null;
    const synth = window.speechSynthesis;

    // 🎭 Persona Emoji Matrix Object Setup
    const personaEmojis = {
        'default': '🤖',
        'coder': '👨‍💻',
        'fitness': '💪',
        'anime': '🔥',
        'auto': '✨'
    };

    function getActiveAvatar() {
        const currentPersona = document.getElementById('personaSelect').value;
        return personaEmojis[currentPersona] || '🤖';
    }

    document.getElementById('attachBtn').addEventListener('click', () => fileInput.click());
    
    fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0]; if (!file) return;
        const reader = new FileReader();
        reader.onload = (event) => {
            currentImageBase64 = event.target.result.split(',')[1];
            currentImageMimeType = file.type;
            imagePreview.src = event.target.result;
            imagePreviewContainer.style.display = 'block';
            userInput.focus();
        };
        reader.readAsDataURL(file);
    });

    removeImageBtn.addEventListener('click', () => {
        currentImageBase64 = null; imagePreview.src = ''; imagePreviewContainer.style.display = 'none'; fileInput.value = '';
    });

    function toggleMenu(e) { e.stopPropagation(); document.getElementById('geminiMenu').classList.toggle('show'); }
    
    function selectModel(modelValue, labelText, e) {
        e.stopPropagation(); selectedModel = modelValue;
        document.getElementById('activeModelLabel').innerText = labelText;
        document.querySelectorAll('#geminiMenu .menu-item').forEach(el => el.classList.remove('selected'));
        if(modelValue === 'arena') document.getElementById('mod-arena').classList.add('selected');
        else if(modelValue === 'gemini') document.getElementById('mod-gemini').classList.add('selected');
        else if(modelValue === 'openai') document.getElementById('mod-openai').classList.add('selected');
        document.getElementById('geminiMenu').classList.remove('show');
    }

    document.addEventListener('click', () => { document.getElementById('geminiMenu').classList.remove('show'); });

    function toggleSidebar() {
        if (window.innerWidth <= 768) sidebar.classList.toggle('mobile-open');
        else sidebar.classList.toggle('collapsed');
    }

    async function loadHistoryList() {
        try {
            const res = await fetch('/history'); const conversations = await res.json(); historyList.innerHTML = '';
            conversations.forEach(c => {
                const item = document.createElement('div');
                item.className = `history-item ${c.id === currentConversationId ? 'active' : ''}`;
                item.setAttribute('onclick', `switchChat('${c.id}')`);
                item.innerHTML = `<span><i class="fas fa-project-diagram"></i> <span>${c.title}</span></span><i class="fas fa-trash-alt delete-history-btn" onclick="deleteChat(event, '${c.id}')"></i>`;
                historyList.appendChild(item);
            });
        } catch (err) {}
    }

    async function startNewChat() {
        stopAI(); if (isStreaming) return; 
        try {
            const res = await fetch('/history/new', { method: 'POST' }); const data = await res.json();
            currentConversationId = data.conversation_id;
            chatContainer.innerHTML = ''; chatContainer.style.display = 'none'; brandContainer.style.display = 'flex';
            await loadHistoryList();
        } catch (err) {}
    }

    async function switchChat(id) {
        stopAI(); if (isStreaming) return;
        currentConversationId = id;
        try {
            const res = await fetch(`/history/${id}`); const data = await res.json();
            chatContainer.innerHTML = '';
            if(!data.messages || data.messages.length === 0) {
                chatContainer.style.display = 'none'; brandContainer.style.display = 'flex';
            } else {
                brandContainer.style.display = 'none'; chatContainer.style.display = 'flex';
                data.messages.forEach(m => { renderMessageDirect(m.content, m.role); });
                chatContainer.scrollTop = chatContainer.scrollHeight;
            }
            await loadHistoryList(); 
        } catch (err) {}
    }

    async function deleteChat(e, id) {
        e.stopPropagation(); if(!confirm("मूल्यांकन इतिहास हटाएं?")) return;
        try {
            await fetch(`/history/delete/${id}`, { method: 'POST' });
            if(currentConversationId === id) startNewChat(); else loadHistoryList();
        } catch (err) {}
    }

    function stopAI() { synth.cancel(); if (abortController) abortController.abort(); }
    
    // ✅ DYNAMIC CHARACTER HINDI VOICE UTTERANCE CONFIGURATION
    function speakSpecificText(text) {
        synth.cancel();
        let cleanText = text.replace(/🏆 \*\*\[System Choice:[^]*?---\\n\\n/g, '');
        cleanText = cleanText.replace(/```[\\s\\S]*?```/g, '').replace(/[*#`_]/g, '');
        
        const utterance = new SpeechSynthesisUtterance(cleanText);
        const voices = synth.getVoices();
        const hindiVoice = voices.find(v => v.lang.includes('hi-IN'));
        if (hindiVoice) utterance.voice = hindiVoice;

        const currentPersona = document.getElementById('personaSelect').value;

        if (currentPersona === 'coder') {
            utterance.pitch = 1.0; utterance.rate = 1.15;
        } else if (currentPersona === 'fitness') {
            utterance.pitch = 0.75; utterance.rate = 0.95;
        } else if (currentPersona === 'anime') {
            utterance.pitch = 1.35; utterance.rate = 1.20;
        } else {
            utterance.pitch = 1.05; utterance.rate = 1.0;
        }
        synth.speak(utterance);
    }

    function appendLoadingIndicator() {
        const wrapper = document.createElement('div'); wrapper.className = `message-wrapper model-wrapper`; wrapper.id = 'loading-temp';
        wrapper.innerHTML = `<div class="avatar">${getActiveAvatar()}</div><div class="msg-content"><span class="loading-pulse"></span><span class="loading-pulse"></span><span class="loading-pulse"></span></div>`;
        chatContainer.appendChild(wrapper); chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    function renderMessageDirect(text, role) {
        const wrapper = document.createElement('div'); wrapper.className = `message-wrapper ${role}-wrapper`;
        const avatarHtml = role === 'user' ? `<div class="avatar">NS</div>` : `<div class="avatar">${getActiveAvatar()}</div>`;
        const contentContainer = document.createElement('div'); contentContainer.style = 'display:flex; flex-direction:column; max-width:85%;';
        const msgDiv = document.createElement('div'); msgDiv.className = 'msg-content';
        msgDiv.innerHTML = role === 'model' ? DOMPurify.sanitize(marked.parse(text)) : DOMPurify.sanitize(text);
        if(role === 'model') msgDiv.querySelectorAll('pre code').forEach(el => hljs.highlightElement(el));
        contentContainer.appendChild(msgDiv);
        if (role === 'model') {
            const safeText = encodeURIComponent(text).replace(/'/g, "%27");
            contentContainer.innerHTML += `
                <div class="msg-actions">
                    <button class="action-btn" onclick="navigator.clipboard.writeText(decodeURIComponent('${safeText}'))"><i class="far fa-copy"></i></button>
                    <button class="action-btn" onclick="stopAI()" style="color: #f87171;" title="Stop AI"><i class="far fa-stop-circle"></i></button>
                    <button class="action-btn" onclick="speakSpecificText(decodeURIComponent('${safeText}'))"><i class="fas fa-volume-up"></i></button>
                </div>`;
        }
        wrapper.innerHTML = role === 'user' ? '' : avatarHtml;
        wrapper.appendChild(contentContainer); chatContainer.appendChild(wrapper);
    }

    function createStreamContainer() {
        const wrapper = document.createElement('div'); wrapper.className = `message-wrapper model-wrapper`;
        wrapper.innerHTML = `<div class="avatar">${getActiveAvatar()}</div>`;
        const contentContainer = document.createElement('div'); contentContainer.style = 'display:flex; flex-direction:column; max-width:85%;';
        const msgDiv = document.createElement('div'); msgDiv.className = 'msg-content streaming-cursor';
        contentContainer.appendChild(msgDiv); wrapper.appendChild(contentContainer);
        chatContainer.appendChild(wrapper); return { msgDiv, contentContainer };
    }

    function showOpenUrlToast(url) {
        const existing = document.querySelector('.open-url-toast'); if (existing) existing.remove();
        const toast = document.createElement('div'); toast.className = 'open-url-toast';
        let displayName = url; try { displayName = new URL(url).hostname.replace('www.', ''); } catch(e) {}
        toast.innerHTML = `<i class="fas fa-external-link-alt"></i><span>🌐 <b>${displayName}</b> kholne ke liye click karo</span><span class="toast-close">✕</span>`;
        document.body.appendChild(toast);
        toast.addEventListener('click', (e) => {
            if (e.target.classList.contains('toast-close')) { toast.remove(); return; }
            window.open(url, '_blank'); toast.remove();
        });
        setTimeout(() => { if (toast.parentNode) toast.remove(); }, 10000);
    }

    async function sendMessage() {
        if (isStreaming) return;
        const text = userInput.value.trim(); if (!text && !currentImageBase64) return; 
        if (!currentConversationId) await startNewChat();

        brandContainer.style.display = 'none'; chatContainer.style.display = 'flex';
        let displayHtml = currentImageBase64 ? `<img src="data:${currentImageMimeType};base64,${currentImageBase64}" style="max-width: 250px; border-radius: 8px;"><br>${DOMPurify.sanitize(text)}` : DOMPurify.sanitize(text);
        renderMessageDirect(displayHtml, 'user'); userInput.value = ''; appendLoadingIndicator();
        
        isStreaming = true; abortController = new AbortController();
        userInput.disabled = true; sendBtn.disabled = true;
        statusBar.innerText = "Aasha pipeline processing active channel...";

        const reqBody = { 
            message: text, conversation_id: currentConversationId, model: selectedModel,
            persona: document.getElementById('personaSelect').value,
            search_enabled: document.getElementById('webSearchToggle').checked
        };
        if (currentImageBase64) { reqBody.image = currentImageBase64; reqBody.mime_type = currentImageMimeType; removeImageBtn.click(); }

        try {
            const response = await fetch('/chat_stream', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(reqBody), signal: abortController.signal });
            const loadingTemp = document.getElementById('loading-temp'); if (loadingTemp) loadingTemp.remove();
            
            const reader = response.body.getReader(); const decoder = new TextDecoder('utf-8');
            let fullAiText = ""; const { msgDiv, contentContainer } = createStreamContainer();

            while (true) {
                const { value, done } = await reader.read(); if (done) break;
                const chunkStr = decoder.decode(value, {stream: true});
                const lines = chunkStr.split('\\n');
                for(const line of lines) {
                    if(line.startsWith('data: ')) {
                        const data = JSON.parse(line.substring(6));
                        if(data.chunk) {
                            fullAiText += data.chunk;
                            const displayText = fullAiText.replace(/\\$\\$OPEN_URL:[^$]*\\$\\$/g, '');
                            msgDiv.innerHTML = DOMPurify.sanitize(marked.parse(displayText));
                            chatContainer.scrollTop = chatContainer.scrollHeight;
                        }
                        if(data.done) {
                            msgDiv.classList.remove('streaming-cursor');
                            const urlMatch = fullAiText.match(/\\$\\$OPEN_URL:\\s*(https?:\\/\\/[^\\s$]+)\\$\\$/);
                            if (urlMatch && urlMatch[1]) {
                                const detectedUrl = urlMatch[1].trim();
                                fullAiText = fullAiText.replace(/\\$\\$OPEN_URL:[^$]*\\$\\$/g, '').trim();
                                msgDiv.innerHTML = DOMPurify.sanitize(marked.parse(fullAiText));
                                showOpenUrlToast(detectedUrl);
                            }
                            
                            // ✅ FIXED: Action buttons rendering issue on complete event fixed
                            const actionsDiv = document.createElement('div');
                            actionsDiv.className = 'msg-actions';
                            const safeText = encodeURIComponent(fullAiText).replace(/'/g, "%27");
                            actionsDiv.innerHTML = `
                                <button class="action-btn" onclick="navigator.clipboard.writeText(decodeURIComponent('${safeText}'))"><i class="far fa-copy"></i></button>
                                <button class="action-btn" onclick="stopAI()" style="color: #f87171;" title="Stop AI"><i class="far fa-stop-circle"></i></button>
                                <button class="action-btn" onclick="speakSpecificText(decodeURIComponent('${safeText}'))"><i class="fas fa-volume-up"></i></button>
                            `;
                            contentContainer.appendChild(actionsDiv);

                            msgDiv.querySelectorAll('pre code').forEach(el => hljs.highlightElement(el));
                            statusBar.innerText = "Response rendered successfully.";
                            if (document.getElementById('autoSpeak').checked) speakSpecificText(fullAiText);
                            await loadHistoryList();
                        }
                    }
                }
            }
        } catch (err) { } finally { isStreaming = false; userInput.disabled = false; sendBtn.disabled = false; userInput.focus(); }
    }

    sendBtn.addEventListener('click', sendMessage);
    userInput.addEventListener('keypress', (e) => { if (e.key === 'Enter') sendMessage(); });
    window.onload = async () => { await loadHistoryList(); const res = await fetch('/history'); const convs = await res.json(); if(convs.length > 0) switchChat(convs[0].id); else startNewChat(); };
</script>
</body>
</html>
"""

# =============================================================================
#   SERVER BACKEND PIPELINE
# =============================================================================
@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route("/history", methods=["GET"])
def get_history():
    db = get_db()
    rows = db.execute("SELECT * FROM conversations ORDER BY created_at DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])

@app.route("/history/new", methods=["POST"])
def new_conversation():
    db = get_db()
    new_id = str(uuid.uuid4())
    db.execute("INSERT INTO conversations (id, title, created_at) VALUES (?, ?, ?)", 
               (new_id, "Arena Session", datetime.datetime.now().isoformat()))
    db.commit()
    db.close()
    return jsonify({"conversation_id": new_id})

@app.route("/history/<cid>", methods=["GET"])
def get_messages(cid):
    db = get_db()
    rows = db.execute("SELECT role, content FROM messages WHERE conversation_id=? ORDER BY created_at ASC", (cid,)).fetchall()
    db.close()
    return jsonify({"messages": [dict(r) for r in rows]})

@app.route("/history/delete/<cid>", methods=["POST"])
def delete_conversation(cid):
    db = get_db()
    try:
        db.execute("DELETE FROM conversations WHERE id=?", (cid,))
        db.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        db.commit()
    except Exception as e:
        print(f"❌ DB Deletion Exception: {e}")
    finally:
        db.close()
    return jsonify({"status": "deleted"})

@app.route("/chat_stream", methods=["POST"])
def chat_stream_endpoint():
    data = request.json or {}
    user_msg = data.get("message", "")
    cid = data.get("conversation_id")
    mode_choice = data.get("model", "arena") 
    persona_key = data.get("persona", "auto")
    search_enabled = data.get("search_enabled", False)
    image_b64 = data.get("image")
    mime_type = data.get("mime_type")

    if not GEMINI_API_KEY or not GROQ_API_KEY:
        return jsonify({"error": "Missing API Key(s) in configurations."}), 500

    def generate_response():
        gemini_client = genai.Client(api_key=GEMINI_API_KEY)
        groq_client = Groq(api_key=GROQ_API_KEY)

        try:
            chosen_persona = persona_key
            if chosen_persona == "auto" and user_msg:
                chosen_persona = orchestrate_route(user_msg, gemini_client)

            db = get_db()
            try:
                db_content = f"🖼️ [Image Attached]\n{user_msg}" if image_b64 else user_msg
                db.execute("INSERT INTO messages (id, conversation_id, role, content, created_at) VALUES (?,?,?,?,?)",
                           (str(uuid.uuid4()), cid, 'user', db_content, datetime.datetime.now().isoformat()))
                db.commit()
                rows = db.execute("SELECT role, content FROM messages WHERE conversation_id=? ORDER BY created_at ASC", (cid,)).fetchall()
                is_first_msg = (len(rows) == 1)
            finally:
                db.close()

            persona = AI_PERSONAS.get(chosen_persona, AI_PERSONAS["default"])
            now_ist = datetime.datetime.now(ZoneInfo("Asia/Kolkata"))
            
            sys_instruct = f"""{persona['system']}

WEBSITE OPENING RULE (CRITICAL):
Agar user kisi website ko open karne ke liye bole — jaise "youtube kholo", "open google" — to friendly confirmation do aur BILKUL END mein yeh tag lagao: $$OPEN_URL: https://www.domain.com$$

Common website mappings:
- youtube / yt / youtube.com → https://www.youtube.com
- google → https://www.google.com
- facebook / fb → https://www.facebook.com
- instagram / insta → https://www.instagram.com
- github → https://www.github.com
- whatsapp → https://web.whatsapp.com

Today's date: {now_ist.strftime('%B %d, %Y')} | Time: {now_ist.strftime('%I:%M %p')} IST"""

            gemini_messages = []
            openai_messages = [{"role": "system", "content": sys_instruct}]

            for idx, r in enumerate(rows):
                if not r["content"] or r["content"].strip() == "":
                    continue
                role_map = "user" if r["role"] == "user" else "model"
                oa_role = "user" if r["role"] == "user" else "assistant"
                
                if idx == len(rows) - 1 and image_b64:
                    gemini_messages.append(types.Content(role="user", parts=[
                        types.Part.from_bytes(data=base64.b64decode(image_b64), mime_type=mime_type),
                        types.Part.from_text(text=user_msg)
                    ]))
                    openai_messages.append({
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_msg},
                            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_b64}"}}
                        ]
                    })
                else:
                    gemini_messages.append(types.Content(role=role_map, parts=[types.Part.from_text(text=r["content"])]))
                    openai_messages.append({"role": oa_role, "content": r["content"]})

            full_reply = ""
            clean_msg = user_msg.lower().strip("?.! ")
            is_greeting = clean_msg in ['hi', 'hello', 'hey', 'yo', 'namaste']

            # ✅ FIXED: Strict Model Mapping Conditions (Safe Fallbacks Inside)
            if mode_choice == "gemini" or (mode_choice == "arena" and is_greeting):
                gemini_tools = [types.Tool(google_search=types.GoogleSearch())] if search_enabled else None
                response = gemini_client.models.generate_content_stream(
                    model=GEMINI_CORE_MODEL, contents=gemini_messages,
                    config=types.GenerateContentConfig(system_instruction=sys_instruct, temperature=0.7, tools=gemini_tools)
                )
                for chunk in response:
                    if chunk.text:
                        full_reply += chunk.text
                        yield f"data: {json.dumps({'chunk': chunk.text})}\n\n"

            elif mode_choice == "openai":
                groq_model = GROQ_VISION_MODEL if image_b64 else GROQ_TEXT_MODEL
                response = groq_client.chat.completions.create(
                    model=groq_model, messages=openai_messages, temperature=0.7, stream=True
                )
                for chunk in response:
                    if chunk.choices and chunk.choices[0].delta.content:
                        txt = chunk.choices[0].delta.content
                        full_reply += txt
                        yield f"data: {json.dumps({'chunk': txt})}\n\n"

            elif mode_choice == "arena":
                persona_emoji = persona["emoji"]
                persona_name = persona["name"]
                yield f"data: {json.dumps({'chunk': f'🔄 *[Aasha Arena: Mode **{persona_emoji} {persona_name}** Activated. Fire-testing dual engines concurrently...]*\\n\\n'})}"

                def call_gemini():
                    gemini_tools = [types.Tool(google_search=types.GoogleSearch())] if search_enabled else None
                    res = gemini_client.models.generate_content(
                        model=GEMINI_CORE_MODEL, contents=gemini_messages, 
                        config=types.GenerateContentConfig(system_instruction=sys_instruct, temperature=0.7, tools=gemini_tools)
                    )
                    return res.text or "Gemini core error."

                def call_openai():
                    groq_model = GROQ_VISION_MODEL if image_b64 else GROQ_TEXT_MODEL
                    res = groq_client.chat.completions.create(
                        model=groq_model, messages=openai_messages, temperature=0.7
                    )
                    return res.choices[0].message.content or "Groq core error."

                with concurrent.futures.ThreadPoolExecutor() as executor:
                    gemini_future = executor.submit(call_gemini)
                    openai_future = executor.submit(call_openai)
                    gemini_answer = gemini_future.result()
                    openai_answer = openai_future.result()

                judge_prompt = f"Analyze both responses strictly. Determine which is better. Return ONLY raw JSON object without ticks. {{ 'winner': 'A' or 'B', 'reason': '1-sentence explanation mix.' }} User Input: '{user_msg}' | Response A (Gemini): {gemini_answer} | Response B (Groq): {openai_answer}"
                judge_res = gemini_client.models.generate_content(
                    model=GEMINI_CORE_MODEL, contents=judge_prompt,
                    config=types.GenerateContentConfig(temperature=0.0, response_mime_type="application/json")
                )
                judge_data = json.loads(judge_res.text)
                winner = judge_data.get("winner", "A")
                reason = judge_data.get("reason", "Structural dominance evaluation.")

                if winner == "A":
                    final_reply = gemini_answer
                    judge_tag = f"🏆 **[System Choice: Gemini Engine]** \\n*Reason: {reason}*\\n\\n---\\n\\n"
                else:
                    final_reply = openai_answer
                    judge_tag = f"🏆 **[System Choice: Groq Engine]** \\n*Reason: {reason}*\\n\\n---\\n\\n"

                yield f"data: {json.dumps({'chunk': judge_tag})}\n\n"
                full_reply += judge_tag
                
                chunk_step = 64
                for i in range(0, len(final_reply), chunk_step):
                    yield f"data: {json.dumps({'chunk': final_reply[i:i+chunk_step]})}\n\n"
                full_reply += final_reply
            
            else:
                gemini_tools = [types.Tool(google_search=types.GoogleSearch())] if search_enabled else None
                response = gemini_client.models.generate_content_stream(
                    model=GEMINI_CORE_MODEL, contents=gemini_messages,
                    config=types.GenerateContentConfig(system_instruction=sys_instruct, temperature=0.7, tools=gemini_tools)
                )
                for chunk in response:
                    if chunk.text:
                        full_reply += chunk.text
                        yield f"data: {json.dumps({'chunk': chunk.text})}\n\n"

            clean_db_text = re.sub(r'\$\$OPEN_URL:[^$]*\$\$', '', full_reply).strip()
            db = get_db()
            try:
                db.execute("INSERT INTO messages (id, conversation_id, role, content, created_at) VALUES (?,?,?,?,?)",
                           (str(uuid.uuid4()), cid, 'model', clean_db_text, datetime.datetime.now().isoformat()))
                title_updated = False
                if is_first_msg:
                    try:
                        title_res = gemini_client.models.generate_content(
                            model=GEMINI_CORE_MODEL, contents=f"Generate short 2 word title for chat prompt: '{user_msg[:50]}'. Plain text only."
                        )
                        short_title = title_res.text.strip().replace('"', '') if title_res.text else "Arena Session"
                    except Exception:
                        short_title = " ".join(user_msg.split()[:3])
                    db.execute("UPDATE conversations SET title=? WHERE id=?", (short_title[:27] + "...", cid))
                    title_updated = True
                db.execute("UPDATE conversations SET persona=? WHERE id=?", (chosen_persona, cid))
                db.commit()
                yield f"data: {json.dumps({'done': True, 'title_updated': title_updated})}\n\n"
            finally:
                db.close()

        except Exception as global_ex:
            yield f"data: {json.dumps({'chunk': f'⚠️ **[Aasha Engine Error Intercepted]**: {str(global_ex)}'})}\n\n"
            yield f"data: {json.dumps({'done': True, 'title_updated': False})}\n\n"

    return Response(stream_with_context(generate_response()), mimetype='text/event-stream')

if __name__ == "__main__":
    init_db()
    print("🚀 Aasha AI v10.0 [Dual-Engine Arena + Glowing Squircle Avatars + Voice Module] Active at http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)