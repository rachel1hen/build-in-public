# The agent jobs — design

Date: 2026-12-03
Status: approved, not built

## Scope

This repo makes videos for **one** channel: the developer-facing
build-in-public channel, where real terminal footage carries a voice-over and
burned captions. Nothing here touches the GTA 6 Tips channel, its workspace or
its uploader - that channel has its own folder, its own agent and its own
scheduled task. The two are separate on purpose: different audiences, different
subjects, different upload paths, and they will both be posted on YouTube at
some point without ever meeting in a pipeline.

There is no YouTube upload path in this repo at all. These jobs produce
artifacts. The channel does not exist yet, and the channel's owner creates it.

## The three jobs

### 1. `discover` — daily, on a cron

Finds what to make a video about.

**Sources** (all free, no keys, no quota):
- GitHub Search API, filtered to repositories created in the last N days with
  more than a threshold of stars, whose trees contain `SKILL.md` or a
  `.claude/` directory. That tree test is the compatibility check: a repo with
  a `SKILL.md` works with Claude Code's skills, and a repo with `.claude/`
  ships its own agent config.
- Hacker News (Algolia) - Show HN and the front page, filtered for AI tooling.
- arXiv - `cs.AI` and `cs.CL` from the last week.
- Google News RSS for "Claude Code" and "AI agents".

**Output**: `episodes/discover/<date>.json` - a ranked shortlist. Each entry
carries the repository, its stars, its growth since the last run, the reason it
passed the compatibility test, and the URL. The previous run's file is kept, so
"rising this week" is measurable rather than guessed.

### 2. `write-video` — after `discover`, and on demand

Makes the video.

**The script** is written by a model through your own NVIDIA key, kept in the
repository as a secret (`NVIDIA_API_KEY`). The same key that powers Claude Code
through `tools/nim_proxy.py`, so there is nothing new to sign up for. The
prompt carries the house rules the channel already proved on itself: the hook
states the payoff in under eight words, the script says what the tool does,
says three things the viewer can actually do with it, and says what it takes
to run it. The models are tried in order, because the big ones spend their
budget reasoning and come back with nothing while the small one answers in one
go. The job fails loudly if the key is missing - a video with a made-up script
is worse than no video.

**The video shows the repo.** Two panels, side by side:
- the real GitHub page, screenshotted with headless Chromium (Playwright);
- a terminal panel running the actual API calls, so the viewer sees the raw
  facts: the star count, the topics, the install command, the first lines of
  the README.

If Chromium fails or the page does not load, the fallback is GitHub's own
preview image for that repository, and the terminal panel carries the video
alone. A build never dies because a screenshot failed.

**Rendering** reuses the pipeline that already works: `tools/episode.py` draws
the frames, `tools/assemble.py` puts the voice, the captions and the panel
together, and `tools/proof.py` checks the result. One new thing is needed: a
beat that shows an image rather than terminal output.

**The voice** is the clone from job 3 when its artifact is there, and Edge TTS
(the path that is already proven) when it is not.

**Output**: the mp4, the captions, the frame sheet and the manifest, uploaded as
a workflow artifact.

### 3. `clone-voice` — weekly, and on demand

Your voice, on a machine with no GPU.

**Chatterbox** is the pick. Its licence is MIT, it clones from a ten-second
reference clip, it takes `device="cpu"`, and its README measures the small
model at **3x realtime on eight cores** - roughly realtime on a CI runner's two
cores. It beats OpenVoice v2 (MIT, but no documented CPU path) and XTTS-v2
(its licence is non-commercial, which is wrong for a channel that will one day
be monetised). On the runner it loads in about ninety seconds and takes forty
seconds per line.

**The reference clip** cannot live in the repository - it is public. It goes in
as a repository secret (`VOICE_REF_B64`): ten seconds cut from the narration,
downsampled to mono opus, which fits inside GitHub's 48 KB secret limit. The
limit is smaller than it looks: the value is sealed and base64'd again, so the
plaintext has to stay under about 36 KB, which is why the reference is 18 kbps
opus rather than the 24 kbps one that would fit if it were not sealed.

**How it speaks**: sentence by sentence, exactly like the GTA channel's voice
tool does. Each sentence's audio is measured, so a caption cannot drift off the
words it belongs to and no forced alignment is needed. The proof check that
compares "captions in the file" with "sentences the engine spoke" then has two
real numbers to compare - and can actually fail, which the old one could not.

**Output**: the per-sentence wav files, the srt, and a manifest carrying the
sentence counts.

## What the pipeline needs to change

| change | why |
|---|---|
| a new `image` beat type | a beat must be able to show the repo, not only terminal output |
| a voice module that takes a reference clip | so the clone can replace Edge TTS without touching the rest |
| a fourth proof check | the script must have a hook, steps and requirements, or the build is not what it claims |

## Failure modes

| what goes wrong | what the job does |
|---|---|
| no API key in the secrets | the script job fails at once with a clear message; it never invents a script |
| GitHub's API rate limit | the discover job waits and retries, the shortlist is written from what it got |
| Chromium cannot open the page | the fallback image is used, the video still builds |
| the model returns malformed JSON | the job fails on that episode only; the next one is tried |
| the reference clip is missing | the clone job fails and the video uses Edge TTS instead |
| the CI runner has no network to Edge TTS | the build fails loudly rather than shipping a silent video |

## Testing

- each job runs on `workflow_dispatch` as well as on its schedule, so a run can
  be watched and stopped;
- `tools/proof.py` checks the script shape and the caption counts, and a build
  with a bad check does not publish an artifact;
- the discovery job is checked by running it twice and looking at what moved.

## Order of building

1. `clone-voice` - it is the one with a dependency to sort out (the secret),
   and the voice changes what every later episode sounds like.
2. `discover` - it runs on its own and needs no key.
3. `write-video` - it needs the key and the voice.
