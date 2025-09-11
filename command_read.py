import os
import webbrowser
import urllib.parse
filename = 'command.txt'
f = open(filename, 'r')
lines = f.readlines()

# 전역 경로 지정
image_path = ""
target_path = ""

def open_file():
    target_path = lines[i + 1].strip()
    os.system(f'open "{target_path}"')

def change_background():
    image_path = lines[i+1].rstrip()
    script = f'''
    tell application "System Events"
        tell current desktop
            set picture to "{image_path}"
        end tell
    end tell
    '''
    with open("change_background.scpt", "w") as f:
        f.write(script)
    os.system("osascript change_background.scpt")

def read_folder():
    target_path = lines[i+1].strip()
    file = os.listdir(target_path)
    print(f"{target_path}에 있는 파일들: {file}\n")

def read_file():
    target_path = lines[i + 1].strip()
    try:
        with open(target_path, 'r', encoding='utf-8') as f:
            content = f.read()
            print(content)
        return content
    except FileNotFoundError:
        return f"오류: '{target_path}' 파일을 찾을 수 없습니다."
    except Exception as e:
        return f"오류: 파일을 읽는 중 예외가 발생했습니다 - {e}"

def change_brightness():
    # 첫번째 횟수, 두번째 up,down
    info = lines[i+1].rstrip().split(',')
    if info[1] == 'up':
        info[1] = 144
    elif info[1] == 'down':
        info[1] = 145

    script = f'''
tell application "System Events"
    repeat {info[0]} times
        key code {info[1]}
        delay 0.02
    end repeat
end tell
    '''
    with open("change_brightness.scpt", "w") as f:
        f.write(script)
    os.system("osascript change_brightness.scpt")

def change_volume():
    # 숫자
    info = lines[i + 1].rstrip()

    script = f'''set volume output volume {info}'''
    with open("change_volumn.scpt", "w") as f:
        f.write(script)
    os.system("osascript change_volumn.scpt")

def get_volume():
    script = f'''output volume of (get volume settings)'''
    with open("get_volumn.scpt", "w") as f:
        f.write(script)
    os.system("osascript get_volumn.scpt")

def open_web():
    info = lines[i + 1].rstrip().split(',')
    keyword = urllib.parse.quote(info[1])  # 검색어를 URL 인코딩
    if info[0] == "youtube":
        link = f"https://www.youtube.com/results?search_query={keyword}"
    elif info[0] == "naver":
        link = f"https://search.naver.com/search.naver?&query={keyword}"
    elif info[0] == "google":
        link = f"https://www.google.com/search?&q={keyword}"
    elif info[0] == "google_img":
        link = f"https://www.google.com/search?&udm=2&q={keyword}"
    else:
        link = info[0]
    webbrowser.open(link)

def run_command():
    command = lines[i + 1].rstrip()
    os.system(command)

def make_file():
    output_file = lines[i + 1].rstrip()
    inside_block = False

    with open(output_file, "w", encoding="utf-8") as f:
        for line in lines:
            if line.strip() == "__START":
                inside_block = True
                continue
            elif line.strip() == "__FIN":
                inside_block = False
                continue

            if inside_block:
                f.write(line)

def where_am_i():
    print(os.getcwd())

def make_folder():
    # "경로,폴더이름" 형태라고 가정
    base_path, folder_name = lines[i + 1].rstrip().split(",")
    output_folder = os.path.join(base_path.strip(), folder_name.strip())

    # 폴더 생성
    os.makedirs(output_folder, exist_ok=True)

command_map = {
    "open": open_file,
    "change_background": change_background,
    "read_folder": read_folder,
    "read_file": read_file,
    "change_brightness":change_brightness,
    "change_volume":change_volume,
    "get_volume":get_volume,
    "open_web":open_web,
    "run_command":run_command,
    "make_file":make_file,
    "where_am_i":where_am_i,
    "make_folder":make_folder
}

for i, word in enumerate(lines, start=0):  # i는 1부터 시작
    cmd = word.strip()
    if cmd in command_map:
        # print(f"{i}번째 줄 실행: {cmd}")
        command_map[cmd]()
