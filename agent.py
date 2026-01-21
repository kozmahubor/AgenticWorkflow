import os
import json
import subprocess
import time
from openai import OpenAI
from dotenv import load_dotenv
from colorama import Fore, Style, init

# Init
load_dotenv()
init()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

MODEL = "deepseek/deepseek-chat" # DeepSeek V3 - Olcsó és Zseniális

# --- 1. A SZERSZÁMOK (TOOLS) ---
# Ezek a rendszer "kezei", mint a cikkben a CLI toolok.

def execute_command(command):
    """Futtat egy parancsot a terminálban."""
    print(f"{Fore.YELLOW}Executing: {command}{Style.RESET_ALL}")
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, cwd=os.getcwd())
        output = result.stdout + result.stderr
        return output[:2000] # Levágjuk, ha túl hosszú
    except Exception as e:
        return str(e)

def write_to_file(path, content):
    """Létrehoz vagy felülír egy fájlt."""
    print(f"{Fore.GREEN}Writing file: {path}{Style.RESET_ALL}")
    try:
        # Biztosítjuk, hogy a mappa létezzen
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        return "File written successfully."
    except Exception as e:
        return str(e)

def read_file(path):
    """Beolvas egy fájlt."""
    print(f"{Fore.CYAN}Reading file: {path}{Style.RESET_ALL}")
    try:
        if not os.path.exists(path):
            return "Error: File does not exist."
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return str(e)

def list_files(path="."):
    """Kilistázza a fájlokat (hogy lássa a struktúrát)."""
    try:
        return str(os.listdir(path))
    except Exception as e:
        return str(e)

# A toolok definíciója az AI számára
tools = [
    {
        "type": "function",
        "function": {
            "name": "execute_command",
            "description": "Run a shell command (npm, git, ls, etc).",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "The command to run"}
                },
                "required": ["command"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_to_file",
            "description": "Write code or text to a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path (e.g., src/app.js)"},
                    "content": {"type": "string", "description": "The full content of the file"}
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the content of a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"}
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files in a directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "default": "."}
                },
                "required": []
            }
        }
    }
]

# --- 2. AZ AGY (The Agent Loop) ---

def run_agent(task):
    messages = [
        {"role": "system", "content": "You are a Senior Autonomous Developer. You have tools to execute commands and manage files. Your goal is to complete the user's task. Always start by exploring the directory or checking the requirements. Use 'git' to manage version control if needed."},
        {"role": "user", "content": task}
    ]

    print(f"\n{Fore.MAGENTA}--- STARTING TASK: {task} ---{Style.RESET_ALL}\n")

    while True:
        # 1. Küldés az AI-nak
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )

        response_message = response.choices[0].message
        
        # 2. Ha az AI beszélni akar (nincs tool use), írjuk ki
        if response_message.content:
            print(f"{Fore.BLUE}AI:{Style.RESET_ALL} {response_message.content}")
            messages.append(response_message)

        # 3. Ha az AI tool-t akar használni
        if response_message.tool_calls:
            # Hozzáadjuk az AI kérését a történethez
            messages.append(response_message)

            for tool_call in response_message.tool_calls:
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)
                
                # Futtatás
                function_response = ""
                if function_name == "execute_command":
                    function_response = execute_command(function_args.get("command"))
                elif function_name == "write_to_file":
                    function_response = write_to_file(function_args.get("path"), function_args.get("content"))
                elif function_name == "read_file":
                    function_response = read_file(function_args.get("path"))
                elif function_name == "list_files":
                    function_response = list_files(function_args.get("path", "."))
                
                # Visszajelzés az AI-nak
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": str(function_response)
                })
        else:
            # Ha nincs tool call, akkor végzett (vagy kérdez), kilépünk a körből, 
            # de itt most hagyjuk, hogy interaktív legyen, ha akarod.
            # Jelenleg egy feladat után megáll, ha nem hív toolt.
            break

if __name__ == "__main__":
    # Itt adjuk meg a "Jira Ticketet"
    task_input = input("Add meg a feladatot (vagy nyomj entert a demohoz): ")
    if not task_input:
        task_input = "Hozd létre a 'my-test-project' mappát, lépj bele, inicializálj egy git repót, készíts egy README.md fájlt 'Project Started' tartalommal, és committold."
    
    run_agent(task_input)