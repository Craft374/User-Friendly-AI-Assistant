import os
import json
from pathlib import Path
import time
import subprocess
import getpass
from google import genai

# ===== 설정 =====
MODEL_NAME = "gemini-2.5-flash"
with open('prompt.txt', 'r', encoding='utf-8') as f:
    SYSTEM_PROMPT = f.read().replace("{user_name}", user_name)
with open("api_key.txt", "r", encoding="utf-8") as f:
    API_KEY = f.read().strip()

HISTORY_PATH = Path(f"chat_history_{int(time.time())}.json")
THINK_PATH = Path(f"think_history_{int(time.time())}.json")

# ===== 유틸 =====
def save_think(thinking: str, role="assistant"):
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
        pass  # 실패해도 무시

def load_history():
    # 항상 시스템 프롬프트를 0번에 두도록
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

def save_history(messages):
    try:
        json.dump(messages, HISTORY_PATH.open("w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass

def _build_prompt(messages) -> str:
    """역할/내용을 단순 문자열로 직렬화하여 하나의 프롬프트로 전달."""
    lines = []
    for m in messages:
        role = m.get("role", "")
        content = m.get("content", "")
        lines.append(f"[{role}]\n{content}\n")
    return "\n".join(lines).strip()

def _extract_text(response) -> str:
    """gemini_test.py 스타일로 파트에서 텍스트만 합침."""
    try:
        parts = response.candidates[0].content.parts
        return "".join(getattr(p, "text", "") or "" for p in parts)
    except Exception:
        return ""

# ===== Gemini 호출 =====
def call_chat(messages, temperature=0.7, max_retries=2):
    client = genai.Client(api_key=API_KEY)  # API 키는 환경에서 설정 (예: GOOGLE_API_KEY)
    prompt = _build_prompt(messages)

    last_err = None
    for attempt in range(max_retries + 1):
        try:
            # gemini_test.py 형식과 동일
            return client.models.generate_content(
                model=MODEL_NAME,
                contents=[prompt],
            )
        except Exception as e:
            last_err = e
            time.sleep(0.2)  # 재시도 대기
    raise last_err

# ===== 메인 루프 =====
def main():
    messages = load_history()
    print("대화를 시작합니다. 종료하려면 /bye 를 입력하세요.")

    while True:
        user_text = input("You: ").strip()
        if user_text.lower() == "/bye":
            print("대화를 종료합니다.")
            break

        messages.append({"role": "user", "content": user_text})

        try:
            response = call_chat(messages)
        except Exception as e:
            print("\n[오류] 모델 응답 처리 중 문제가 발생했습니다.")
            print(str(e))
            print("→ 메시지를 조금 길게 쓰거나 표현을 바꿔 다시 시도해보세요.\n")
            continue

        # Gemini 응답 텍스트 추출
        content = _extract_text(response) or "(빈 응답)"
        print("출력 결과:")
        if "--func--" in content:
            print(content.split("--func--")[0].strip())
        else:
            print(content)
        print()

        # 히스토리 저장 및 결과 파일 저장
        messages.append({"role": "assistant", "content": content})
        save_history(messages)
        try:
            with open("command.txt", "w", encoding="utf-8") as f:
                f.write(content)
        except Exception:
            pass

        # command_read.py 실행 및 출력이 있으면 2차 호출
        try:
            cmd_output = subprocess.check_output(
                ["python", "command_read.py"],
                text=True,
                encoding="utf-8",
            ).strip()

            if cmd_output:
                # 시스템이 보낸 후속 메시지(사용자에게 보이는 콘솔 응답 유도)
                messages.append({
                    "role": "system",
                    "content": (
                        "*이 메시지는 시스템이 보내는 메시지임. 답변은 유저가 보니 친절히 답해. "
                        "유저가 이전에 질문한것에 대해 답변을 해주도록. 또한 여기서는 read_folder와 같이 "
                        "시스템 답변이 필요한 함수는 작동되지 않음. 나머지 함수들은 작동함. 이미 이전에 "
                        "실행을 한 흔적이 있다면 굳이 두번 실행할 필요는 없음."
                        "만약 이게 시스템 출력물이라면 절대절대 무조건 그대로 출력하면 안되고 {cmd_output}를 써야됨. 안그러면 시스템이 에러나서 멈춰버림.\n"
                        f"{cmd_output}"
                    ),
                })

                try:
                    response2 = call_chat(messages)
                    content2 = _extract_text(response2) or "(빈 응답)"
                    code_replace = False
                    if "--func--" in content2:
                        content2 = content2.split("--func--")[0].strip()
                    else:
                        if "{cmd_output}" in content2:
                            content2 = content2.replace("{cmd_output}", cmd_output)
                            code_replace = True
                        print(content2)
                    print()

                    # 히스토리 반영 및 파일 저장
                    if code_replace:
                        messages.append({"role": "assistant", "content": "0" + content2})
                    else:
                        messages.append({"role": "assistant", "content": content2})
                    code_replace = False
                    save_history(messages)
                    try:
                        with open("command.txt", "w", encoding="utf-8") as f:
                            f.write(content2)
                    except Exception:
                        pass

                    # 후속 실행(필요시)
                    try:
                        subprocess.run(["python", "command_read.py"], check=True)
                    except subprocess.CalledProcessError as e:
                        print("[command_read.py 재실행 에러]")
                        print(e)
                except Exception as e:
                    print("[후속 호출 에러]")
                    print(e)

        except subprocess.CalledProcessError as e:
            print("[command_read.py 실행 에러]")
            print(e.output)


if __name__ == "__main__":
    main()
