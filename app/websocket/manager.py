"""
WebSocket Connection Manager — manages connections per match_id
"""
import asyncio
import json
from typing import Dict, List
from fastapi import WebSocket


class ConnectionManager:
    """Manages WebSocket connections grouped by match_id."""

    def __init__(self):
        # match_id → list of active WebSocket connections
        self.active_connections: Dict[str, List[WebSocket]] = {}
        # match_id → current match state
        self.match_states: Dict[str, dict] = {}

    async def connect(self, websocket: WebSocket, match_id: str):
        await websocket.accept()
        if match_id not in self.active_connections:
            self.active_connections[match_id] = []
        self.active_connections[match_id].append(websocket)
        print(f"[WS] Client connected to match {match_id}. Total: {self.client_count(match_id)}")

        # Send current state immediately on connect
        if match_id in self.match_states:
            await websocket.send_text(json.dumps(self.match_states[match_id]))

    def disconnect(self, websocket: WebSocket, match_id: str):
        if match_id in self.active_connections:
            try:
                self.active_connections[match_id].remove(websocket)
            except ValueError:
                pass
            if not self.active_connections[match_id]:
                del self.active_connections[match_id]
        print(f"[WS] Client disconnected from match {match_id}")

    async def broadcast(self, match_id: str, data: dict):
        """Send JSON data to all clients watching this match."""
        if match_id not in self.active_connections:
            return
        # Update stored state
        self.match_states[match_id] = data
        message = json.dumps(data)
        dead = []
        for ws in self.active_connections.get(match_id, []):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, match_id)

    def update_match_state(self, match_id: str, state: dict):
        self.match_states[match_id] = state

    def client_count(self, match_id: str) -> int:
        return len(self.active_connections.get(match_id, []))

    def has_clients(self, match_id: str) -> bool:
        return self.client_count(match_id) > 0

    async def send_ping(self, match_id: str):
        """Send ping to keep connections alive."""
        await self.broadcast(match_id, {"type": "ping", "match_id": match_id})


# Global singleton
manager = ConnectionManager()
