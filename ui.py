import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
from pathlib import Path
import json

from .models import GameState
from .ai import OpenRouterClient
from .dice import roll_expression
from .logger import log, read_log
from .config import APP_NAME

class DnDApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("1120x760")
        self.root.minsize(900, 620)
        self.state = GameState()
        self.client = None
        self.pending_roll = None
        self._show_main_menu()

    def run(self):
        self.root.mainloop()

    def _clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def _show_main_menu(self):
        self._clear()
        outer = ttk.Frame(self.root, padding=40)
        outer.pack(expand=True)
        ttk.Label(outer, text="D&D", font=("Segoe UI", 34, "bold")).pack(pady=8)
        ttk.Label(outer, text="Твоя пригода починається тут", font=("Segoe UI", 15)).pack(pady=8)
        ttk.Button(outer, text="Розпочати гру", command=self._show_theme_screen).pack(pady=(24, 8), ipadx=24, ipady=10)
        ttk.Button(outer, text="Завантажити пригоду", command=self._load_adventure).pack(pady=6, ipadx=16, ipady=6)
        ttk.Label(outer, text="Потрібен API-ключ OpenRouter у файлі .env", foreground="#666").pack()

    def _show_theme_screen(self):
        self._clear()
        frame = ttk.Frame(self.root, padding=30)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Яку пригоду зіграємо?", font=("Segoe UI", 22, "bold")).pack(anchor="w", pady=(0, 14))
        self.theme_text = tk.Text(frame, height=5, wrap="word", font=("Segoe UI", 12))
        self.theme_text.pack(fill="x", pady=8)
        self.theme_text.insert("1.0", "Темне фентезі про загублене місто під землею")
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=12)
        ttk.Button(buttons, text="Почати пригоду", command=self._start_adventure).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Назад", command=self._show_main_menu).pack(side="left")

    def _start_adventure(self):
        theme = self.theme_text.get("1.0", "end").strip()
        if not theme:
            messagebox.showwarning("Потрібна тема", "Введи тему пригоди.")
            return
        self.state = GameState(adventure_theme=theme)
        self.pending_roll = None
        self._build_game_screen()
        self._send_action("Почни пригоду за темою. Представ персонажа, запропонуй стартову ситуацію та заповни початкові характеристики.")

    def _build_game_screen(self):
        self._clear()
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=3)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)

        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.story = tk.Text(left, wrap="word", state="disabled", font=("Segoe UI", 11), padx=12, pady=12)
        self.story.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(left, command=self.story.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.story.configure(yscrollcommand=scroll.set)

        right = ttk.Frame(main, padding=10, relief="groove")
        right.grid(row=0, column=1, sticky="nsew")
        ttk.Label(right, text="Персонаж", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(0, 8))
        self.stats = ttk.Label(right, text="", justify="left", font=("Segoe UI", 10))
        self.stats.pack(anchor="w", fill="x")
        ttk.Separator(right).pack(fill="x", pady=10)
        ttk.Label(right, text="Інвентар", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.inventory = tk.Listbox(right, height=9)
        self.inventory.pack(fill="x", pady=6)
        ttk.Label(right, text="Кидок кубика", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(8, 0))
        self.roll_label = ttk.Label(right, text="Ще не кидали", wraplength=250)
        self.roll_label.pack(anchor="w", pady=4)
        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Button(right, text="Зберегти пригоду", command=self._save_adventure).pack(fill="x", pady=3)
        ttk.Button(right, text="Завантажити пригоду", command=self._load_adventure).pack(fill="x", pady=3)
        ttk.Button(right, text="Завантажити лог", command=self._download_log).pack(fill="x", pady=3)
        ttk.Button(right, text="Показати лог", command=self._show_log).pack(fill="x", pady=3)
        ttk.Button(right, text="Нова пригода", command=self._show_main_menu).pack(fill="x", pady=3)

        bottom = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        bottom.pack(fill="x")
        self.action_entry = tk.Text(bottom, height=3, wrap="word", font=("Segoe UI", 11))
        self.action_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.action_entry.bind("<Control-Return>", lambda _e: self._submit_action())
        self.send_button = ttk.Button(bottom, text="Виконати дію", command=self._submit_action)
        self.send_button.pack(side="right", ipadx=12, ipady=8)
        self._refresh_stats()
        for line in self.state.transcript:
            self._append_story(line, record=False)

    def _append_story(self, text, record=True):
        if record:
            self.state.transcript.append(text)
        self.story.configure(state="normal")
        self.story.insert("end", text + "\n\n")
        self.story.see("end")
        self.story.configure(state="disabled")

    def _refresh_stats(self):
        c = self.state.character
        self.stats.configure(text=(
            f"Ім'я: {c.name}\nКлас: {c.character_class}\nРівень: {c.level}\n"
            f"HP: {c.hp}/{c.max_hp}\nМана: {c.mana}/{c.max_mana}\nЛокація: {c.location}"
        ))
        self.inventory.delete(0, "end")
        for item in c.inventory:
            self.inventory.insert("end", item)
        self.roll_label.configure(text=self.state.last_roll)

    def _submit_action(self):
        action = self.action_entry.get("1.0", "end").strip()
        if not action:
            return
        self.action_entry.delete("1.0", "end")
        self._send_action(action)

    def _send_action(self, action, roll_result=None):
        if self.pending_roll and roll_result is None:
            messagebox.showinfo("Потрібен кидок", "Спочатку кинь кубик для попередньої дії.")
            return
        self.send_button.configure(state="disabled")
        self._append_story("Ти: " + action)
        log(f"Дія гравця: {action}")
        if roll_result:
            self.state.last_roll = roll_result
            log(f"Результат кубика: {roll_result}")
        self._append_story("Майстер думає...")
        threading.Thread(target=self._ai_worker, args=(action, roll_result), daemon=True).start()

    def _ai_worker(self, action, roll_result):
        try:
            if self.client is None:
                self.client = OpenRouterClient()
            result = self.client.ask(self.state, action, roll_result)
            self.root.after(0, lambda: self._handle_ai_result(action, roll_result, result))
        except Exception as exc:
            self.root.after(0, lambda err=str(exc): self._handle_error(err))

    def _handle_error(self, error):
        self.send_button.configure(state="normal")
        self._append_story("Помилка: " + error)
        log("Помилка: " + error)

    def _handle_ai_result(self, action, roll_result, result):
        self.send_button.configure(state="normal")
        # Додаємо відповідь до історії чату, щоб ШІ пам'ятав контекст.
        story = str(result.get("story", "Майстер не додав опис події."))
        self._append_story("Майстер: " + story)
        self.state.event_text = story
        updates = result.get("character_updates", {})
        if isinstance(updates, dict):
            self.state.character.update_from_dict(updates)
        self.state.history.append({"role": "user", "content": action})
        self.state.history.append({"role": "assistant", "content": str(result)})
        self._refresh_stats()
        log("Відповідь майстра: " + story)
        log("Оновлений стан: " + self.state.to_json())

        roll = result.get("roll")
        if result.get("needs_roll") and isinstance(roll, dict):
            self.pending_roll = roll
            self._show_roll_dialog(roll)
        else:
            self.pending_roll = None

        note = result.get("system_note")
        if note:
            log("Системна примітка: " + str(note))

    def _show_roll_dialog(self, roll):
        dice = str(roll.get("dice") or "d20")
        reason = str(roll.get("reason") or "Перевірка")
        win = tk.Toplevel(self.root)
        win.title("Кидок кубика")
        win.transient(self.root)
        win.grab_set()
        frame = ttk.Frame(win, padding=20)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Потрібен кидок!", font=("Segoe UI", 16, "bold")).pack(pady=5)
        ttk.Label(frame, text=f"{reason}\nФормат: {dice}").pack(pady=5)
        ttk.Button(frame, text="Кинути кубик", command=lambda: self._do_roll(win, dice)).pack(pady=8)
        ttk.Button(frame, text="Скасувати кидок", command=win.destroy).pack()

    def _do_roll(self, window, expression):
        try:
            total, detail = roll_expression(expression)
        except Exception as exc:
            messagebox.showerror("Помилка кубика", str(exc))
            return
        window.destroy()
        self.pending_roll = None
        self.state.last_roll = detail
        self._refresh_stats()
        self._send_action("Продовжуй розв'язання попередньої дії з урахуванням кидка.", roll_result=detail)

    def _save_adventure(self):
        path = filedialog.asksaveasfilename(
            title="Зберегти пригоду", defaultextension=".json",
            filetypes=[("Збереження D&D", "*.json")],
            initialfile="my_adventure.json"
        )
        if not path:
            return
        try:
            payload = self.state.to_dict()
            payload["pending_roll"] = self.pending_roll
            Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            log(f"Пригоду збережено у файл: {path}")
            messagebox.showinfo("Пригоду збережено", "Стан персонажа, історію та сюжет збережено.")
        except Exception as exc:
            messagebox.showerror("Не вдалося зберегти", str(exc))
            log(f"Помилка збереження пригоди: {exc}")

    def _load_adventure(self):
        path = filedialog.askopenfilename(
            title="Завантажити пригоду",
            filetypes=[("Збереження D&D", "*.json"), ("Усі файли", "*.*")]
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("character", {}), dict):
                raise ValueError("Це не схоже на файл збереження D&D.")
            self.state = GameState.from_dict(data)
            raw_pending = data.get("pending_roll")
            self.pending_roll = raw_pending if isinstance(raw_pending, dict) else None
            self._build_game_screen()
            log(f"Пригоду завантажено з файлу: {path}")
            if self.pending_roll:
                self.root.after(250, lambda roll=self.pending_roll: self._show_roll_dialog(roll))
            messagebox.showinfo("Пригоду завантажено", "Історію та характеристики відновлено.")
        except Exception as exc:
            messagebox.showerror("Не вдалося завантажити", f"Файл не вдалося прочитати.\n{exc}")
            log(f"Помилка завантаження пригоди: {exc}")

    def _download_log(self):
        path = filedialog.asksaveasfilename(
            title="Зберегти лог", defaultextension=".log",
            filetypes=[("Лог", "*.log"), ("Текст", "*.txt")],
            initialfile="dnd_session.log"
        )
        if path:
            Path(path).write_text(read_log(), encoding="utf-8")
            messagebox.showinfo("Готово", "Лог збережено.")

    def _show_log(self):
        win = tk.Toplevel(self.root)
        win.title("Лог сесії")
        win.geometry("800x500")
        text = tk.Text(win, wrap="word")
        text.pack(fill="both", expand=True)
        text.insert("1.0", read_log())
        text.configure(state="disabled")
