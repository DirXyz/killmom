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
            return json.dumps(self._handle(json.loads(payload)), ensure_ascii=False)
        except GameError as exc:
            return json.dumps({"type": "error", "message": str(exc)}, ensure_ascii=False)

    def _handle(self, request):
        command = request["type"]
        if command == "close":
            self.engine = None
            return None
        if command == "start":
            count = request["count"]
            if not isinstance(count, int) or not 4 <= count <= 15:
                raise GameError("单机对局请选择 4 至 15 人。")
            specs = [{"player_id": self.PLAYER_ID, "name": request["name"], "is_bot": False}]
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
            self.engine.perform_action(self.PLAYER_ID, request["action"])
        else:
            raise GameError("不支持的单机操作。")

        return {
            "type": "state",
            "you": {"is_host": False, "is_spectator": False},
            "game": self.engine.get_state_for(self.PLAYER_ID),
        }
