import os, asyncio, json, subprocess, tempfile

class AmazonQClient:
    """
    Lightweight wrapper to call Amazon Q via CLI/MCP if available.
    Set USE_AMAZON_Q=1 and AMAZON_Q_CMD (default 'amazonq').
    Prompts are sent and JSON response is parsed when possible.
    Gracefully falls back if not available.
    """
    def __init__(self, cmd: str):
        self.cmd = cmd

    @classmethod
    def from_env(cls):
        if os.getenv("USE_AMAZON_Q", "0") not in {"1","true","TRUE"}:
            return None
        cmd = os.getenv("AMAZON_Q_CMD", "amazonq")
        return cls(cmd)

    async def is_available(self) -> bool:
        try:
            proc = await asyncio.create_subprocess_exec(self.cmd, "--help",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await proc.communicate()
            return proc.returncode == 0
        except Exception:
            return False

    async def ask_json(self, prompt: str):
        """
        Calls: amazonq prompt "<prompt>"
        Expects JSON in stdout; attempts to parse.
        """
        try:
            proc = await asyncio.create_subprocess_exec(
                self.cmd, "prompt", prompt,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            out, err = await proc.communicate()
            if proc.returncode != 0:
                raise RuntimeError(err.decode() or "amazonq CLI error")
            text = out.decode().strip()
            # Try to extract JSON
            start = text.find("[")
            if start == -1:
                start = text.find("{")
            if start != -1:
                candidate = text[start:]
                return json.loads(candidate)
            # fallback: wrap into list if plain lines
            lines = [l for l in text.splitlines() if l.strip()]
            return lines
        except Exception as e:
            raise
