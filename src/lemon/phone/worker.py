"""The program that waits for calls. It dials out to the call server, so its machine needs no open port."""

import asyncio
import logging

from livekit.agents import AgentServer, JobContext, JobProcess, JobRequest
from voxlock.livekit import preload as isolate

from ..config import Settings
from ..core import Brain, LemonBrain, Model, StubBrain
from ..speech import language
from .call import Call

AGENT = "lemon"  # the call token asks for this name
FREE_LINE_WITHIN = 5  # seconds. The page gives up after 10, and the call server asks a machine for 10 at most.


def quiet_logs() -> None:
    """Other packages log every sentence and every network step. A call must leave only our own lines."""
    logging.getLogger("lemon").setLevel(logging.INFO)
    logging.getLogger("livekit").addFilter(lambda r: not r.getMessage().startswith("libwebrtc"))
    logging.getLogger("pocket_tts").setLevel(logging.WARNING)
    logging.getLogger("voxlock").setLevel(logging.INFO)  # it says when the CPU is too slow for it


def load(proc: JobProcess) -> None:
    """Runs before a caller comes. Each call has its own process, and one loaded process always waits."""
    quiet_logs()
    settings = Settings.from_env()
    engines = language(settings.language)
    ears, voice = engines.ears(), engines.voice(settings.voice)
    for engine in (ears, voice):
        if hasattr(engine, "warm_up"):
            engine.warm_up()
    isolate()  # the voice filter, so the first call does not load it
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
    call = Call(ctx, u["settings"], await brain(u["settings"]), u["ears"], u["voice"])
    over = asyncio.Event()
    ctx.room.on("disconnected", lambda *_: over.set())
    ctx.room.on("participant_disconnected", lambda *_: call.caller_left())
    talk, end = asyncio.create_task(call.run()), asyncio.create_task(over.wait())
    await asyncio.wait({talk, end}, return_when=asyncio.FIRST_COMPLETED)
    end.cancel()
    if talk.done():
        talk.result()  # an error must show up in the log
    else:
        talk.cancel()  # the caller left during the greeting. Without this, the line stays busy for 15 more seconds.


def make_server(settings: Settings) -> AgentServer:
    quiet_logs()

    def load_now(server: AgentServer) -> float:
        # Never quite full. The call server skips a full machine at once, and then nobody waits for the free line below.
        return min(len(server.active_jobs) / settings.max_calls, 1.0) * 0.9

    server = AgentServer(
        setup_fnc=load,
        load_fnc=load_now,
        load_threshold=0.99,
        num_idle_processes=2,  # one for this call, and one for somebody who calls right after it
        initialize_process_timeout=60,  # loading the models takes seconds
        job_memory_warn_mb=2500,
        host="127.0.0.1",  # the health page stays on this machine
    )

    waiting = 0  # calls that we said yes to, and that are not in the list of active ones yet

    async def take(request: JobRequest) -> None:
        nonlocal waiting
        # Somebody who hangs up and calls again at once finds the old call still closing. So wait a little for a free line.
        for _ in range(int(FREE_LINE_WITHIN / 0.1)):
            if len(server.active_jobs) + waiting < settings.max_calls:
                waiting += 1
                # Loading takes most of the CPU for some seconds. LiveKit would start it now, when the call needs the CPU.
                # The load above makes it wait until the call is over, but only from its next look, half a second later.
                server._proc_pool.set_target_idle_processes(1)
                try:
                    await request.accept(name="Lemon", identity="lemon")
                finally:
                    waiting -= 1
                return
            await asyncio.sleep(0.1)
        await request.reject(terminate=False)  # another machine may take it

    server.rtc_session(answer, agent_name=AGENT, on_request=take)
    return server
