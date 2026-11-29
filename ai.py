import json
import requests
from .config import OPENROUTER_API_KEY, OPENROUTER_MODEL, OPENROUTER_URL
from .models import GameState
from .logger import log

SYSTEM_PROMPT = """
Ти — майстер настільної рольової гри в дусі D&D. Веди пригоду українською, цікаво,
послідовно та інтерактивно. Не вирішуй за гравця, що він робить. Описуй наслідки дій.
Поточний стан персонажа є джерелом правди; змінюй його лише логічно. Якщо для дії
потрібен випадковий результат, попроси кинути кубик. Не вигадуй результат кубика сам.
Відповідай СТРОГО валідним JSON без Markdown у такому форматі:
{
  "story": "опис події для гравця",
  "needs_roll": true,
  "roll": {"dice": "d20+2", "reason": "перевірка спритності"},
  "character_updates": {
    "name": "...",
    "character_class": "...",
    "level": 1,
    "hp": 20,
    "max_hp": 20,
    "mana": 10,
    "max_mana": 10,
    "location": "...",
    "inventory": ["..."],
    "notes": "..."
  },
  "system_note": "короткий запис для журналу"
}
Якщо кидок не потрібен, needs_roll=false, roll=null. У character_updates повертай повний
актуальний стан, включно з незміненими полями. Не зменшуй характеристики без причини.
"""

class OpenRouterClient:
    def __init__(self):
        if not OPENROUTER_API_KEY or OPENROUTER_API_KEY == "встав_свій_ключ_сюди":
            raise RuntimeError(
                "Не знайдено API-ключ. Створи файл .env на основі .env.example "
                "і встав ключ у OPENROUTER_API_KEY."
            )

    def ask(self, state: GameState, user_action: str, roll_result: str | None = None) -> dict:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.append({
            "role": "system",
            "content": "Поточний стан гри (JSON):\n" + state.to_json()
        })
        # Зберігаємо недавню історію, щоб запит не розростався безмежно.
        messages.extend(state.history[-16:])
        payload = {
            "action": user_action,
            "roll_result": roll_result,
            "adventure_theme": state.adventure_theme,
        }
        messages.append({
            "role": "user",
            "content": json.dumps(payload, ensure_ascii=False)
        })
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost",
            "X-Title": "DnD Adventure App",
        }
        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json={
                "model": OPENROUTER_MODEL,
                "messages": messages,
                "temperature": 0.8,
                "response_format": {"type": "json_object"},
            },
            timeout=90,
        )
        if not response.ok:
            raise RuntimeError(f"OpenRouter повернув помилку {response.status_code}: {response.text[:600]}")
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        try:
            result = json.loads(content)
        except json.JSONDecodeError as exc:
            raise RuntimeError("ШІ повернув невалідний JSON. Спробуй ще раз.") from exc
        if not isinstance(result, dict) or "story" not in result:
            raise RuntimeError("Відповідь ШІ має неочікуваний формат.")
        log(f"OpenRouter запит завершено; модель={data.get('model', OPENROUTER_MODEL)}")
        return result
