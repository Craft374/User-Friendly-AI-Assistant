from ollama import chat, ChatResponse
import os
import json
from pathlib import Path
import time
import subprocess
import getpass

MODEL_NAME = 'gpt-oss:20b'
with open('prompt.txt', 'r', encoding='utf-8') as f:
    SYSTEM_PROMPT = f.read().replace("{user_name}", user_name)


HISTORY_PATH = Path(f'chat_history_{int(time.time())}.json')
THINK_PATH = Path(f'think_history_{int(time.time())}.json')

def save_think(thinking: str, role="assistant"):
    entry = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "role": role,
        "thinking": thinking.strip()
    }
    try:
        if THINK_PATH.exists():
            data = json.load(THINK_PATH.open('r', encoding='utf-8'))
        else:
            data = []
        data.append(entry)
        json.dump(data, THINK_PATH.open('w', encoding='utf-8'), ensure_ascii=False, indent=2)
    except Exception:
        pass

def load_history():
    if HISTORY_PATH.exists():
        try:
            data = json.load(HISTORY_PATH.open('r', encoding='utf-8'))
            if not data or data[0].get('role') != 'system':
                data.insert(0, {'role': 'system', 'content': SYSTEM_PROMPT})
            else:
                data[0]['content'] = SYSTEM_PROMPT
            return data
        except Exception:
            pass
    return [{'role': 'system', 'content': SYSTEM_PROMPT}]

def save_history(messages):
    try:
        json.dump(messages, HISTORY_PATH.open('w', encoding='utf-8'),
                  ensure_ascii=False, indent=2)
    except Exception:
        pass

def call_chat(messages, temperature=0.7, max_retries=2):
    # tools 비활성화 & tool_choice 강제 차단
    kwargs = {
        'model': MODEL_NAME,
        'messages': messages,
        'stream': False,
        'options': {
            'temperature': temperature,
            'tool_choice': 'none'
        },
        'tools': [],  # 툴 목록 비우기(툴 호출 완전 차단)
        'think': 'high'
    }

    last_err = None
    for attempt in range(max_retries + 1):
        try:
            return chat(**kwargs)
        except Exception as e:
            last_err = e
            # 툴콜 파싱 에러일 가능성 -> 안전 모드로 한 번 더 시도
            sleep(0.2)
            # 안전 모드: 온도 낮추고 과한 구조화 시도 줄이기
            kwargs['options']['temperature'] = 0.2
            # 혹시 모를 서버 캐시/세션 이슈를 줄이기 위해 메시지 말미에 공백 추가
            if messages and messages[-1]['role'] == 'user':
                messages[-1]['content'] = messages[-1]['content'] + ' '
    raise last_err

def main():
    messages = load_history()
    print('대화를 시작합니다. 종료하려면 /bye 를 입력하세요.')

    while True:
        user_text = input('You: ').strip()
        if user_text.lower() == '/bye':
            print('대화를 종료합니다.')
            break

        messages.append({'role': 'user', 'content': user_text})

        try:
            response: ChatResponse = call_chat(messages)
        except Exception as e:
            # 툴콜 파싱 에러 안내 및 우회 팁 제공
            print("\n[오류] 모델 응답 처리 중 문제가 발생했습니다.")
            print(str(e))
            print("→ 모델이 'open' 같은 단어를 툴 호출로 오해했을 수 있습니다. "
                  "메시지를 조금 길게 쓰거나 표현을 바꿔 다시 시도해보세요.\n")
            # 실패 턴은 히스토리에 assistant를 추가하지 않음
            continue

        # 생각 출력임
        # try:
        #     total_sec = response.total_duration / 1_000_000_000
        #     print(f"\n총 소요 시간: {total_sec:.3f} 초")
        # except Exception:
        #     pass
        # try:
        #     print(f"평가된 토큰 수: {response.eval_count}개\n")
        # except Exception:
        #     pass
        # 일부 모델은 thinking 미제공
        thinking = getattr(getattr(response, 'message', object()), 'thinking', None)
        # print("생각 과정:" if thinking else "생각 과정: (제공되지 않음)")
        if thinking:
            save_think(thinking)
            # print(thinking)
        print("출력 결과:")
        content = response.message.content if response and response.message else "(빈 응답)"

        if "--func--" in content:
            print(content.split("--func--")[0].strip())
        else:
            print(content)
        # print(content)
        print()

        # 히스토리 저장
        if response and response.message:
            messages.append({'role': 'assistant', 'content': response.message.content})
            save_history(messages)

            # 파일 저장
            with open("command.txt", "w", encoding='utf-8') as f:
                f.write(response.message.content)

            # command_read.py 실행 결과 캡처
            try:
                cmd_output = subprocess.check_output(
                    ["python", "command_read.py"],
                    text=True,
                    encoding="utf-8"
                ).strip()  # 공백 제거

                if cmd_output:  # 출력이 있을 때만 내부적으로 2차 호출
                    # print("[command_read.py output]")
                    # print(cmd_output)

                    messages.append({'role': 'user', 'content': f"*이 메시지는 시스템이 보내는 메시지임. 답변은 유저가 보니 친절히 답해. 유저가 이전에 질문한것에 대해 답변을 해주도록. 또한 여기서는 read_folder와 같이 시스템 답변이 필요한 함수는 작동되지 않음. 나머지 함수들은 작동함. 이미 이전에 실행을 한 흔적이 있다면 굳이 두번 실행할 필요는 없음.\n{cmd_output}"})
                    response: ChatResponse = call_chat(messages)

                    thinking = getattr(getattr(response, 'message', object()), 'thinking', None)
                    # print("생각 과정:" if thinking else "생각 과정: (제공되지 않음)")
                    if thinking:
                        save_think(thinking)
                        # print(thinking)
                    content = response.message.content if response and response.message else "(빈 응답)"

                    if "--func--" in content:
                        print(content.split("--func--")[0].strip())
                    else:
                        print(content)
                    # print(content)

                    # 히스토리 반영
                    if response and response.message:
                        messages.append({'role': 'system', 'content': response.message.content})
                        save_history(messages)
                        with open("command.txt", "w", encoding='utf-8') as f:
                            f.write(response.message.content)
                        try:
                            subprocess.run(["python", "command_read.py"], check=True)
                        except subprocess.CalledProcessError as e:
                            print("[command_read.py 재실행 에러]")
                            print(e)
                # else:
                    # print("[command_read.py output 없음] → 추가 요청 생략")

            except subprocess.CalledProcessError as e:
                print("[command_read.py 실행 에러]")
                print(e.output)


if __name__ == '__main__':
    main()
