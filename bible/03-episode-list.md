# Episode list

The first ten episodes. Each one is cut from a **real session** - a thing that actually
happened on this machine, with the command and the output that prove it. Nothing here is a
hypothetical.

**Target phrase** is what a viewer types. The counts are live autocomplete hits measured on
2026-12-02 with `tools/keywords.py` across 16 stems and 3,845 distinct completions - the
same autocomplete a keyword tool reads, free and with no account. A count is how many
**distinct phrases** contain that word, so it measures how many ways people ask, not how many
views a word gets.

| family | distinct completions |
|---|---:|
| `ai video` | 338 |
| `youtube automation` | 331 |
| `faceless youtube channel` | 231 |
| `claude code workflow` | 139 |
| `ai youtube automation` | 37 |
| `ai video generator` | 14 |
| `money printer turbo` | 11 |

**Which family to aim at.** The measured medians for this topic put "claude code tutorial"
and "how to use claude code" around 370,000-390,000 views, but those are owned by people
with a hundred times the audience. The defensible band is **"ai youtube automation" at 37
live phrase families**, where the incumbents are small (10K-88K). We are already at their
size, so the fight is for the specific phrase, not the family.

---

## Ep01 - Zero API keys **(built)**

- **Target phrase:** `money printer turbo how to use` / `money printer turbo github repo`
- **Live demand:** 11 distinct completions across the `money printer turbo` family
- **Hook:** "This video was made with zero API keys."
- **The number:** 0
- **Session:** the whole build - a video assembled with no paid account, from images made in
  a browser, a voice from Edge TTS and a local renderer
- **Proves:** `edge-tts 7.4.2 - no account, no key`, `credential fields set: 0`,
  `h264,1080,1920`, `23.030000`
- **Why it wins:** it is the cheapest possible proof of the whole stack, and the
  credential count on screen is the proof that cannot be faked.

## Ep02 - The cookie wall

- **Target phrase:** `claude code on windows` / the browser-automation family
- **Hook:** "I copied my Chrome profile and it logged me straight out."
- **The number:** 0 (cookies that survived the copy)
- **Session:** copying 57 MB of Chrome profile and finding every Google cookie came back
  unreadable - Chrome 158 stores them as v20 app-bound encryption, bound to the binary
- **Proves:** the cookie value prefix `v20` read straight out of the cookie database
- **Why it wins:** it is the exact failure every automation attempt hits, and the fix is a
  one-time sign-in rather than a workaround.

## Ep03 - Driving a browser with no API

- **Target phrase:** `ai agent for youtube automation github`
- **Hook:** "No browser API key. I just pointed Chrome at a port."
- **The number:** 9222 (the one port that made it work)
- **Session:** the Chrome DevTools Protocol, the `DevToolsActivePort` file that had to be
  written by hand, and pulling images out of a page without the bytes ever passing through a
  chat window
- **Proves:** `https://flow.google.com/asb/...s1536-rw` fetched with the browser's own
  session, and the file on disk afterwards
- **Why it wins:** the trick that turns a free browser into a video pipeline.

## Ep04 - What AI video actually costs

- **Target phrase:** `ai video generator prompt` / `ai video workflow`
- **Hook:** "The images are free. The video is not. Here is the budget."
- **The number:** 50 credits a day, and the hour they refresh
- **Session:** discovering that image generation costs nothing while video generation spends
  credits, and rebuilding the whole approach around that
- **Proves:** the credit balance in the account panel, and the per-run cost shown on screen
- **Why it wins:** every creator pays this and nobody prices it for them.

## Ep05 - Captions that cannot drift

- **Target phrase:** `ai video generator` / one minute video
- **Hook:** "My subtitles were 0.3 seconds long. The bug was in the library."
- **The number:** 9 captions for 9 spoken sentences
- **Session:** edge-tts 7.4 sending sentence boundaries instead of word boundaries, and
  rebuilding the caption timing to come from the same event that produced the audio
- **Proves:** the srt file and the boundary count side by side
- **Why it wins:** a caption that physically cannot drift is a one-line fix nobody blogs about.

## Ep06 - The upload cap nobody sees

- **Target phrase:** `youtube automation` / `ai youtube automation`
- **Hook:** "The API said no, and it was not the quota."
- **The number:** 10 uploads per rolling 24 hours
- **Session:** the day's quota spent by an evening of uploads, the cap that is smaller than
  the window count suggests, and the queue that used to skip past a clip when it hit it
- **Proves:** the queue status before and after
- **Why it wins:** every automation has this ceiling and nobody shows the ceiling.

## Ep07 - The title gate

- **Target phrase:** `faceless youtube channel ideas for beginners` / `ai youtube automation workflow`
- **Hook:** "This clip did not upload because of one word."
- **The number:** 0 phrases carried, so it was held
- **Session:** the preflight gate that refuses a title without a trending phrase, and the
  free autocomplete endpoint that measures those phrases without spending quota
- **Proves:** the gate output naming the phrase the title was missing
- **Why it wins:** it is the difference between a channel that grows on search and one that
  does not, and it is checkable in a second.

## Ep08 - The whole thing in CI

- **Target phrase:** `claude code in github actions` / `ai agent for youtube automation github`
- **Hook:** "The video now builds itself on every push."
- **The number:** 1 workflow, 0 secrets
- **Session:** the workflow that builds the episode, runs the proof checks and uploads the
  mp4 as an artifact - plus the font that had to be bundled so Linux draws the same frames
  as Windows
- **Proves:** the green run and the artifact
- **Why it wins:** the pipeline is the product. Showing it is reproducible is the whole
  channel.

## Ep09 - 103 videos in 12 days

- **Target phrase:** `claude code workflow` / `best claude code workflow 2026`
- **Hook:** "One hundred and three videos in twelve days. Here are the numbers."
- **The number:** 103
- **Session:** the twelve days themselves - what ran, what broke, what it cost
- **Proves:** the log, the scoreboard and the per-clip view counts
- **Why it wins:** this is the artefact nobody else has. Everyone describes a setup; we have
  a hundred videos and the numbers behind them.

## Ep10 - Plan mode, auto mode, and when to let it run

- **Target phrase:** `claude code how to use plan mode` / `claude code in yolo mode`
- **Hook:** "It asked me permission fourteen times. Here is when I stopped answering."
- **The number:** the permission prompts per task
- **Session:** the modes, what each one commits to, and where a human still beats the tool
- **Proves:** the transcript of the prompts and what ran afterwards
- **Why it wins:** the most-searched operational question in the tool, answered with a real
  session rather than a docs page.

---

## How the order was chosen

1. **Ep01 first** because it is the cheapest proof of the whole stack, and it makes the
   claim the channel will keep making - everything here is measured.
2. **Ep02 and Ep03 next** because they are the walls every automation hits, and each one
   ends with a working fix on screen.
3. **The cost and the cap (Ep04, Ep06) next** because both are numbers, and both are
   things a creator is about to pay.
4. **The craft episodes (Ep05, Ep07, Ep08) after that** - these are the ones that teach
   something transferable.
5. **Ep09 and Ep10 last** because they need the credibility of the eight before them: the
   numbers and the operational judgement.

Each episode ends by promising the next one's problem, so the hook in episode N is written in
the same beat that resolves episode N+1.
