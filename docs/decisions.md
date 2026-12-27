# Decisions

Format: the choice, who made it, why, and what we rejected. Newest last.

## 2026-12-27, decided by Harshil

- **LiveKit is the framework.** The browser, Lemon and Harshil are all people in one room, so a transfer is one more person who joins.
  Rejected: Pipecat (needs another part to carry the audio), Vapi and Retell (closed).
- **We host everything ourselves.** No bill per minute, and no company hears the calls.
- **The agent is Python.** LiveKit's call server is Go, and we run it as it is. Its agent framework exists only for Python and Node.js.
  The voice model also started to speak in 0.12 s in Python, and in 1.1 s in the converted version that Go could use.
  Rejected: Go (we would write turn-taking and interruptions ourselves), TypeScript.
- **A small server in Mumbai takes the calls, and trinity does the work.** Trinity dials out, so no port opens at home and nobody sees
  the home address. Rejected: only trinity (a power cut ends a call), only the cloud (a bigger server).
- **Lemon does not run on Discomp.** Its GPU jobs and always-on services are designed but not built.
- **English first, every language later.** Each language names its own engines in `LANGUAGES`. The turn model already knows 14 languages,
  Hindi too.
- **The page is `/call/` in the portfolio. The agent is in this repo.** The hero phone comes later, in the portfolio.

- **The ears are Nemotron 0.6B.** 24 sentences with names, in 4 synthetic voices: Moonshine base got 42 of 256 words wrong and 36 of 48
  names right, and lost 2 whole sentences. Nemotron got 11 words wrong and 41 names right, and lost nothing. It costs about 0.2 s more silence.
  Not tested with real Indian voices yet.

## 2026-12-27, chosen while building. Harshil can change each one.

- **Nemotron runs on the CPU, not on the GPU.** On a GPU it needs its full-size files, 2.4 GB. Trinity's GTX 1650 has 4 GB, and the AI model needs
  that room. On the CPU the compact files (0.7 GB) are enough. They read 0.56 s of sound at a time: less work than small steps, and as exact.
- **One call at a time.** With Nemotron, two calls at once on 4 CPU cores made answers slow (1.6 to 2.1 s of silence), and Lemon cut a sentence in two.
  A second caller hears that Lemon is busy, and that is better than two bad calls. `LEMON_MAX_CALLS` changes it on a stronger machine.
- **The ears work only while somebody speaks.** A small detector wakes them, so silence costs almost nothing.
- **Voice: Pocket TTS (MIT code, CC BY 4.0 model).** First sound in 0.06 to 0.12 s on one CPU thread, and it can clone a voice.
- **Turns: LiveKit's small local model.** It hears if a sentence sounds finished. Its licence allows use only with LiveKit Agents.
  The bigger version sends the audio to LiveKit.
- **Lemon waits 0.55 s before it answers.** With 0.3 s it cut in between "My name is Asha" and "and I work at Acme". The words need about
  0.45 s anyway, so this costs about 0.1 s.
- **The code says the first sentence, and the caller can't interrupt it.** So nobody misses that Lemon is an AI.
- **Logs hold times, never words.** Nothing is recorded.
- **Each call has its own process.** A crash ends one call, not all. The price is about 0.6 GB of memory for a waiting process, and up to 1.4 GB in
  a call.

## Open

- **The first AI model.** The stand-in brain takes 0 ms, so a real model adds its whole thinking time to the silence.
- **How trinity protects a call from its CI jobs.** It runs two GitHub runners and Discomp's executor on the same 6 cores.
- **Is trinity fast enough?** Its Ryzen 5 4600H has no VNNI, a CPU feature that speeds up compact models. The test machine has it. `lemon bench`
  on trinity answers this.
