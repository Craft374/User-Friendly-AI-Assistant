import tkinter as tk
import customtkinter as ctk
from google import genai
import os
import threading
import json
from pathlib import Path
import time
import subprocess
from typing import List, Dict, Any
import getpass

MODEL_NAME = "gemini-2.5-flash"
with open("api_key.txt", "r", encoding="utf-8") as f:
    API_KEY = f.read().strip()

HISTORY_PATH = Path(f"chat_history_{int(time.time())}.json")
THINK_PATH = Path(f"think_history_{int(time.time())}.json")

user_name = getpass.getuser()  # 현재 로그인된 사용자 이름
with open('prompt.txt', 'r', encoding='utf-8') as f:
    SYSTEM_PROMPT = f.read().replace("{user_name}", user_name)

client = genai.Client(api_key=API_KEY)

def save_think(thinking: str, role: str = "assistant") -> None:
    
    entry = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "role": role,
        "thinking": thinking.strip(),
    }
    try:
        if THINK_PATH.exists():
            data = json.load(THINK_PATH.open("r", encoding="utf-8"))
        else:
            data = []
        data.append(entry)
        json.dump(data, THINK_PATH.open("w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass  # 로깅 실패는 무시


def load_history() -> List[Dict[str, Any]]:
    
    if HISTORY_PATH.exists():
        try:
            data = json.load(HISTORY_PATH.open("r", encoding="utf-8"))
            if not data or data[0].get("role") != "system":
                data.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
            else:

                data[0]["content"] = SYSTEM_PROMPT
            return data
        except Exception:
            pass
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def save_history(messages: List[Dict[str, str]]) -> None:
    
    try:
        json.dump(messages, HISTORY_PATH.open("w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass


def _build_prompt(messages: List[Dict[str, str]]) -> str:
    
    lines = []
    for m in messages:
        role = m.get("role", "")
        content = m.get("content", "")
        lines.append(f"[{role}]\n{content}\n")
    return "\n".join(lines).strip()


def _extract_text(response) -> str:
    
    try:
        parts = response.candidates[0].content.parts
        return "".join(getattr(p, "text", "") or "" for p in parts)
    except Exception:
        return ""


def call_chat(messages: List[Dict[str, str]], max_retries: int = 2):
    
    prompt = _build_prompt(messages)
    last_err = None
    for _ in range(max_retries + 1):
        try:
            return client.models.generate_content(
                model=MODEL_NAME,
                contents=[prompt],
            )
        except Exception as e:
            last_err = e
            time.sleep(0.2)

    raise last_err


def save_to_test_txt(text: str) -> None:
    
    try:
        with open("command.txt", "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass


class AIVoiceAssistantApp(ctk.CTk):
    

    def __init__(self):
        super().__init__()
        self.title("User-Friendly AI Assistant")
        self.geometry("900x700+450+170")  # 기본 크기
        ctk.set_appearance_mode("light")

        self.messages: List[Dict[str, str]] = load_history()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.main_frame = ctk.CTkFrame(self, fg_color="#F7F7F7")
        self.main_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.main_frame.grid_rowconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)

        self.result_box = ctk.CTkTextbox(
            self.main_frame,
            state="disabled",
            fg_color="white",
            text_color="black",
            corner_radius=10,
            border_width=1,
            border_color="#B0B0B0",
            wrap="word",
        )
        self.result_box.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        self.input_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.input_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
        self.input_frame.grid_columnconfigure(0, weight=1)

        self.chat_entry = ctk.CTkEntry(
            self.input_frame,
            placeholder_text="명령어 또는 질문을 입력하세요...",
            height=40,
            fg_color="white",
            text_color="black",
            corner_radius=10,
            border_width=1,
            border_color="#B0B0B0",
        )
        self.chat_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=0)
        self.chat_entry.bind("<Return>", self.send_message)

        self.send_button = ctk.CTkButton(
            self.input_frame,
            text="보내기",
            command=self.send_message,
            height=40,
            corner_radius=10,
            fg_color="#555555",
            hover_color="#333333",
        )
        self.send_button.grid(row=0, column=1, sticky="ew", padx=0, pady=0)

    def add_message_to_box(self, message: str, color: str = "#333333") -> None:
        self.result_box.configure(state="normal")
        self.result_box.insert(tk.END, message, color)
        self.result_box.configure(state="disabled")
        self.result_box.see(tk.END)

    def send_message(self, event=None) -> None:
        user_input = self.chat_entry.get().strip()
        if not user_input:
            return

        if user_input.lower() == "/bye":
            self.add_message_to_box("시스템: 대화를 종료합니다.\n\n", "#777777")
            self.chat_entry.delete(0, tk.END)
            self.after(2000, self.destroy)
            return

        self.add_message_to_box(f"나: {user_input}\n", "black")
        self.chat_entry.delete(0, tk.END)

        self.send_button.configure(state="disabled")
        self.chat_entry.configure(state="disabled")

        threading.Thread(target=self.process_command, args=(user_input,), daemon=True).start()

    def process_command(self, user_text: str) -> None:
        
        try:

            self.messages.append({"role": "user", "content": user_text})
            response = call_chat(self.messages)
            content = _extract_text(response) or "(빈 응답)"

            if "--func--" in content:
                display_content = content.split("--func--")[0].strip()
            else:
                display_content = content

            self.add_message_to_box(f"AI: {display_content}\n\n", "#333333")

            self.messages.append({"role": "assistant", "content": content})
            save_history(self.messages)

            save_to_test_txt(content)

            try:
                cmd_output = subprocess.check_output(
                    ["python", "command_read.py"],
                    text=True,
                    encoding="utf-8",
                    timeout=10,  # 타임아웃(초)
                ).strip()
            except (subprocess.CalledProcessError, FileNotFoundError) as e:
                cmd_output = ""  # 에러 시 2차 호출 생략
                print(f"[command_read.py 실행 에러]: {e}")
            except subprocess.TimeoutExpired:
                cmd_output = ""
                print("[command_read.py 타임아웃]")

            if cmd_output:

                second_message = {
                    "role": "system",
                    "content": (
                        "*이 메시지는 시스템이 보내는 메시지임. 답변은 유저가 보니 친절히 답해. "
                        "유저가 이전에 질문한것에 대해 답변을 해주도록. 또한 여기서는 read_folder와 같이 "
                        "시스템 답변이 필요한 함수는 작동되지 않음. 나머지 함수들은 작동함. 이미 이전에 "
                        "실행을 한 흔적이 있다면 굳이 두번 실행할 필요는 없음."
                        "만약 이게 시스템 출력물이라면 절대절대 무조건 그대로 출력하면 안되고 {cmd_output}를 써야됨. "
                        "안그러면 시스템이 에러나서 멈춰버림.\n"
                        f"{cmd_output}"
                    ),
                }
                self.messages.append(second_message)

                response2 = call_chat(self.messages)
                content2 = _extract_text(response2) or "(빈 응답)"

                code_replace = False
                if "--func--" in content2:
                    display_content2 = content2.split("--func--")[0].strip()
                else:
                    if "{cmd_output}" in content2:

                        content2 = content2.replace("{cmd_output}", cmd_output)
                        code_replace = True
                    display_content2 = content2

                self.add_message_to_box(f"AI: {display_content2}\n\n", "#333333")

                if code_replace:

                    self.messages.append({"role": "assistant", "content": "0" + content2})
                else:
                    self.messages.append({"role": "assistant", "content": content2})
                save_history(self.messages)

                save_to_test_txt(content2)

                try:
                    subprocess.run(["python", "command_read.py"], check=True, timeout=10)
                except subprocess.CalledProcessError as e:
                    print("[command_read.py 재실행 에러]")
                    print(e)
                except subprocess.TimeoutExpired:
                    print("[command_read.py 재실행 타임아웃]")

        except Exception as e:

            self.add_message_to_box(f"AI: 오류 발생: {e}\n\n", "#333333")
        finally:

            self.send_button.configure(state="normal")
            self.chat_entry.configure(state="normal")
            self.chat_entry.focus_set()

if __name__ == "__main__":
    app = AIVoiceAssistantApp()
    app.mainloop()
