# build-in-public

A developer-facing YouTube channel built from real work. Every episode shows a real
terminal running real commands, with a voice-over and burned captions on top.

The first episode is **"I Made This Video With Zero API Keys"** - it proves the claim by
counting the credentials in the pipeline's own config and getting zero.

## Run one episode

```bash
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python tools/make_episode.py --episode ep01
```

The finished video lands in `out/ep01/ep01.mp4` (1080x1920, h264, aac stereo, 15-30 s).
A contact sheet of the frames lands beside it.

## What it does

| step | tool | what it does |
|---|---|---|
| capture | `tools/termcap.py` | runs each command for real and streams its output |
| voice | `tools/voice.py` | Edge TTS, no account and no key; captions come from the engine's own sentence boundaries |
| render | `tools/episode.py` | draws every frame in JetBrains Mono with the typing and the output appearing live |
| assemble | `tools/assemble.py` | frames plus voice plus captions into one mp4, then checks it with ffprobe |
| prove | `tools/proof.py` | the planted case, the refusal, and the caption count |

Nothing here needs a paid account. The only network calls are to Microsoft's public speech
endpoint, which needs no key.

## Check the claims

```bash
python tools/proof.py --episode ep01
```

Three checks, each of which can fail:

1. The capture really runs commands - a planted run prints a wrong number and the clean run
   the right one, and the frames show the difference.
2. The assembler refuses and says why when the inputs do not hold together, rather than
   writing a silent file.
3. The caption count equals the sentences the speech engine actually spoke.

## Build it in CI

Push to `main` and the workflow in `.github/workflows/build-episode.yml` builds the
episode, runs the proofs, and uploads the mp4 as an artifact. `workflow_dispatch` also
builds any episode and can commit the finished mp4 back into the repo.

```bash
gh workflow run build-episode.yml -f episode=ep01 -f commit_video=true
```

## The bible

`bible/` holds the documents that govern every episode: the channel bible, the pipeline
bible, and the episode list. Read `bible/01-channel-bible.md` before making an episode.

## Layout

```
assets/       fonts and the source video the episodes measure
episodes/     one folder per episode: the spec that drives it
out/          everything generated (frames, audio, captions, the mp4)
tools/        the scripts
bible/        the documents that govern the channel
```

Nothing outside this folder is written to.
