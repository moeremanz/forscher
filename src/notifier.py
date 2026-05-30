"""
Forscher — Telegram Notifier

Sends formatted messages to Telegram via Bot API.
"""

import json
import urllib.request
import urllib.error


TELEGRAM_API = "https://api.telegram.org/bot"


def send_message(bot_token: str, chat_id: str, text: str,
                 parse_mode: str = "Markdown") -> bool:
    """
    Send a message to a Telegram chat.

    Args:
        bot_token: Telegram Bot API token
        chat_id: target chat ID
        text: message text
        parse_mode: Markdown or HTML

    Returns True if successful.
    """
    url = f"{TELEGRAM_API}{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
    }

    data = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}

    req = urllib.request.Request(url, data=data, headers=headers)

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read())
            return result.get("ok", False)
    except Exception as e:
        print(f"[ERROR] Telegram send failed: {e}")
        return False


def send_split_message(bot_token: str, chat_id: str, text: str,
                       parse_mode: str = "Markdown") -> bool:
    """
    Send a long message, splitting if it exceeds Telegram's 4096 char limit.
    """
    MAX_LEN = 4000  # Leave room for code block markers

    if len(text) <= MAX_LEN:
        return send_message(bot_token, chat_id, text, parse_mode)

    # Split by pair sections
    parts = text.split("```")
    chunks = []
    current = ""

    for part in parts:
        candidate = current + ("```" if current else "") + part + ("```" if not current else "")
        if len(candidate) > MAX_LEN and current:
            chunks.append(current)
            current = part
        else:
            current = candidate

    if current:
        chunks.append(current)

    success = True
    for chunk in chunks:
        if chunk.strip():
            ok = send_message(bot_token, chat_id, chunk.strip(), parse_mode)
            if not ok:
                success = False

    return success
