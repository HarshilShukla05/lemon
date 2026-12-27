"""The program that waits for calls. It dials out to the call server, so its machine needs no open port."""

import logging

from livekit.agents import AgentServer, JobContext, JobProcess, JobRequest

from ..config import Settings
from ..core import Brain, LemonBrain, Model, StubBrain
from ..speech import language
from .call import Call

AGENT = "lemon"  # the call token asks for this name


def quiet_logs() -> None:
    """Other packages log every sentence and every network step. A call must leave only our own lines."""
    logging.getLogger("lemon").setLevel(logging.INFO)
    logging.getLogger("livekit").addFilter(lambda r: not r.getMessage().startswith("libwebrtc"))
    logging.getLogger("pocket_tts").setLevel(logging.WARNING)


def load(proc: JobProcess) -> None:
    """Runs before a caller comes. Each call has its own process, and one loaded process always waits."""
    quiet_logs()
    settings = Settings.from_env()
    engines = language(settings.language)
    ears, voice = engines.ears(), engines.voice(settings.voice)
    for engine in (ears, voice):
        if hasattr(engine, "warm_up"):
            engine.warm_up()
    proc.userdata.update(settings=settings, ears=ears, voice=voice)


async def brain(settings: Settings) -> Brain:
    """If the model is off, a caller gets fixed sentences. That is better than a call that nobody answers."""
    if settings.brain_url:
        # A home model would think aloud for seconds before it speaks. A call can't wait for that.
        options = {"temperature": 0.4, "chat_template_kwargs": {"enable_thinking": False}}
        model = Model(settings.brain_url, settings.brain_model, settings.brain_key, **options)
        if await model.is_on():
            return LemonBrain(model)
        logging.getLogger("lemon.brain").warning("the model is off, so this call gets fixed sentences")
    return StubBrain()


async def answer(ctx: JobContext) -> None:
    await ctx.connect()
    u = ctx.proc.userdata
    await Call(ctx, u["settings"], await brain(u["settings"]), u["ears"], u["voice"]).run()


def make_server(settings: Settings) -> AgentServer:
    quiet_logs()

    def load_now(server: AgentServer) -> float:
        # Full means full: the call server gives no more calls to this machine.
        return min(len(server.active_jobs) / settings.max_calls, 1.0)

    server = AgentServer(
        setup_fnc=load,
        load_fnc=load_now,
        load_threshold=0.99,
        num_idle_processes=1,
        initialize_process_timeout=60,  # loading the models takes seconds
        job_memory_warn_mb=2500,
        host="127.0.0.1",  # the health page stays on this machine
    )

    async def take(request: JobRequest) -> None:
        # The load above is reported about once a second. This closes the gap for two calls at once.
        if len(server.active_jobs) >= settings.max_calls:
            await request.reject(terminate=False)  # another machine may take it
        else:
            await request.accept(name="Lemon", identity="lemon")

    server.rtc_session(answer, agent_name=AGENT, on_request=take)
    return server
