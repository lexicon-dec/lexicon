import ast
import contextlib
import datetime
import io
import operator
import os
import platform
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser

try:
    import winsound
except ImportError:
    winsound = None

os.system("")

CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
PURPLE = "\033[95m"
GRAY = "\033[90m"
BOLD = "\033[1m"
RESET = "\033[0m"
PINK_BTN = "\033[48;2;255;89;249m\033[97m\033[1m"

Throne_URL = "https://throne.com/lexicon_dec"
SOCIALS_URL = "https://guns.lol/lexicon.dec"

variables = {}

_TEST_MODE = False


HELP_REFERENCE = f"""
{PURPLE}{BOLD}LEXICON v1.0 - COMMAND REFERENCE{RESET}

{BOLD}MAIN PROMPT{RESET}
  {YELLOW}exit, quit{RESET}                 Exit Lexicon.
  {YELLOW}help{RESET}                       Show this reference.
  {YELLOW}help <topic>{RESET}               Show help for a topic or command.
  {YELLOW}throne, socials{RESET}            Open the corresponding website.

{BOLD}VARIABLES, OUTPUT, AND LOGIC{RESET}
  {YELLOW}print <expression>{RESET}         Print a value, variable, or expression.
  {YELLOW}create variable "X" = value{RESET} Initialize a new variable.
  {YELLOW}add text "Prompt" to "X"{RESET}   Ask for input and save it in X.
  {YELLOW}add <value> to "X"{RESET}         Add a value to a variable.
  {YELLOW}remove <value> from "X"{RESET}    Subtract a value from a variable.
  {YELLOW}repeat "<command>" N times{RESET} Repeat a command N times.
  {YELLOW}if <condition> then <command>{RESET} Run a command conditionally.
  {YELLOW}wait <seconds>{RESET}             Pause execution for N seconds.
  {YELLOW}random <low>-<high>{RESET}        Generate a random integer range.
  {YELLOW}random <low> to <high>{RESET}     Generate a random integer range.

{BOLD}FOLDERS AND FILES{RESET}
  {YELLOW}show folder{RESET}                Display current working directory.
  {YELLOW}go to "folder"{RESET}             Change the working directory.
  {YELLOW}files{RESET}                      List files in the current directory.
  {YELLOW}new folder "folder"{RESET}        Create a new folder.
  {YELLOW}delete folder "folder"{RESET}     Delete a folder recursively.
  {YELLOW}new file "file.txt"{RESET}        Create an empty file.
  {YELLOW}write "text" to "file.txt"{RESET} Write text contents to a file.
  {YELLOW}file "file.txt"{RESET}            Read and display file contents.
  {YELLOW}copy file "src" to "dst"{RESET}   Copy a file to a new destination.
  {YELLOW}move file "src" to "dst"{RESET}   Move or rename a file.
  {YELLOW}remove "file.txt"{RESET}          Delete a file.

{BOLD}SYSTEM AND WEB{RESET}
  {YELLOW}time{RESET}                       Show the current date and time.
  {YELLOW}pc/{RESET}                        Show system platform info.
  {YELLOW}pc/events{RESET}                  Open Windows Event Viewer.
  {YELLOW}play beep{RESET}                  Play a system audio beep.
  {YELLOW}say "text"{RESET}                 Print text to the console.
  {YELLOW}ip{RESET}                         Display IP configuration.
  {YELLOW}wi-fi{RESET}                      Show Wi-Fi interface status.
  {YELLOW}lock{RESET}                       Lock the workstation (Windows).
  {YELLOW}purge{RESET}                      Clear screen and refresh banner.
  {YELLOW}w/<target>{RESET}                 Open an app, file, or website.
  {YELLOW}w/ping/<host>{RESET}              Ping a target network host.
  {YELLOW}cmd <command>{RESET}              Run a native shell command.
  {YELLOW}test{RESET}                       Run the safe self-test with a spinner.
  {YELLOW}test all{RESET}                   Run the safe test with optional steps.
  {GREEN}troll                      :){RESET}

Expressions support numbers, quoted text, variables, arithmetic,
comparisons, and the Boolean operators "and" and "or".
""".strip()


HELP_SECTIONS = {
    "variables": ("VARIABLES, OUTPUT, AND LOGIC",),
    "folders": ("FOLDERS AND FILES",),
    "files": ("FOLDERS AND FILES",),
    "system": ("SYSTEM AND WEB",),
}


def make_link(url, label):
    return f"\033]8;;{url}\033\\{PINK_BTN}{label}{RESET}\033]8;;\033\\"


def print_banner():
    banner = f"""{PURPLE}{BOLD}
  _     _______  _____ ____ ___  _   _
 | |   | ____\\ \\/ /_ _/ ___/ _ \\| \\ | |
 | |   |  _|  \\  / | | |  | | | |  \\| |
 | |___| |___ /  \\ | | |__| |_| | |\\  |
 |_____|_____/_/\\_\\___\\____\\___/|_| \\_|
    {RESET}{GRAY}v1.0 • Custom English Shell • Type 'help' or 'exit'{RESET}
"""
    print(banner)
    print(
        f"  {make_link(Throne_URL, '  🎁 Support me on Throne ©  ')}   "
        f"{make_link(SOCIALS_URL, '  ❖ Socials  ')}\n"
    )


def show_error(line_num, title, hint=""):
    print(f"{RED}{BOLD}[ERROR]{RESET}{RED}: {title}{RESET}")


def show_ok(message):
    print(f"{GREEN} {message}{RESET}")


def clean_name(token):
    token = token.strip()
    if len(token) >= 2 and token[0] == token[-1] == '"':
        token = ast.literal_eval(token)

    if not isinstance(token, str) or not token.strip():
        raise ValueError("Variable name cannot be empty.")
    if not re.fullmatch(r"[A-Za-z_]\w*", token):
        raise ValueError(f"Invalid variable name '{token}'.")
    return token


def split_outside_quotes(text, keyword):
    keyword = keyword.lower()
    quoted = False
    escaped = False
    i = 0

    while i < len(text):
        char = text[i]

        if char == '"' and not escaped:
            quoted = not quoted

        if not quoted and text[i:i + len(keyword)].lower() == keyword:
            before_ok = i > 0 and text[i - 1].isspace()
            end = i + len(keyword)
            after_ok = end < len(text) and text[end].isspace()
            if before_ok and after_ok:
                return text[:i].strip(), text[end:].strip()

        if char == "\\" and not escaped:
            escaped = True
        else:
            escaped = False

        i += 1

    return None


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
}
_COMPARE_OPERATORS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def safe_eval(expression):
    expression = expression.strip()
    if not expression or len(expression) > 10_000:
        raise ValueError("Invalid or excessively long expression.")

    tree = ast.parse(expression, mode="eval")
    allowed_nodes = (
        ast.Expression, ast.Constant, ast.Name, ast.Load, ast.BinOp,
        ast.UnaryOp, ast.Compare, ast.BoolOp, ast.And, ast.Or,
        *tuple(_BINARY_OPERATORS),
        *tuple(_UNARY_OPERATORS),
        *tuple(_COMPARE_OPERATORS),
    )

    for node in ast.walk(tree):
        if not isinstance(node, allowed_nodes):
            raise ValueError("Unsupported expression.")

        if isinstance(node, ast.Name) and node.id not in variables:
            raise ValueError(f"Unknown variable '{node.id}'.")

        if isinstance(node, ast.Constant) and not isinstance(
            node.value, (int, float, str, bool, type(None))
        ):
            raise ValueError("Unsupported value in expression.")

        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            if isinstance(node.right, ast.Constant):
                exponent = node.right.value
                if not isinstance(exponent, (int, float)) or abs(exponent) > 1000:
                    raise ValueError("Exponent is too large.")

    return eval(compile(tree, "<lexicon>", "eval"), {"__builtins__": {}}, variables)


def get_value(token):
    token = token.strip()

    if len(token) >= 2 and token[0] == token[-1] == '"':
        return ast.literal_eval(token)

    try:
        return safe_eval(token)
    except (SyntaxError, ValueError):
        if re.fullmatch(r"[A-Za-z_]\w*", token) and token not in variables:
            return token
        if re.fullmatch(r"[A-Za-z0-9_./\\:@+-]+", token):
            return token
        raise


def open_target(target):
    target = target.strip()
    if target.startswith(("http://", "https://")):
        webbrowser.open(target)
    elif os.name == "nt":
        os.startfile(target)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


def run_command(command):
    if _TEST_MODE:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            if result.stdout:
                print(result.stdout, end="")
            if result.stderr:
                print(result.stderr, end="", file=sys.stderr)
        return result.returncode

    return subprocess.call(command, shell=True)


def show_help(topic=""):
    topic = topic.strip().lower()

    if not topic:
        print(HELP_REFERENCE)
        return True

    if topic in HELP_SECTIONS:
        print(HELP_REFERENCE)
        return True

    matches = [
        line.strip()
        for line in HELP_REFERENCE.splitlines()
        if line.strip().lower().startswith(topic)
    ]
    if matches:
        for item in matches:
            print(f"  {CYAN}{item}{RESET}")
        return True

    print(f"{YELLOW}No help entry for '{topic}'. Type 'help' for the full reference.{RESET}")
    return False

def run_self_test(include_disruptive=False, line_num=1):
    global _TEST_MODE

    print(f"\n{PURPLE}{BOLD}Running Lexicon self-test...{RESET}")

    spinner_stop = threading.Event()
    output_stream = sys.stdout

    def spin():
        frames = "|/-\\"
        index = 0
        while not spinner_stop.is_set():
            output_stream.write(
                f"\r{CYAN}Testing {frames[index % len(frames)]}{RESET}"
            )
            output_stream.flush()
            index += 1
            spinner_stop.wait(0.1)

    spinner = threading.Thread(target=spin, daemon=True)
    spinner.start()

    original_directory = os.getcwd()
    saved_variables = dict(variables)
    original_test_mode = _TEST_MODE
    failures = []
    captured = io.StringIO()

    test_steps = [
        'create variable "_lex_test" = 10',
        'add 5 to "_lex_test"',
        'remove 3 from "_lex_test"',
        'repeat "add 1 to _lex_test" 3 times',
        'if _lex_test == 15 then print "Condition check passed"',
        "wait 0.01",
        "random 1-10",
        "time",
        "show folder",
        'new folder "test_folder"',
        'go to "test_folder"',
        "files",
        'new file "_demo.txt"',
        'write "Lexicon OK" to "_demo.txt"',
        'file "_demo.txt"',
        'copy file "_demo.txt" to "_copy.txt"',
        'move file "_copy.txt" to "_moved.txt"',
        'remove "_demo.txt"',
        'remove "_moved.txt"',
        'go to ".."',
        "pc/",
        'say "Lexicon self-test complete"',
        "play beep",
        'CMD "echo CMD passthrough OK"',
    ]

    try:
        _TEST_MODE = True

        with tempfile.TemporaryDirectory(prefix="lexicon_test_") as test_dir:
            try:
                os.chdir(test_dir)

                for step in test_steps:
                    captured.seek(0)
                    captured.truncate(0)

                    with (
                        contextlib.redirect_stdout(captured),
                        contextlib.redirect_stderr(captured),
                    ):
                        result = run_line(step, line_num)

                    if not result:
                        details = captured.getvalue().strip()
                        failures.append(
                            (step, details or "Command returned failure.")
                        )

                if variables.get("_lex_test") != 15:
                    failures.append(
                        (
                            "self-test variable check",
                            "Expected _lex_test to equal 15.",
                        )
                    )

                random_value = variables.get("random")
                if not isinstance(random_value, int) or not 1 <= random_value <= 10:
                    failures.append(
                        (
                            "self-test random check",
                            "Expected random to be between 1 and 10.",
                        )
                    )
            finally:
                os.chdir(original_directory)

    except Exception as error:
        failures.append(("self-test setup", str(error)))
    finally:
        try:
            os.chdir(original_directory)
        except OSError:
            pass

        variables.clear()
        variables.update(saved_variables)
        _TEST_MODE = original_test_mode

        spinner_stop.set()
        spinner.join()

        output_stream.write("\r" + (" " * 40) + "\r")
        output_stream.flush()
        captured.close()

    if include_disruptive:
        disruptive_steps = [
            'add text "Enter test word: " to "_lex_input"',
            "print _lex_input",
            "w/notepad",
            "wi-fi",
            "throne",
            "socials",
            "purge",
            "lock",
        ]

        print(f"{GRAY}Optional disruptive tests follow. Answer y or n.{RESET}")
        for step in disruptive_steps:
            try:
                answer = input(f"Run '{step}'? (y/n): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                answer = "n"

            if answer == "y":
                if not run_line(step, line_num):
                    failures.append((step, "Optional command failed."))

        variables.pop("_lex_input", None)
    else:
        print(
            f"{GRAY}Optional/disruptive tests were skipped. "
            f"Run 'test all' to review them.{RESET}"
        )

    if failures:
        print(f"{RED}{BOLD}Test had errors:{RESET}")
        for step, details in failures:
            print(f"{RED}  Command: {step}{RESET}")
            print(f"{RED}  Error: {details}{RESET}")
        return False

    show_ok("Test completed successfully, no errors found.")
    return True
    
def run_line(line, line_num=1):
    line = line.strip()
    if not line or line.startswith("#"):
        return True

    lower_line = line.lower()

    try:
        if lower_line in ("exit", "quit"):
            return False

        if lower_line == "help":
            return show_help()
        if lower_line.startswith("help "):
            return show_help(line[5:])

        if lower_line == "throne":
            show_ok(f"Opening {Throne_URL}")
            open_target(Throne_URL)
            return True
        if lower_line == "socials":
            show_ok(f"Opening {SOCIALS_URL}")
            open_target(SOCIALS_URL)
            return True

        if lower_line == "troll":
            # Dynamically use the directory where lexicon.py is stored
            folder_path = os.path.dirname(os.path.abspath(__file__))
            target_file = None

            if os.path.isdir(folder_path):
                for filename in os.listdir(folder_path):
                    name, ext = os.path.splitext(filename)
                    if name.lower() == "google" and ext.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"):
                        target_file = os.path.join(folder_path, filename)
                        break

            if not target_file:
                raise FileNotFoundError("Could not find an image named 'google' in the Lexicon folder.")

            show_ok(":)")
            open_target(target_file)
            return True

        if lower_line.startswith("print "):
            print(f"{PURPLE}{safe_eval(line[6:])}{RESET}")
            return True

        if lower_line.startswith("create variable "):
            rest = line[len("create variable "):].strip()
            if "=" in rest:
                name_part, value_part = rest.split("=", 1)
                name = clean_name(name_part)
                value = get_value(value_part)
            else:
                name = clean_name(rest)
                value = 0
            variables[name] = value
            show_ok(f"Variable '{name}' ready.")
            return True

        if lower_line.startswith("add text "):
            parts = split_outside_quotes(line[len("add text "):], "to")
            if not parts:
                raise ValueError('Use: add text "Prompt" to "variable"')
            prompt_part, name_part = parts
            name = clean_name(name_part)
            answer = input(str(get_value(prompt_part)))
            try:
                value = int(answer)
            except ValueError:
                try:
                    value = float(answer)
                except ValueError:
                    value = answer
            variables[name] = value
            return True

        if lower_line.startswith("add "):
            parts = split_outside_quotes(line[4:], "to")
            if parts:
                value_part, name_part = parts
                name = clean_name(name_part)
                value = get_value(value_part)
                variables[name] = variables.get(name, 0) + value
                return True

        if lower_line.startswith("remove "):
            parts = split_outside_quotes(line[len("remove "):], "from")
            if parts:
                value_part, name_part = parts
                name = clean_name(name_part)
                if name not in variables:
                    raise ValueError(f"Variable '{name}' does not exist.")
                variables[name] -= get_value(value_part)
                return True

        match = re.fullmatch(r'repeat\s+(.+)\s+(\d+)\s+times', line, re.IGNORECASE)
        if match:
            command_text = get_value(match.group(1))
            repetitions = int(match.group(2))
            if not isinstance(command_text, str):
                raise ValueError("The repeated command must be quoted text.")
            if repetitions > 10_000:
                raise ValueError("Repeat count is too large.")
            result = True
            for _ in range(repetitions):
                if not run_line(command_text, line_num):
                    result = False
            return result

        match = re.fullmatch(r"if\s+(.+?)\s+then\s+(.+)", line, re.IGNORECASE)
        if match:
            if safe_eval(match.group(1)):
                return run_line(match.group(2), line_num)
            return True

        match = re.fullmatch(r"wait\s+(.+)", line, re.IGNORECASE)
        if match:
            seconds = float(get_value(match.group(1)))
            if not 0 <= seconds <= 86_400:
                raise ValueError("Wait duration must be between 0 and 86400 seconds.")
            time.sleep(seconds)
            return True

        match = re.fullmatch(
            r"random\s+(-?\d+)\s*(?:-|to)\s*(-?\d+)", line, re.IGNORECASE
        )
        if match:
            low, high = int(match.group(1)), int(match.group(2))
            if low > high:
                raise ValueError("The first random number must be less than or equal to the second.")
            variables["random"] = random.randint(low, high)
            print(variables["random"])
            return True

        if lower_line == "show folder":
            print(f"{PURPLE}{os.getcwd()}{RESET}")
            return True

        if lower_line.startswith("go to "):
            folder = str(get_value(line[len("go to "):]))
            os.chdir(folder)
            show_ok(f"Moved to {os.getcwd()}")
            return True

        if lower_line == "files":
            for entry in sorted(os.listdir(".")):
                print(entry)
            return True

        if lower_line.startswith("new folder "):
            folder = str(get_value(line[len("new folder "):]))
            os.makedirs(folder, exist_ok=True)
            show_ok(f"Created folder '{folder}'")
            return True

        if lower_line.startswith("delete folder "):
            folder = str(get_value(line[len("delete folder "):]))
            shutil.rmtree(folder)
            show_ok(f"Deleted folder '{folder}'")
            return True

        if lower_line.startswith("new file "):
            path = str(get_value(line[len("new file "):]))
            with open(path, "a", encoding="utf-8"):
                pass
            show_ok(f"Created file '{path}'")
            return True

        if lower_line.startswith("write "):
            parts = split_outside_quotes(line[len("write "):], "to")
            if not parts:
                raise ValueError('Use: write "text" to "file"')
            text_part, path_part = parts
            with open(str(get_value(path_part)), "w", encoding="utf-8") as file:
                file.write(str(get_value(text_part)))
            show_ok("Saved text to file.")
            return True

        if lower_line.startswith("file "):
            path = str(get_value(line[len("file "):]))
            with open(path, "r", encoding="utf-8") as file:
                print(file.read())
            return True

        if lower_line.startswith("copy file "):
            parts = split_outside_quotes(line[len("copy file "):], "to")
            if not parts:
                raise ValueError('Use: copy file "source" to "destination"')
            source, destination = parts
            shutil.copy(str(get_value(source)), str(get_value(destination)))
            show_ok("File copied.")
            return True

        if lower_line.startswith("move file "):
            parts = split_outside_quotes(line[len("move file "):], "to")
            if not parts:
                raise ValueError('Use: move file "source" to "destination"')
            source, destination = parts
            shutil.move(str(get_value(source)), str(get_value(destination)))
            show_ok("File moved.")
            return True

        if lower_line.startswith("remove "):
            path = str(get_value(line[len("remove "):]))
            os.remove(path)
            show_ok(f"Deleted file '{path}'")
            return True

        if lower_line == "time":
            print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            return True

        if lower_line == "pc/":
            print(f"Operating system: {platform.platform()}")
            print(f"Machine: {platform.machine()}")
            print(f"Processor: {platform.processor() or 'Unknown'}")
            return True

        if lower_line == "pc/events":
            if os.name != "nt":
                raise ValueError("Event Viewer is only available on Windows.")
            open_target("eventvwr.msc")
            show_ok("Opened Windows Event Viewer.")
            return True

        if lower_line == "play beep":
            if winsound is not None:
                winsound.MessageBeep()
            else:
                print("\a", end="", flush=True)
            return True

        if lower_line.startswith("say "):
            print(get_value(line[4:]))
            return True

        if lower_line == "ip":
            run_command("ipconfig" if os.name == "nt" else "ip address")
            return True

        if lower_line == "wi-fi":
            if os.name != "nt":
                raise ValueError("The 'wi-fi' command is only implemented for Windows.")
            run_command("netsh wlan show interfaces")
            return True

        if lower_line == "lock":
            if os.name != "nt":
                raise ValueError("The 'lock' command is only implemented for Windows.")
            import ctypes
            ctypes.windll.user32.LockWorkStation()
            return True

        if lower_line == "purge":
            os.system("cls" if os.name == "nt" else "clear")
            print_banner()
            return True

        if lower_line.startswith("w/ping/"):
            host = line[len("w/ping/"):].strip()
            if not host or re.search(r"[^A-Za-z0-9._:-]", host):
                raise ValueError("Invalid ping host.")
            subprocess.run(["ping", host], check=False)
            return True

        if lower_line.startswith("w/"):
            target = line[2:].strip()
            if not target:
                raise ValueError("Provide an app, file, or website after 'w/'.")
            apps = {"notepad", "calc", "mspaint", "explorer", "cmd", "control", "taskmgr"}
            if target.lower() not in apps and not target.startswith(("http://", "https://")):
                target = "https://" + target + ".com" if "." not in target else "https://" + target
            show_ok(f"Launching {target}")
            open_target(target)
            return True

        if lower_line.startswith("cmd "):
            command = get_value(line[4:])
            return run_command(str(command)) == 0

        if lower_line in ("test", "test all"):
            return run_self_test(
                include_disruptive=(lower_line == "test all"),
                line_num=line_num,
            )

        show_error(
            line_num,
            f"I don't recognize '{line}'",
            "Type 'help' to see the available commands.",
        )
        return False

    except FileNotFoundError:
        show_error(
            line_num,
            "That file or folder could not be found.",
            "Check the spelling or run 'files' to see the current folder contents.",
        )
    except PermissionError:
        show_error(line_num, "Permission denied.")
    except (TypeError, ArithmeticError) as error:
        show_error(line_num, str(error) or "Invalid operation.")
    except (ValueError, SyntaxError) as error:
        show_error(line_num, str(error))
    except Exception as error:
        show_error(line_num, str(error))

    return False


def main():
    if len(sys.argv) == 1:
        os.system("cls" if os.name == "nt" else "clear")
        print_banner()

        while True:
            try:
                current_dir = os.path.basename(os.getcwd()) or os.getcwd()
                prompt = (
                    f"{GRAY}{BOLD}Lexicon{RESET} "
                    f"{GRAY}({current_dir}){RESET}"
                    f"{PURPLE}{BOLD} > {RESET}"
                )
                command = input(prompt)

                if command.strip().lower() in ("exit", "quit"):
                    print(f"{GRAY}Goodbye!{RESET}")
                    break

                run_line(command)
            except (KeyboardInterrupt, EOFError):
                print(f"\n{GRAY}Goodbye!{RESET}")
                break

    elif len(sys.argv) == 2 and sys.argv[1].lower().endswith(".lex"):
        filename = sys.argv[1]
        try:
            with open(filename, "r", encoding="utf-8") as script:
                for line_num, line in enumerate(script, 1):
                    run_line(line, line_num)
        except FileNotFoundError:
            show_error(0, f"Script file '{filename}' was not found.")
    else:
        run_line(" ".join(sys.argv[1:]))


if __name__ == "__main__":
    main()