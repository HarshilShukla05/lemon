"""The `lemon` command."""

import argparse
import sys

from .config import Settings


def models(brain: bool) -> None:
    """Downloads every model, so that the first call doesn't wait for it."""
    from .speech import language

    if brain:
        from .home_model import download

        download()

    from voxlock import download as voice_filter

    voice_filter()
    s = Settings.from_env()
    engines = language(s.language)
    engines.ears()
    engines.voice(s.voice)
    print(f"Ready: '{s.language}' with the voice '{s.voice}'.")


def worker() -> None:
    from livekit.agents import cli

    from .phone.worker import make_server

    server = make_server(Settings.from_env())
    sys.argv = ["lemon", "start"]
    cli.run_app(server)


def clone(recording: str, out: str) -> None:
    """Turns a recording into a voice file. The recording is not needed after that."""
    from pocket_tts import TTSModel
    from pocket_tts.models.model_state import export_model_state

    if not out.endswith(".safetensors"):
        sys.exit("The voice file must end in .safetensors")
    model = TTSModel.load_model(language="english")
    if not model.has_voice_cloning:
        sys.exit(
            "Voice cloning needs a free step first: accept the terms on https://huggingface.co/kyutai/pocket-tts "
            "and sign in with `hf auth login`."
        )
    export_model_state(model.get_state_for_audio_prompt(recording), out)
    print(f"Saved. Use it with LEMON_VOICE={out}")


def main() -> None:
    p = argparse.ArgumentParser(prog="lemon", description="Lemon, an AI assistant that answers the phone.")
    sub = p.add_subparsers(dest="command", required=True)
    m = sub.add_parser("models", help="download the speech models")
    m.add_argument("--brain", action="store_true", help="and the language model, 2.7 GB")
    sub.add_parser("worker", help="wait for calls and answer them")
    sub.add_parser("brain", help="run the language model on this machine's GPU")
    sub.add_parser("bench", help="measure if this machine is fast enough")
    c = sub.add_parser("clone", help="make a voice from a recording of your own voice")
    c.add_argument("recording")
    c.add_argument("out")
    a = p.parse_args()
    if a.command == "clone":
        clone(a.recording, a.out)
    elif a.command == "bench":
        from .bench import run

        run()
    elif a.command == "brain":
        from .home_model import run as run_brain

        run_brain()
    elif a.command == "models":
        models(a.brain)
    else:
        worker()


if __name__ == "__main__":
    main()
