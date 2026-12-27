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

- **The call server is an `e2-micro` in Mumbai, about $11.50 a month.** One test call used 2% of a core and 67 MB of memory. Its address is
  `call.lemon.discomp.cloud`, because every part of Lemon goes under `lemon`.
- **It lives in the Google Cloud project "Lemon", next to the site's meeting booking.** Google allows no more projects on this account, so we
  renamed the booking project. The server has its own network, and its identity can read only its own key.

- **Lemon speaks in Harshil's cloned voice.** It is made from about 20 seconds of his English. On a similarity scale, two of his own recordings
  score 0.73 with each other, the clone scores 0.65, and a stock voice about 0.1. The voice file is in a private bucket, never in Git.
- **Lemon speaks in short, sharp lines, and the greeting is one sentence.** "Harshil's AI assistant" already says that it is an AI. The page says that the voice is a copy of his.
- **The voice reads "Harshil" as "Harshill".** He picked it by ear from three options. The screen still shows "Harshil".

- **The voice is lively.** It gets the most freedom that keeps the words clear (0.9, more melody), speaks 10% faster at the same pitch, and skips
  dead air before a sentence.

## 2026-12-27, chosen while building. Harshil can change each one.

- **Nemotron runs on the CPU, not on the GPU.** On a GPU it needs its full-size files, 2.4 GB. Trinity's GTX 1650 has 4 GB, and the AI model needs
  that room. On the CPU the compact files (0.7 GB) are enough. They read 0.56 s of sound at a time: less work than small steps, and as exact.
- **Trinity is fast enough for one call.** `lemon bench` there: first sound after 166 ms, words ready 229 ms after the pause, 11 of 12 names
  right. Its CPU was quiet. We don't know yet how it does during a CI job.
- **On trinity, Lemon gets nine times the CPU share of a CI job** (`CPUWeight=900`), and only when the CPU is full. We measure a call during a CI job
  before the page goes public.
- **The sound uses one UDP port, 7882, with TCP 7881 as a backup.** One open port is easier to guard than 10,000.
- **Lemon never answers speech with silence.** The first real call ended in 19 silent seconds: the ears noticed a voice but got no words. Now Lemon
  says "Sorry, I didn't catch that. Once more?", then that it speaks only English, and then it stops asking.
- **A second small model hears short words.** Nemotron lost a lone "Bye" every time. Moonshine reads sounds under two seconds in 0.03 s, and the one
  that heard more words wins.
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
- **Networks that allow only port 443.** A strict office can block both sound ports. A relay on port 443 (TURN) would fix it.
