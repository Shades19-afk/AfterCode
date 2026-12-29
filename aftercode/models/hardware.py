import importlib
import os
import shutil
import subprocess


def hardware() -> dict:
    result: dict = {"threads": os.cpu_count(), "gpus": []}
    try:
        memory = importlib.import_module("psutil").virtual_memory()
        result.update(
            ram=round(memory.total / 2**20), available=round(memory.available / 2**20)
        )
    except (ImportError, OSError):
        pass
    try:
        tool = shutil.which("nvidia-smi")
        if tool:
            text = subprocess.run(
                [
                    tool,
                    "--query-gpu=name,memory.total,memory.free",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=3,
                check=True,
            ).stdout
            for row in text.splitlines()[:8]:
                name, total, free = row.split(",")
                result["gpus"].append(
                    {"name": name, "total": int(total), "free": int(free)}
                )
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    return result
