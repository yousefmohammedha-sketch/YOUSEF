import os
import re
import sqlite3
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

# Put your own values in Environment Variables (or replace defaults locally)
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "my_verify_token_123")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "PASTE_YOUR_WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "PASTE_YOUR_PHONE_NUMBER_ID")
GRAPH_VERSION = os.getenv("GRAPH_VERSION", "v21.0")
DB_PATH = os.getenv("DB_PATH", "subscriptions.db")

# Optional: comma-separated list of allowed WhatsApp phone numbers (digits only, e.g. "966501234567,966507654321")
# Leave empty "" to allow anyone who messages the bot
ALLOWED_SENDERS_RAW = os.getenv("ALLOWED_SENDERS", "").strip()
ALLOWED_SENDERS = {
    re.sub(r"\D", "", x) for x in ALLOWED_SENDERS_RAW.split(",") if x.strip()
}


def lookup_subscription(sub_no: str):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute(
        "SELECT subscription_no, latitude, longitude FROM subscriptions WHERE subscription_no = ?",
        (sub_no.strip(),),
    )
    row = cur.fetchone()
    conn.close()
    return row


def send_whatsapp_text(to_wa_id: str, body_text: str):
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_wa_id,
        "type": "text",
        "text": {"body": body_text},
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=15)
        if resp.status_code >= 400:
            print("WhatsApp API error:", resp.status_code, resp.text)
    except Exception as e:
        print("Request error:", e)


@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "running", "db_exists": os.path.exists(DB_PATH)}), 200


@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200
    return "Forbidden", 403


@app.route("/webhook", methods=["POST"])
def receive_message():
    data = request.get_json(silent=True) or {}
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                sender = re.sub(r"\D", "", str(msg.get("from", "")))
                if not sender:
                    continue

                if ALLOWED_SENDERS and sender not in ALLOWED_SENDERS:
                    print(f"Blocked unauthorized sender: {sender}")
                    continue

                if msg.get("type") == "text":
                    text = msg.get("text", {}).get("body", "").strip()
                    match = re.search(r"\d{5,}", text)
                    if not match:
                        send_whatsapp_text(
                            sender,
                            "أرسل رقم الاشتراك (Subscription No) للحصول على Latitude و Longitude.",
                        )
                        continue

                    sub_no = match.group(0)
                    found = lookup_subscription(sub_no)
                    if found:
                        _, lat, lon = found
                        maps_url = f"https://maps.google.com/?q={lat},{lon}"
                        reply = (
                            f"رقم الاشتراك: {sub_no}\n"
                            f"Latitude: {lat}\n"
                            f"Longitude: {lon}\n"
                            f"الموقع: {maps_url}"
                        )
                    else:
                        reply = f"لم يتم العثور على رقم الاشتراك ({sub_no}) في قاعدة البيانات."
                    send_whatsapp_text(sender, reply)

    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
