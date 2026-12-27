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

## 2026-12-27, chosen while building. Harshil can change each one.

- **Ears: Moonshine base (MIT for English).** A sentence takes about 0.1 s on two CPU threads. See "Open" for its weak side.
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

- **Better ears.** We made 24 sentences with names, in 4 synthetic voices, and let two models listen. Moonshine base: 42 of 256 words
  wrong, 36 of 48 names right, and 2 whole sentences lost. Nemotron 0.6B: 12 words wrong, 43 names right, nothing lost. Nemotron needs two CPU
  threads all the time for one call, or the GPU. We have no test with real Indian voices yet.
- **The first AI model.** The stand-in brain takes 0 ms, so a real model adds its whole thinking time to the silence.
- **How trinity protects a call from its CI jobs.**
