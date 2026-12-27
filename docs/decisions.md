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

- **The first brain is Qwen3.5 4B on trinity's GPU.** It got the same 22 written lines as the others. On the GTX 1650 its first sentence is ready
  after 0.8 s, it costs nothing, and no company reads what callers say. Rejected: Bonsai 9B (1.0 s, asked for things that it had just heard),
  Qwen3.5 2B ("I am Harshil Shukla!"). Gemini 3.5 Flash-Lite gave the best answers in 0.5 to 0.7 s, and it is the backup: it speaks the same API.
- **Clerk and Clipper gave up trinity's GPU for it.** Clerk has a second node in Google Cloud.

- **VoxLock isolates the caller's voice before Lemon listens.** Harshil's calls showed that breath stopped Lemon. LiveKit has two smart parts for
  this, and both run only in its paid cloud. VoxLock is open and runs on trinity's CPU. On 7 real recordings of Krisp's public test set, the other
  person went from 203 words to 0, and the caller kept 227 of 228. It costs about 0.12 s and most of one CPU core.
  Rejected: LiveKit Cloud, and a voice check of our own (it took the caller for somebody else after one short sentence).
- **Only words stop Lemon.** "Yeah", "okay" and "mhm" are no wish to speak. The price: a real interruption takes 1.4 s instead of 0.8 s.
- **Lemon will ring Harshil through ntfy on our own server.** It can ring until he reacts, with "Accept" and "Decline". Rejected: a website
  notification (one short sound), Telegram (names go through another company). Not built yet.
- **Who may ring him:** jobs, a CTO and HR at any time. Everybody else needs a name and a reason too. He sees both, and if he declines, Lemon offers a
  meeting.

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
- **A hang-up frees the line in about 2 seconds.** LiveKit kept playing Lemon's last sentences to nobody, and somebody who called again at once got no
  answer. Now Lemon stops when the caller leaves, and a new call waits up to 5 seconds for the line.
- **Two loaded processes wait, not one.** One takes the call, and the other is there for the next caller. The next one loads after the call, because
  loading would take the CPU from the voice. The price is more memory.
- **The page books, not Lemon.** The caller chooses a time by voice and types the email on the call page, because a wrong letter sends the invite to a
  stranger. The page uses the site's own `/api/book`, so trinity needs no key for the calendar and never sees the email. Decided by Harshil.
- **Plain code finds the time.** The model never sees the calendar, so it can't invent a free slot. Code reads "five" or "Tuesday evening" and offers
  at most three times, in the time zone of the caller's browser.
- **The ears get a list of names.** They wrote "Harshil" in about ten ways, and Lemon then didn't know who the caller wanted.
- **One call at a time.** With Nemotron, two calls at once on 4 CPU cores made answers slow (1.6 to 2.1 s of silence), and Lemon cut a sentence in two.
  A second caller hears that Lemon is busy, and that is better than two bad calls. `LEMON_MAX_CALLS` changes it on a stronger machine.
- **The ears work only while somebody speaks.** A small detector wakes them, so silence costs almost nothing.
- **Voice: Pocket TTS (MIT code, CC BY 4.0 model).** First sound in 0.06 to 0.12 s on one CPU thread, and it can clone a voice.
- **Turns: LiveKit's small local model.** It hears if a sentence sounds finished. Its licence allows use only with LiveKit Agents.
  The bigger version sends the audio to LiveKit.
- **Lemon waits 0.55 s before it answers, and 1.8 s at most.** With 0.3 s it cut in between "My name is Asha" and "and I work at Acme". The words need about
  0.45 s anyway, so this costs about 0.1 s.
- **The code says the first sentence, and the caller can't interrupt it.** So nobody misses that Lemon is an AI.
- **Logs hold times, never words.** Nothing is recorded.
- **Each call has its own process.** A crash ends one call, not all. The price is about 0.6 GB of memory for a waiting process, and up to 1.4 GB in
  a call.

- **Plain code reads every sentence before the voice does.** Qwen said "I am Harshil" in Hindi. So code holds back a sentence that claims to be him,
  promises something, or holds a phone number or pay. A better instruction makes a mistake rare, and code makes it impossible for these patterns.
- **Code replaces an untrue sentence with the true one.** Qwen turned 10 million downloads into "10 million a day" and called Harshil a "former
  mechanical engineer". Code knows these traps (`TRUTHS` in `core/limits.py`) and costs no time.
- **The sample answers are the true answers to common questions.** A small model copies its samples closely. A shorter text with fewer facts made it
  invent more. The length costs almost no time: the model reads it once, during the greeting. The test calls ask with other words than the samples.
- **Gemini 3.5 Flash-Lite is more exact than Qwen 4B.** 18 hard questions: Gemini made no mistake, Qwen made mistakes until we reworded two facts.
  So we compare them again before the page goes public.
- **Lemon knows only what is public on the site.** Harshil offered his job notes too. They hold pay, notice period and address, and what a
  model doesn't know, nobody can talk out of it.
- **The brain reads ahead while Lemon speaks.** When the caller answers, about 21 new tokens are left to read, not 46.
- **Our own voice step passes each sentence on at once.** LiveKit holds a sentence back until the next one begins, and its text filter waited too.
  In a test call on a slow machine that cost 2 to 3 seconds before each answer.
- **Examples teach a small model better than rules.** Qwen asked for a name that it had just heard, although a rule forbids it. Five short
  examples of good answers fixed that in our test calls, and they made it sound warmer.
- **The model server wants a key.** Without one, any web page that is open on trinity could use the model.
- **If the brain is off, a call gets the fixed sentences.** If it stops during a call, Lemon says so and points to the site.
- **llama.cpp runs the model.** It was on trinity already, with the GPU support. The model server has no internet, and only the same machine reaches it.

## Open

- **All three models at once.** Ears, voice and brain together in one call on trinity are not measured yet.
- **Networks that allow only port 443.** A strict office can block both sound ports. A relay on port 443 (TURN) would fix it.
