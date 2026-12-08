"""Ephemeral, role-scoped WebRTC signaling for the single-process local demo.

No video/audio is uploaded to this API. Only bounded negotiation messages.
"""
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class Signal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["offer", "answer", "ice", "leave"]
    target: str = Field(pattern=r"^[a-f0-9-]{36}$")
    payload: str = Field(default="", max_length=65000)


class Signaling:
    def __init__(self):
        self.rooms = {}
        self.lock = Lock()

    def exchange(self, wid, role, client, signal=None):
        now = monotonic()
        other = "patient" if role == "clinician" else "clinician"
        with self.lock:
            for key, room in list(self.rooms.items()):
                for r, peer in list(room.items()):
                    if now - peer["seen"] > 20:
                        del room[r]
                if not room:
                    del self.rooms[key]
            if wid not in self.rooms and len(self.rooms) >= 128:
                raise HTTPException(503, "Local call capacity reached.")
            room = self.rooms.setdefault(wid, {})
            peer = room.get(role)
            if peer is None or peer["id"] != client:
                if signal is not None:
                    raise HTTPException(409, "Join the call before signaling.")
                peer = {"id": client, "seen": now, "messages": deque(maxlen=128)}
                room[role] = peer
            peer["seen"] = now
            remote = room.get(other)
            if signal is not None:
                if signal.kind == "leave":
                    del room[role]
                    return {"peer": None, "messages": []}
                if not remote or remote["id"] != signal.target:
                    raise HTTPException(409, "The other participant changed. Reconnect.")
                remote["messages"].append({"from": client, "kind": signal.kind, "payload": signal.payload})
                return {"peer": remote["id"], "messages": []}
            messages = list(peer["messages"])
            peer["messages"].clear()
            return {"peer": remote["id"] if remote else None, "messages": messages}


signaling = Signaling()
