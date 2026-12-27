# Lemon

Lemon is Harshil Shukla's AI assistant. Its first job is to answer the phone.

A visitor presses the green key on a page, and talks to Lemon in the browser. Everything runs on our own machines with open models: no
audio goes to an AI company.

**Status (2026-12-27):** the voice is live. It greets, listens, answers, can be interrupted and hangs up. The brain is a small
open model that runs at home. It finds a free time with the
caller, and the page books the meeting. Lemon can't connect a caller to Harshil yet.

```
browser  <--WebRTC-->  call server (LiveKit, Go)  <--WebRTC-->  lemon worker (Python)
                                                                  front: VoxLock keeps only the caller's voice
                                                                  ears:  Nemotron, and Moonshine for short words
                                                                  turns: LiveKit's local model
                                                                  brain: Qwen3.5 4B, inside the limits of src/lemon/core
                                                                  voice: Pocket TTS
```

- [docs/design.md](docs/design.md): the whole system and the build plan
- [docs/decisions.md](docs/decisions.md): each choice, and why
- [docs/learn.md](docs/learn.md): the ideas behind it, and answers to the questions that people will ask

## Run it

You need [uv](https://docs.astral.sh/uv/) and a [LiveKit server](https://docs.livekit.io/transport/self-hosting/local/). No GPU.

```bash
uv sync && uv run lemon models
```

```bash
livekit-server --dev
```

```bash
LIVEKIT_URL=ws://127.0.0.1:7880 LIVEKIT_API_KEY=devkey LIVEKIT_API_SECRET=secret uv run lemon worker
```

The page is `/call/` in the portfolio repo.

Lemon then talks in fixed sentences. For the real brain you need a GPU with 4 GB and [llama.cpp](https://github.com/ggml-org/llama.cpp):

```bash
uv run lemon models --brain && uv run lemon brain
```

Then start the worker with `LEMON_BRAIN_URL=http://127.0.0.1:8099/v1/`.

Is your machine fast enough? This says it in about a minute:

```bash
uv run lemon bench
```

| Setting | Default | |
|---|---|---|
| `LEMON_LANGUAGE` | `en` | A key of `LANGUAGES` in `src/lemon/speech/__init__.py` |
| `LEMON_VOICE` | `alba` | A voice of Pocket TTS, or a file made with `lemon clone` |
| `LEMON_BRAIN_URL` | none | A language model with the OpenAI API. Without one, Lemon uses fixed sentences |
| `LEMON_BRAIN_MODEL` | `local` | Its name, if the server has more than one |
| `LEMON_LLAMA` | found by itself | The command that starts llama.cpp's server, for `lemon brain` |
| `LEMON_SITE` | none | The site with `/api/times`. With it, Lemon offers free times, and the page books one |
| `LEMON_MAX_CALLS` | `1` | Calls at the same time on this machine |
| `LEMON_MAX_CALL_SECONDS` | `300` | |
| `LEMON_SILENCE_SECONDS` | `12` | Then Lemon asks "Are you still there?", and the second time it hangs up |

## Use your own voice

Accept the terms of [Pocket TTS](https://huggingface.co/kyutai/pocket-tts) once, sign in with `uv run hf auth login`, and then:

```bash
uv run lemon clone my-voice.wav harshil.safetensors
```

Clone only your own voice. Recordings and voice files stay out of Git.

## Put it live

`deploy/call-server/create.sh` builds the call server in Google Cloud. `deploy/trinity/install.sh` turns a Linux machine at home into the worker.

## Test

```bash
uv run pytest -m "not models and not call"
```

`python evals/calls.py <url> <model>` lets invented callers talk to a brain. `-m models` runs the real speech models. `-m call -s` phones a running server and worker (with `LEMON_MAX_CALLS=2`) and speaks to Lemon.

## Credits

The voice is [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) by Kyutai (model: CC BY 4.0). The ears are
[Nemotron streaming](https://huggingface.co/nvidia/nemotron-speech-streaming-en-0.6b) by NVIDIA (NVIDIA Open Model License) and [Moonshine](https://github.com/moonshine-ai/moonshine) (MIT), in the format of
[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx). [VoxLock](https://github.com/arbazsiddiqui/voxlock) (Apache 2.0) isolates the caller's
voice. The brain is [Qwen3.5](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) by Alibaba (Apache 2.0),
served by [llama.cpp](https://github.com/ggml-org/llama.cpp).
