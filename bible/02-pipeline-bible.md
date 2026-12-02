# Pipeline bible

Every command that turns one episode spec into one finished video, runnable from a clean
folder. Four steps, in this order: **capture -> voice -> render -> assemble**. Each step
reads the previous step's output and writes only its own.

---

## 0. One-time setup

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`ffmpeg` and `ffprobe` must be on PATH. Windows: `winget install Gyan.FFmpeg`. Linux CI
already has them.

---

## 1. Build one episode

```bash
python tools/make_episode.py --episode ep01
```

That runs the whole chain. It prints four lines and finishes with the ffprobe check of the
finished file. What lands in `out/ep01/`:

| file | what it is |
|---|---|
| `ep01.mp4` | the finished video |
| `sheet-ep01.png` | eight frames across the length, for a quick look |
| `captions.srt` | the captions, times taken from the speech engine |
| `ep01.json` | the timing manifest: duration, frame count, caption count, every beat |
| `raw/beatNN.ansi.txt` | the real captured output of every command |
| `audio/` | one mp3 per spoken line plus the merged voice-over |
| `frames/` | one PNG per frame. Large, and rebuilt every run |

To build a different episode, copy `episodes/ep01/spec.json`, change the `id`, and pass the
new id.

**Options on the command:**

```bash
python tools/make_episode.py --episode ep01 --band-style rule   # the other caption band
python tools/make_episode.py --episode ep01 --bgm assets/bed.mp3 # add a music bed
python tools/make_episode.py --episode ep01 --skip-capture        # reuse an earlier capture
```

Two caption styles ship: `bar` (the default, a solid lower-third with an orange rule) and
`rule` (the same text with a short orange mark and no bar). The default is the better one.

Three character styles ship too:

```bash
python tools/make_episode.py --episode ep01 --mascot dancer     # a small person that dances
python tools/make_episode.py --episode ep01 --mascot portrait   # a generated anime face
python tools/make_episode.py --episode ep01 --mascot none       # the terminal alone
```

The episode spec can set it instead, so a rebuild without the flag keeps the same face:
`{"mascot": "dancer"}` in `episodes/<id>/spec.json`.

`dancer` is drawn in code and needs nothing. `portrait` reads `assets/mascot/portrait.png`
and **falls back to the dancer when that file is absent**, so a missing asset can never break
a build - drop the portrait in and rebuild and the same episode gets the face.

---

## 2. The four steps, if you want to run them by hand

### Capture - run the commands for real

```bash
python -c "
import sys; sys.path.insert(0, 'tools')
import termcap, pathlib
step = termcap.capture('python -m pip list', '.', pathlib.Path('out/raw'), 'demo')
print('\\n'.join(step.lines), 'exit', step.exit_code)
"
```

`termcap.capture` streams the command's stdout and stderr, keeps the ANSI colours, and
writes the raw text next to it. It runs through the shell, so `shell=True` semantics apply.

### Voice - speak the lines and take the captions from the engine

```bash
python -c "
import sys; sys.path.insert(0, 'tools')
import voice, pathlib
u = voice.speak('This video was made with zero API keys.', 'en-US-GuyNeural',
                pathlib.Path('out/audio/beat00.mp3'))
print('duration', u.duration, 'sentences', len(u.sentences))
"
```

**Use the sentence boundaries, not the word boundaries.** edge-tts 7.4 emits
`SentenceBoundary` events by default and `WordBoundary` only when asked. Each boundary event
carries its own text and its own timing, so the caption and the audio come from the same
event and a caption cannot drift off the words it belongs to. Pass
`boundary="SentenceBoundary"` explicitly.

### Render - draw every frame

```bash
python -c "
import sys; sys.path.insert(0, 'tools')
import episode, pathlib
ep = episode.Episode.load(pathlib.Path('episodes/ep01/spec.json'), pathlib.Path('out/ep01'))
print('beats', len(ep.beats))
"
```

Frames are 1080x1920 PNGs with the typing and the output appearing live. The caption band is
drawn into the frame here, so the render step needs the voice timings. That is why the order
is capture, voice, render.

### Assemble - build the mp4 and check it

```bash
python -c "
import sys; sys.path.insert(0, 'tools')
import assemble, pathlib
print(assemble.assemble(pathlib.Path('out/ep01/frames'),
                        pathlib.Path('out/ep01/audio/voice.mp3'),
                        pathlib.Path('out/ep01/ep01.mp4')))
"
```

The assembler checks the result and reports `ok: true` with the format facts, or lists the
problems it found. It **refuses** rather than writing a broken file: no voice-over, a missing
frames directory, an empty frames folder, or a voice-over longer than the frames all stop
the run with a message.

---

## 3. Look at what you built, without opening the video

```bash
python tools/preview.py --episode ep01 --at 0.4 2.0 12.0 24.0
```

Prints the header, every visible terminal line and the caption at each moment. This is the
fastest way to check an edit.

```bash
python tools/check_keys.py assets/pipeline-config.toml   # the credential count
ffprobe -v error -show_entries format=duration -show_entries \
  stream=codec_type,codec_name,width,height,channels -of json out/ep01/ep01.mp4
```

---

## 4. Check the claims

```bash
python tools/proof.py --episode ep01
```

Three checks, each of which can fail:

| check | what it proves | how it can fail |
|---|---|---|
| `capture_runs_commands` | the capture really runs commands | the planted run prints `999` and the clean run `0`; the frames must show the difference |
| `assembler_refuses` | the assembler is honest | handed frames with no audio it must refuse and write nothing |
| `captions_match_speech` | the captions are not guessed | the caption count must equal the sentences the engine spoke |

---

## 5. Build it in CI

Push to `main` and `.github/workflows/build-episode.yml` builds the episode, runs the
proofs, ffprobes the result and uploads the mp4 as an artifact.

```bash
gh workflow run build-episode.yml -f episode=ep01 -f commit_video=true
```

`commit_video` pushes the finished mp4 back into `episodes/<id>/built/`, so the repository
keeps the history of what was published.

**CI must draw the same frames as the local machine.** The font is bundled in
`assets/fonts/` for exactly this reason - Consolas is Windows-only and cannot be shipped.

---

## 6. Publishing

Vertical only, uploaded as a Short. Title from the formula, description from the template,
tags from the measured phrase list. The publish window and the channel-relative syntax do not
change because this is a different channel - this bible covers the making, and the publish
rules live with the channel that owns them.

The first ten episodes, their target phrases and the real session each comes from, are in
`bible/03-episode-list.md`. The commands that build one episode are in
`bible/02-pipeline-bible.md`.

---

## 7. Keywords, measured not guessed

```bash
python tools/keywords.py                             # all the default stems
python tools/keywords.py --stem "claude code " --stem "ai youtube "
```

Reads the public search-suggest endpoint - the same autocomplete a keyword tool reads - and
costs no quota and no account. It writes `research/suggest_<date>.json` with every distinct
completion and the clusters.

**Do not use the YouTube search API for this.** A search costs 100 units of the daily quota,
and on a busy upload day that quota is already spent by the time the research runs.

---

## 8. Things that will bite you

| symptom | cause | fix |
|---|---|---|
| `'.venv' is not recognized` | the shell is cmd.exe, which will not run a relative executable without a `.\` prefix | the capture puts the project's own interpreter first on PATH, so the command says `python` and means the venv |
| every caption is 0.3 s long | the code looked for `WordBoundary` events, which this version of edge-tts does not send | use `boundary="SentenceBoundary"`; each event carries its own text |
| the video is shorter than the frames | `-shortest` cut it to the length of the voice-over | the assembler pads the audio with `apad` so the last frame holds |
| the assembler refuses with a length complaint | the voice-over is longer than the frames, so a caption would be cut mid-sentence | that is a real bug in the edit, not a tool problem. Shorten the line |
| the frames look different in CI | the font was not found | the font is bundled in `assets/fonts/`; check the path in `tools/termcap.py` |
