"""The language model that runs at home, on this machine's own GPU. llama.cpp serves it, and only this machine can reach it."""

import os
import shlex
import shutil
import sys

from huggingface_hub import hf_hub_download

REPO, FILE = "unsloth/Qwen3.5-4B-GGUF", "Qwen3.5-4B-Q4_K_M.gguf"
REVISION = "e87f176479d0855a907a41277aca2f8ee7a09523"  # a new upload must not change Lemon by itself
PORT = 8099
FLAGS = [
    *("--host", "127.0.0.1", "--port", str(PORT)),
    *("-ngl", "99"),  # all of it on the GPU: 2.9 GB
    *("-c", "4096"),  # tokens. The instructions take about 700, and five minutes of talk about 2,000.
    *("-np", "1"),  # one call at a time
    *("-t", "2"),  # the CPU belongs to the ears and the voice
    *("--cache-ram", "0"),  # nothing of an old call waits in memory
    "--no-slots",  # no page that shows what people say
    "--jinja",
]


def download() -> str:
    return hf_hub_download(REPO, FILE, revision=REVISION)


def server() -> list[str]:
    """llama.cpp comes as `llama-server`, or in newer builds as one `llama` program."""
    if own := os.environ.get("LEMON_LLAMA"):
        return shlex.split(own)
    if path := shutil.which("llama-server"):
        return [path]
    if path := shutil.which("llama"):
        return [path, "serve-child"]  # `serve` would start a service in the background and return
    sys.exit("Lemon's brain needs llama.cpp: https://github.com/ggml-org/llama.cpp")


def run() -> None:
    command = [*server(), "-m", download(), *FLAGS]
    if key := os.environ.get("LEMON_BRAIN_KEY"):
        os.environ["LLAMA_API_KEY"] = key  # without a key, any web page open on this machine could use the model
    os.execvp(command[0], command)
