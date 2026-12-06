import json

from .ai import find_pending_bot_action
from .constants import RoomSettings
from .engine import GameEngine, GameError


class OfflineGame:
    PLAYER_ID = "local_player"

    def __init__(self):
        self.engine = None

    def request(self, payload):
        try:
            data = json.loads(payload)
            if not isinstance(data, dict):
                raise GameError("单机请求格式无效。")
            return json.dumps(self._handle(data), ensure_ascii=False)
        except (GameError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            return json.dumps({"type": "error", "message": str(exc)}, ensure_ascii=False)

    def _handle(self, request):
        command = request.get("type")
        if command == "close":
            self.engine = None
            return None
        if command == "start":
            count = request.get("count")
            if not isinstance(count, int) or isinstance(count, bool) or not 4 <= count <= 15:
                raise GameError("单机对局请选择 4 至 15 人。")
            raw_name = str(request.get("name") or "").strip()[:16]
            clean_name = raw_name if len(raw_name) >= 2 else "玩家"
            specs = [{"player_id": self.PLAYER_ID, "name": clean_name, "is_bot": False}]
            specs.extend(
                {"player_id": f"bot_{index}", "name": f"AI {index}", "is_bot": True}
                for index in range(1, count)
            )
            self.engine = GameEngine(specs, settings=RoomSettings(player_count=count))
        elif self.engine is None:
            return None
        elif command == "tick":
            action = find_pending_bot_action(self.engine)
            if action is None:
                return None
            try:
                self.engine.perform_action(*action)
            except GameError:
                # Like the room server, let the AI choose again on the next tick.
                return {"type": "offline_retry"}
        elif command == "game_action":
            act = request.get("action")
            if not isinstance(act, dict):
                raise GameError("操作参数无效。")
            self.engine.perform_action(self.PLAYER_ID, act)
        else:
            raise GameError("不支持的单机操作。")

        return {
            "type": "state",
            "you": {"is_host": False, "is_spectator": False},
            "game": self.engine.get_state_for(self.PLAYER_ID),
        }
