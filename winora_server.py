from flask import Flask, Response, request, jsonify, send_from_directory
from TikTokLive import TikTokLiveClient
from TikTokLive.events import (
    ConnectEvent,
    DisconnectEvent,
    FollowEvent,
    ShareEvent,
    LikeEvent,
    GiftEvent
)
import threading
import json
import queue

app = Flask(__name__)
events_queue = queue.Queue()
client = None
client_thread = None


@app.route("/")
def home():
    return send_from_directory(".", "index.html")


def send_event(event_type, **data):
    events_queue.put({
        "type": event_type,
        **data
    })


def start_tiktok(username):
    global client

    client = TikTokLiveClient(unique_id=username)

    @client.on(ConnectEvent)
    async def on_connect(event):
        send_event("connected", user=username)

    @client.on(DisconnectEvent)
    async def on_disconnect(event):
        send_event("disconnected")

@client.on(FollowEvent)
async def on_follow(event):
    print("WINORA FOLLOW:", event.user.nickname)
    send_event("follow", user=event.user.nickname)
    @client.on(ShareEvent)
    async def on_share(event):
        send_event("share", user=event.user.nickname)

    @client.on(LikeEvent)
    async def on_like(event):
        send_event(
            "like",
            user=event.user.nickname,
            count=getattr(event, "count", 1)
        )

    @client.on(GiftEvent)
    async def on_gift(event):
        send_event(
            "gift",
            user=event.user.nickname,
            gift=event.gift.name
        )

    try:
        client.run()
    except Exception as error:
        send_event("error", message=str(error))


@app.route("/api/connect", methods=["POST"])
def connect():
    global client_thread

    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip().lstrip("@")

    if not username:
        return jsonify({"error": "חסר שם משתמש"}), 400

    if client_thread and client_thread.is_alive():
        return jsonify({"error": "כבר קיים ניסיון חיבור. הפעל מחדש את השרת."}), 409

    client_thread = threading.Thread(
        target=start_tiktok,
        args=(username,),
        daemon=True
    )
    client_thread.start()

    return jsonify({
        "message": "ניסיון התחברות התחיל",
        "username": username
    })


@app.route("/api/stream")
def stream():
    def generate():
        while True:
            try:
                event = events_queue.get(timeout=20)
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except queue.Empty:
                yield ": keep-alive\n\n"

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@app.route("/api/status")
def status():
    return jsonify({
        "server": "WINORA",
        "ready": True
    })


if __name__ == "__main__":
    print("WINORA server starting...")
    app.run(host="127.0.0.1", port=5000, threaded=True)
