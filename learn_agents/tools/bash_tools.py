import os
import subprocess

def run_bash(command: str) -> str:
    dangerous = ["rm", "sudo", "shutdown", "reboot"]

    if any (d in command for d in dangerous):
        return "dangerous operation"
    try:
        res = subprocess.run(
            command,
            shell=True,
            cwd=os.getcwd(),
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120
        )
        stdout = res.stdout if res.stdout else ""
        stderr = res.stderr if res.stderr else ""
        out = (stdout + stderr).strip()
        return out[:500] if out else "no output"
    except subprocess.TimeoutExpired:
        raise "调用工具超时，已用120s"

