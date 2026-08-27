import streamlit as st
import requests
import html
from pathlib import Path


# ============================================================
# WHY THIS FIX WAS NEEDED
# ============================================================
# Streamlit's st.markdown(..., unsafe_allow_html=True) still runs your text
# through a Markdown parser first. Two Markdown rules were silently breaking
# the HTML:
#   1. A line indented 4+ spaces is rendered as a literal "indented code
#      block" instead of being treated as HTML.
#   2. A blank line ends the current raw-HTML block, so anything after it
#      gets re-parsed as Markdown (and often falls into rule #1).
# The original file's HTML had both (nested divs indented, blank lines for
# readability), which is exactly what produced the raw-tag/code-box
# artifacts in the screenshot. `clean_html()` strips indentation and blank
# lines from a block right before it's rendered, so it always renders as
# real HTML regardless of how it's authored above.


def clean_html(raw: str) -> str:
    """Make an HTML string Markdown-safe: no leading indentation, no blank
    lines. Call this on every string passed to st.markdown(unsafe_allow_html=True)."""
    lines = [line.strip() for line in raw.strip("\n").splitlines()]
    lines = [line for line in lines if line != ""]
    return "\n".join(lines)


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="TripWise AI",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ============================================================
# CONFIGURATION
# ============================================================

API_URL = "http://127.0.0.1:8000/api/v1/chat"

BASE_DIR = Path(__file__).resolve().parent

# The navy backdrop is plain CSS; the flight-network artwork (arcs, glowing
# hub, pins, stars) is a self-contained inline SVG rendered further down via
# the .bg-network layer, so no external background photo is needed at all.
BACKGROUND_CSS = "radial-gradient(circle at 46% 28%, #123262 0%, #0a1d42 45%, #030c24 100%)"

# ============================================================
# BACKGROUND ARTWORK (world "flight network": arcs + glowing pins + stars)
# ============================================================

BG_NETWORK_SVG = """
<svg viewBox="0 0 1400 800" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMid slice">
<defs>
<radialGradient id="hubGlow" cx="50%" cy="50%" r="50%">
<stop offset="0%" stop-color="#f6e2a8" stop-opacity="0.85"/>
<stop offset="100%" stop-color="#f6e2a8" stop-opacity="0"/>
</radialGradient>
<linearGradient id="arcGrad" x1="0" y1="0" x2="1" y2="0">
<stop offset="0%" stop-color="#e7c98a" stop-opacity="0.05"/>
<stop offset="50%" stop-color="#e7c98a" stop-opacity="0.55"/>
<stop offset="100%" stop-color="#e7c98a" stop-opacity="0.05"/>
</linearGradient>
</defs>
<circle cx="640" cy="230" r="70" fill="url(#hubGlow)"/>
<path d="M640,230 Q800,120 1040,330" stroke="url(#arcGrad)" stroke-width="1.6" fill="none"/>
<path d="M640,230 Q900,300 1180,470" stroke="url(#arcGrad)" stroke-width="1.6" fill="none"/>
<path d="M640,230 Q820,420 1000,600" stroke="url(#arcGrad)" stroke-width="1.6" fill="none"/>
<path d="M640,230 Q500,150 330,180" stroke="url(#arcGrad)" stroke-width="1.6" fill="none"/>
<path d="M640,230 Q560,300 460,330" stroke="url(#arcGrad)" stroke-width="1.6" fill="none"/>
<path d="M640,230 Q720,260 790,240" stroke="url(#arcGrad)" stroke-width="1.6" fill="none"/>
<circle cx="640" cy="230" r="5" fill="#f6e2a8"/>
<circle cx="1040" cy="330" r="4" fill="#cfe0f5" opacity="0.85"/>
<circle cx="1180" cy="470" r="4" fill="#cfe0f5" opacity="0.85"/>
<circle cx="1000" cy="600" r="4" fill="#e7c98a" opacity="0.9"/>
<circle cx="330" cy="180" r="4" fill="#cfe0f5" opacity="0.85"/>
<circle cx="460" cy="330" r="4" fill="#cfe0f5" opacity="0.85"/>
<circle cx="790" cy="240" r="4" fill="#cfe0f5" opacity="0.85"/>
<circle cx="120" cy="90" r="1.5" fill="#dbe6f5" opacity="0.55"/>
<circle cx="260" cy="60" r="1.2" fill="#dbe6f5" opacity="0.4"/>
<circle cx="980" cy="80" r="1.5" fill="#dbe6f5" opacity="0.5"/>
<circle cx="1240" cy="140" r="1.2" fill="#dbe6f5" opacity="0.4"/>
<circle cx="200" cy="520" r="1.5" fill="#dbe6f5" opacity="0.45"/>
<circle cx="60" cy="640" r="1.2" fill="#dbe6f5" opacity="0.35"/>
<circle cx="1320" cy="560" r="1.5" fill="#dbe6f5" opacity="0.45"/>
<circle cx="1120" cy="680" r="1.2" fill="#dbe6f5" opacity="0.4"/>
<circle cx="520" cy="620" r="1.2" fill="#dbe6f5" opacity="0.35"/>
<circle cx="820" cy="650" r="1.5" fill="#dbe6f5" opacity="0.4"/>
</svg>
"""


# ============================================================
# SESSION STATE
# ============================================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_message" not in st.session_state:
    st.session_state.pending_message = None


# ============================================================
# CUSTOM CSS
# ============================================================

st.markdown(
    clean_html(
        f"""
<style>
* {{ box-sizing: border-box; }}
.stApp {{
    min-height: 100vh;
    background: {BACKGROUND_CSS};
    background-size: cover;
    background-position: center;
    background-attachment: fixed;
    color: #f5ead1;
}}
.bg-network {{
    position: fixed;
    inset: 0;
    z-index: 1;
    pointer-events: none;
    opacity: 0.9;
}}
.bg-network svg {{ width: 100%; height: 100%; }}
#MainMenu {{ visibility: hidden; }}
header {{ visibility: hidden; }}
footer {{ visibility: hidden; }}
[data-testid="stToolbar"] {{ display: none; }}
.block-container {{
    max-width: 100% !important;
    padding-top: 0 !important;
    padding-left: 0 !important;
    padding-right: 0 !important;
    padding-bottom: 120px !important;
}}
.top-header {{
    position: fixed;
    top: 22px;
    left: 42px;
    right: 42px;
    z-index: 100;
    display: flex;
    justify-content: space-between;
    align-items: center;
    pointer-events: none;
}}
.brand-container {{
    display: flex;
    align-items: center;
    gap: 13px;
}}
.brand-logo {{
    width: 55px;
    height: 55px;
    display: flex;
    justify-content: center;
    align-items: center;
    border-radius: 15px;
    background: rgba(10,30,63,0.82);
    border: 1px solid rgba(239,207,139,0.55);
    color: #efd394;
    font-size: 28px;
    box-shadow: 0 0 30px rgba(224,183,90,0.15);
    backdrop-filter: blur(15px);
}}
.brand-name {{
    font-family: Georgia, "Times New Roman", serif;
    font-size: 27px;
    color: #e3c789;
    letter-spacing: 0.3px;
}}
.brand-name strong {{ color: #fff1ce; font-weight: 500; }}
.chat-panel {{
    position: fixed;
    z-index: 20;
    top: 100px;
    left: 50%;
    transform: translateX(-50%);
    width: 60%;
    height: 560px;
    overflow: hidden;
    border-radius: 23px;
    background: linear-gradient(135deg, rgba(13,35,69,0.84), rgba(5,22,50,0.72));
    border: 1px solid rgba(239,214,166,0.45);
    box-shadow: 0 30px 80px rgba(0,0,0,0.40), inset 0 1px 0 rgba(255,255,255,0.10);
    backdrop-filter: blur(18px);
}}
.chat-header {{
    height: 76px;
    display: flex;
    align-items: center;
    padding: 0 23px;
    border-bottom: 1px solid rgba(237,211,161,0.18);
    background: rgba(255,255,255,0.035);
}}
.ai-avatar {{
    width: 42px;
    height: 42px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-right: 12px;
    border-radius: 50%;
    background: linear-gradient(135deg, #f4dfa9, #bc9144);
    color: #14243e;
    font-size: 20px;
    box-shadow: 0 0 24px rgba(220,181,91,0.30);
}}
.ai-name {{ font-family: Georgia, serif; font-size: 17px; color: #efd59f; }}
.ai-status {{ margin-top: 4px; font-family: Arial, sans-serif; font-size: 10px; color: #9caec1; }}
.online-dot {{
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-right: 5px;
    border-radius: 50%;
    background: #62d695;
    box-shadow: 0 0 8px #62d695;
}}
.messages-area {{ height: 484px; overflow-y: auto; padding: 24px 20px 100px; }}
.messages-area::-webkit-scrollbar {{ width: 4px; }}
.messages-area::-webkit-scrollbar-thumb {{ background: rgba(218,184,111,0.45); border-radius: 10px; }}
.message-row {{ display: flex; width: 100%; margin-bottom: 17px; }}
.message-row.user {{ justify-content: flex-end; }}
.message-row.assistant {{ justify-content: flex-start; }}
.message-avatar {{
    width: 27px;
    height: 27px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-right: 8px;
    border-radius: 50%;
    background: #d9b96d;
    color: #162541;
    font-size: 12px;
}}
.message-bubble {{
    max-width: 78%;
    padding: 13px 17px;
    border-radius: 17px;
    font-family: Georgia, "Times New Roman", serif;
    font-size: 15px;
    line-height: 1.45;
    white-space: pre-wrap;
    word-break: break-word;
}}
.message-bubble.assistant {{
    color: #fff2d1;
    background: linear-gradient(135deg, rgba(207,176,103,0.96), rgba(143,111,52,0.93));
    border-bottom-left-radius: 4px;
    box-shadow: 0 8px 25px rgba(0,0,0,0.17);
}}
.message-bubble.user {{
    color: #f5dfac;
    background: linear-gradient(135deg, #173c73, #0b2b5d);
    border: 1px solid rgba(91,140,204,0.28);
    border-bottom-right-radius: 4px;
}}
.welcome {{
    position: fixed;
    z-index: 5;
    top: 150px;
    left: 50%;
    transform: translateX(-50%);
    width: 40%;
    text-align: center;
}}
.welcome-icon {{ font-size: 48px; filter: drop-shadow(0 0 18px rgba(227,190,103,0.45)); }}
.welcome-title {{
    margin-top: 8px;
    font-family: Georgia, "Times New Roman", serif;
    font-size: 38px;
    color: #f3ddaa;
}}
.welcome-subtitle {{ margin-top: 8px; font-family: Arial, sans-serif; font-size: 14px; color: #b5c3d2; }}
.suggestions {{
    position: fixed;
    z-index: 50;
    top: 360px;
    left: 50%;
    transform: translateX(-50%);
    width: 38%;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
}}
div.stButton > button {{
    min-height: 45px !important;
    border-radius: 11px !important;
    border: 1px solid rgba(221,190,121,0.30) !important;
    background: rgba(5,25,56,0.70) !important;
    color: #e0c687 !important;
    font-family: Georgia, serif !important;
    transition: all 0.25s ease !important;
}}
div.stButton > button:hover {{
    border-color: rgba(225,194,126,0.75) !important;
    background: rgba(214,175,87,0.15) !important;
    color: #f1dca7 !important;
    transform: translateY(-2px);
}}
[data-testid="stChatInput"] {{
    position: fixed !important;
    z-index: 1000 !important;
    left: 27% !important;
    bottom: 30px !important;
    width: 46% !important;
    max-width: none !important;
}}
[data-testid="stChatInput"] > div {{
    background: rgba(5,22,51,0.92) !important;
    border: 1px solid rgba(76,129,190,0.48) !important;
    border-radius: 16px !important;
    box-shadow: 0 15px 50px rgba(0,0,0,0.40) !important;
    backdrop-filter: blur(18px) !important;
}}
[data-testid="stChatInput"] textarea {{
    color: #f3ead8 !important;
    font-family: Georgia, serif !important;
    font-size: 15px !important;
}}
[data-testid="stChatInput"] textarea::placeholder {{ color: #7186a3 !important; }}
[data-testid="stSidebar"] {{
    background: rgba(4,18,40,0.96);
    border-right: 1px solid rgba(225,194,127,0.15);
}}
.sidebar-brand {{ font-family: Georgia, serif; font-size: 24px; color: #e5c989; }}
.sidebar-subtitle {{ color: #8296ad; font-family: Arial, sans-serif; font-size: 12px; }}
.tool-status {{
    display: inline-block;
    margin-bottom: 8px;
    padding: 7px 11px;
    border-radius: 9px;
    background: rgba(9,34,67,0.70);
    border: 1px solid rgba(104,148,198,0.25);
    color: #b4c2d2;
    font-family: Arial, sans-serif;
    font-size: 11px;
}}
@media (max-width: 1000px) {{
    .chat-panel {{ width: 78%; }}
    [data-testid="stChatInput"] {{ left: 14% !important; width: 68% !important; }}
}}
@media (max-width: 750px) {{
    .top-header {{ left: 18px; right: 18px; }}
    .brand-name {{ font-size: 20px; }}
    .chat-panel {{ top: 90px; width: 90%; height: calc(100vh - 180px); }}
    .messages-area {{ height: calc(100vh - 256px); }}
    .welcome {{ width: 85%; }}
    .welcome-title {{ font-size: 28px; }}
    .suggestions {{ width: 85%; top: 320px; }}
    [data-testid="stChatInput"] {{ left: 5% !important; width: 90% !important; bottom: 18px !important; }}
}}
</style>
"""
    ),
    unsafe_allow_html=True,
)


# ============================================================
# BACKGROUND ARTWORK LAYER
# ============================================================

st.markdown(
    clean_html(f'<div class="bg-network">{BG_NETWORK_SVG}</div>'),
    unsafe_allow_html=True,
)


# ============================================================
# HEADER
# ============================================================

st.markdown(
    clean_html(
        """
<div class="top-header">
<div class="brand-container">
<div class="brand-logo">✈</div>
<div class="brand-name"><strong>TripWise</strong>AI</div>
</div>
</div>
"""
    ),
    unsafe_allow_html=True,
)


# ============================================================
# API FUNCTION
# ============================================================

def send_message(message: str) -> dict:
    try:
        response = requests.post(API_URL, json={"message": message}, timeout=120)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectionError:
        return {
            "error": (
                "Unable to connect to TripWise API. "
                "Please make sure your FastAPI server is running."
            )
        }
    except requests.exceptions.Timeout:
        return {"error": "The request timed out. Please try again."}
    except requests.exceptions.RequestException as exc:
        return {"error": f"API request failed: {str(exc)}"}
    except ValueError:
        return {"error": "Invalid response received from the API."}


# ============================================================
# CHAT PANEL
# ============================================================

if not st.session_state.messages:
    message_html = (
        '<div class="message-row assistant">'
        '<div class="message-avatar">✦</div>'
        '<div class="message-bubble assistant">'
        "Hello! I can help you find luxury travel experiences within your "
        "specific budget. What is your destination?"
        "</div></div>"
    )
else:
    parts = []
    for message in st.session_state.messages:
        role = message.get("role", "assistant")
        content = message.get("content", "")
        safe_content = html.escape(str(content))
        if role == "assistant":
            parts.append(
                '<div class="message-row assistant">'
                '<div class="message-avatar">✦</div>'
                f'<div class="message-bubble assistant">{safe_content}</div>'
                "</div>"
            )
        else:
            parts.append(
                '<div class="message-row user">'
                f'<div class="message-bubble user">{safe_content}</div>'
                "</div>"
            )
    message_html = "".join(parts)

st.markdown(
    clean_html(
        f"""
<div class="chat-panel">
<div class="chat-header">
<div class="ai-avatar">✦</div>
<div>
<div class="ai-name">TripWise AI</div>
<div class="ai-status"><span class="online-dot"></span>Online · Your travel assistant</div>
</div>
</div>
<div class="messages-area">{message_html}</div>
</div>
"""
    ),
    unsafe_allow_html=True,
)


# ============================================================
# WELCOME TITLE
# ============================================================

if not st.session_state.messages:
    st.markdown(
        clean_html(
            """
<div class="welcome">
<div class="welcome-icon">✈️</div>
<div class="welcome-title">Where will you go next?</div>
<div class="welcome-subtitle">Plan smarter with your AI travel assistant.</div>
</div>
"""
        ),
        unsafe_allow_html=True,
    )


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown(
        clean_html(
            """
<div class="sidebar-brand">✈️ TripWise</div>
<div class="sidebar-subtitle">Your AI Travel Assistant</div>
"""
        ),
        unsafe_allow_html=True,
    )

    st.write("")

    if st.button("＋  New Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pending_message = None
        st.rerun()

    st.markdown("---")
    st.markdown("### Recent Chats")

    if st.session_state.messages:
        user_messages = [m for m in st.session_state.messages if m.get("role") == "user"]
        if user_messages:
            for msg in reversed(user_messages[-5:]):
                preview = str(msg.get("content", ""))
                if len(preview) > 35:
                    preview = preview[:35] + "..."
                st.caption(f"💬 {preview}")
        else:
            st.caption("No conversations yet")
    else:
        st.caption("No conversations yet")

    st.markdown("---")
    st.caption("TripWise AI")
    st.caption("Plan • Explore • Travel")


# ============================================================
# SUGGESTIONS
# ============================================================

if not st.session_state.messages:
    st.markdown('<div class="suggestions">', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🗼  Plan a trip to Paris", use_container_width=True):
            st.session_state.pending_message = "Plan a trip to Paris"
            st.rerun()
    with col2:
        if st.button("💰  Calculate travel budget", use_container_width=True):
            st.session_state.pending_message = (
                "I have a budget of 50000 INR for a 5 day trip. "
                "Calculate my daily budget."
            )
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


# ============================================================
# CHAT INPUT
# ============================================================

user_input = st.chat_input("Describe your dream trip and budget...")

if user_input:
    st.session_state.pending_message = user_input


# ============================================================
# PROCESS MESSAGE
# ============================================================

pending_message = st.session_state.get("pending_message")

if pending_message:
    st.session_state.pending_message = None
    st.session_state.messages.append({"role": "user", "content": pending_message})

    with st.spinner("TripWise AI is planning your trip..."):
        result = send_message(pending_message)

    if result.get("error"):
        assistant_reply = f"Sorry, something went wrong.\n\nError: {result['error']}"
    else:
        # NOTE: adjust these keys to match your actual FastAPI /api/v1/chat
        # response shape. This checks a couple of common naming choices.
        assistant_reply = (
            result.get("response")
            or result.get("reply")
            or "I couldn't generate a response."
        )

    tool_calls = result.get("tool_calls") or result.get("tools_used") or []

    if tool_calls:
        tool_names = []
        for tool_call in tool_calls:
            tool_name = tool_call.get("tool") if isinstance(tool_call, dict) else tool_call
            tool_name = tool_name or "tool"
            if tool_name not in tool_names:
                tool_names.append(tool_name)

        tool_labels = {
            "search_places": "📍 Places searched",
            "calculate_budget": "💰 Budget calculated",
            "search_flights": "✈️ Flights searched",
            "search_hotels": "🏨 Hotels searched",
            "get_weather": "☀️ Weather checked",
            "convert_currency": "💱 Currency converted",
            "calculate_route": "🗺️ Route calculated",
        }
        for tool_name in tool_names:
            st.toast(tool_labels.get(tool_name, f"🔧 {tool_name}"))

    st.session_state.messages.append({"role": "assistant", "content": assistant_reply})
    st.rerun()