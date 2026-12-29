from secrets import token_hex
from pathlib import Path

with open(".env", "x") as out:
    for line in Path(".env.example").read_text().splitlines():
        print(line.replace("GENERATE", token_hex(32)), file=out)

from tools.secure_env import extend

extend()
