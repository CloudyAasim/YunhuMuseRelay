"""Yunhu webhook relay: signal only, never stores message content.

On a valid event from the allowed user, records only a counter (seq)
and a timestamp. The Muse side polls /signal; when seq changes (including resetting
on restart) it
wakes up and fetches the actual message from Yunhu's own history API,
then replies as itself through the Yunhu bot API.

Environment variables:
    RELAY_SECRET     shared secret required by the /poll endpoint
    ALLOWED_USER_ID  Yunhu userId whose messages count; all others ignored
    PORT             listen port (default 8080)
"""
import os, hmac, time
from aiohttp import web

SECRET = os.environ["RELAY_SECRET"]
ALLOWED_USER = os.environ["ALLOWED_USER_ID"]
state = {"seq": 0, "last_at": 0}

def authed(req):
    return hmac.compare_digest(req.headers.get("X-Relay-Secret", ""), SECRET)

async def webhook(req):
    try:
        body = await req.json()
    except Exception:
        return web.json_response({"code": 1, "msg": "ignored"})
    event = body.get("event", {})
    sender = str(event.get("sender", {}).get("senderId", ""))
    # Only count real messages from the allowed user; drop everything else.
    # The message content itself is deliberately never read or stored.
    if sender == ALLOWED_USER and body.get("header", {}).get("eventType") == "message.receive.normal":
        state["seq"] += 1
        state["last_at"] = int(time.time())
    return web.json_response({"code": 1, "msg": "success"})

async def signal(req):
    # No content, only a counter and a timestamp. Safe to expose without auth.
    return web.json_response({"seq": state["seq"], "last_at": state["last_at"]})

async def poll(req):
    if not authed(req):
        return web.Response(status=403)
    return web.json_response({"seq": state["seq"], "last_at": state["last_at"]})

app = web.Application()
app.router.add_post("/yunhu-webhook", webhook)
app.router.add_get("/signal", signal)
app.router.add_get("/poll", poll)
app.router.add_get("/", lambda r: web.Response(text="ok"))

if __name__ == "__main__":
    web.run_app(app, port=int(os.environ.get("PORT", "8080")))
