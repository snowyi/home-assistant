"""Small asynchronous Snowyi client. Supply a trusted aiohttp session."""
import asyncio
import random
import time
from datetime import datetime, timezone
from urllib.parse import urlencode, urlsplit
from uuid import uuid4


class ApiError(Exception):
    pass


class Client:
    def __init__(self, session, origin, token=None, *, trust_context=None):
        url = urlsplit(origin)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.query or url.fragment or url.path not in ("", "/") or url.port == 0):
            raise ValueError("HTTPS origin required")
        self.base = "https://" + url.netloc + "/api/v1"
        self.session = session
        self.tls_options = {"ssl": trust_context} if trust_context is not None else {}
        self.token = token
        self.online = False
        self.items = {}
        self.cursor = None
        self.last_snapshot = None
        self.last_event = None
        self.last_control = None
        self.last_error = None
        self.listeners = set()
        self._refresh_lock = asyncio.Lock()
        self._refreshed_at = 0.0

    def headers(self):
        return {"Authorization": "Bearer " + self.token} if self.token else {}

    async def request(self, path, data=None, method=None):
        async with asyncio.timeout(12):
            async with self.session.request(method or ("GET" if data is None else "POST"),
                                            self.base + path, json=data, headers=self.headers(),
                                            allow_redirects=False, **self.tls_options) as reply:
                if reply.status == 401:
                    raise ApiError("unauthorized")
                if reply.status >= 300:
                    raise ApiError("request_rejected")
                return await reply.json()

    async def pair(self, code):
        info = await self.request("/info")
        if info.get("api") != 1:
            raise ApiError("unsupported_api")
        self.token = (await self.request("/pairings", {"code": code}))["token"]
        return info["gatewayId"]

    def layout(self):
        return {key: (v["kind"], v.get("category"), v["name"], v["deviceId"], v["capabilities"])
                for key, v in self.items.items()}

    async def catalogue(self, limit=100):
        params = {"limit": limit}
        while True:
            page = await self.request("/catalogue?" + urlencode(params))
            yield page
            if page["nextOffset"] is None:
                return
            params.update(offset=page["nextOffset"], revision=page["revision"])

    async def sync(self):
        snap = await self.request("/snapshot")
        self.items = {e["id"]: e for e in snap["endpoints"]}
        self.cursor = snap["epoch"], snap["seq"]
        self.last_snapshot = datetime.now(timezone.utc).isoformat()
        self.notify("catalogue", {})

    async def refresh(self):
        """Refresh reported values without advancing the stream past button events."""
        requested = time.monotonic()
        async with self._refresh_lock:
            if self._refreshed_at >= requested:
                return
            snap = await self.request("/snapshot")
            if not self.online or not self.cursor or self.cursor[0] != snap["epoch"]:
                raise ApiError("offline")
            for item in snap["endpoints"]:
                previous = self.items.get(item["id"])
                if previous and item["revision"] > previous["revision"]:
                    self.items[item["id"]] = item
                    self.notify("state", item)
            self.last_snapshot = datetime.now(timezone.utc).isoformat()
            self._refreshed_at = time.monotonic()

    async def control(self, endpoint, capability, value):
        if not self.online:
            raise ApiError("offline")
        result = await self.request("/commands", {
            "endpoint": endpoint, "capability": capability, "value": value,
            "expiresAt": int(time.time() * 1000) + 10000, "key": uuid4().hex,
        })
        async with asyncio.timeout(14):
            delay = .1
            while result["status"] in {"accepted", "executing"}:
                await asyncio.sleep(delay)
                result = await self.request("/commands/" + result["id"])
                delay = min(1, delay * 2)
        self.last_control = result["status"]
        # A cover may acknowledge dispatch but report its position later.
        if result["status"] == "dispatched" and capability in {
            "stop", "position", "source", "volume", "volume_up", "volume_down", "mute",
            "play", "pause", "next_track", "previous_track", "remote_key",
        }:
            return result
        if result["status"] not in {"observed", "confirmed"}:
            raise ApiError(result["status"])
        return result

    def notify(self, kind, data):
        for fn in tuple(self.listeners):
            fn(kind, data)

    def receive(self, event):
        kind = event["type"]
        epoch, seq = self.cursor
        if event["epoch"] != epoch or kind in {"reset", "catalogue"}:
            self.cursor = None
            return False
        if kind == "ready":
            self.online = True
            self.last_error = None
        elif event["seq"] <= seq:
            return True
        elif kind == "state":
            item = event["data"]
            previous = self.items.get(item["id"])
            if previous and item.get("revision", 0) < previous.get("revision", 0):
                self.cursor = epoch, event["seq"]
                return True
            self.items[item["id"]] = item
        self.cursor = epoch, max(seq, event["seq"])
        self.last_event = datetime.now(timezone.utc).isoformat()
        self.notify(kind, event["data"])
        return True

    async def listen(self, reauth, reload_entry):
        from aiohttp import ClientError, WSServerHandshakeError, WSMsgType

        failures = 0
        while True:
            resync = False
            try:
                if self.cursor is None:
                    before = self.layout()
                    await self.sync()
                    if self.layout() != before:
                        reload_entry()
                        return
                epoch, seq = self.cursor
                url = "wss:" + self.base[6:] + "/events?" + urlencode({"epoch": epoch, "after": seq})
                async with self.session.ws_connect(url, headers=self.headers(), heartbeat=25,
                                                   **self.tls_options) as ws:
                    async for message in ws:
                        if message.type != WSMsgType.TEXT:
                            break
                        if not self.receive(message.json()):
                            resync = True
                            break
                        if self.online:
                            failures = 0
            except (ClientError, OSError, TimeoutError, ApiError, ValueError, KeyError) as exc:
                self.last_error = type(exc).__name__
                if ((isinstance(exc, WSServerHandshakeError) and exc.status == 401)
                        or (isinstance(exc, ApiError) and str(exc) == "unauthorized")):
                    reauth()
                    return
            finally:
                self.online = False
                self.notify("offline", {})
            # Refresh promptly after an epoch change. Back off repeated resets too.
            if resync and failures < 10:
                delay = 0.1
            else:
                delay = min(30, 2 ** max(0, failures - 9))
            failures = min(failures + 1, 14)
            await asyncio.sleep(delay + random.random() * 0.2)
