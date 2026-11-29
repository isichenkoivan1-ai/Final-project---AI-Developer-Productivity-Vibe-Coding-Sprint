from dataclasses import dataclass, field, asdict
from typing import Any
import json

@dataclass
class Character:
    name: str = "Мандрівник"
    character_class: str = "Ще не визначено"
    level: int = 1
    hp: int = 20
    max_hp: int = 20
    mana: int = 10
    max_mana: int = 10
    location: str = "Невідома локація"
    inventory: list[str] = field(default_factory=lambda: ["Старий плащ", "Фляга води"])
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def update_from_dict(self, data: dict[str, Any]) -> None:
        # Обережно застосовуємо лише відомі поля та перевіряємо межі.
        for key in ("name", "character_class", "location", "notes"):
            if isinstance(data.get(key), str):
                setattr(self, key, data[key][:300])
        for key in ("level", "hp", "max_hp", "mana", "max_mana"):
            if isinstance(data.get(key), (int, float)):
                setattr(self, key, int(data[key]))
        if isinstance(data.get("inventory"), list):
            self.inventory = [str(x)[:120] for x in data["inventory"][:60]]
        self.level = max(1, min(self.level, 20))
        self.max_hp = max(1, min(self.max_hp, 999))
        self.hp = max(0, min(self.hp, self.max_hp))
        self.max_mana = max(0, min(self.max_mana, 999))
        self.mana = max(0, min(self.mana, self.max_mana))

@dataclass
class GameState:
    character: Character = field(default_factory=Character)
    adventure_theme: str = ""
    history: list[dict[str, str]] = field(default_factory=list)
    last_roll: str = "Ще не кидали"
    event_text: str = ""
    transcript: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "character": self.character.to_dict(),
            "adventure_theme": self.adventure_theme,
            "history": self.history,
            "last_roll": self.last_roll,
            "event_text": self.event_text,
            "transcript": self.transcript,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GameState":
        character = Character()
        raw_character = data.get("character", {})
        if isinstance(raw_character, dict):
            character.update_from_dict(raw_character)
        history = data.get("history", [])
        if not isinstance(history, list):
            history = []
        history = [m for m in history[-100:] if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
        transcript = data.get("transcript", [])
        if not isinstance(transcript, list):
            transcript = []
        return cls(
            character=character,
            adventure_theme=str(data.get("adventure_theme", ""))[:2000],
            history=history,
            last_roll=str(data.get("last_roll", "Ще не кидали"))[:500],
            event_text=str(data.get("event_text", ""))[:10000],
            transcript=[str(line)[:20000] for line in transcript[-1000:]],
        )

    def to_json(self) -> str:
        return json.dumps({
            "character": self.character.to_dict(),
            "adventure_theme": self.adventure_theme,
            "last_roll": self.last_roll,
            "event_text": self.event_text,
        }, ensure_ascii=False, indent=2)
