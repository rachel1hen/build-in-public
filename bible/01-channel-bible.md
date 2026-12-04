# Channel bible

**build-in-public** - one real Claude Code session, one finished vertical video, and the
numbers behind it. Every episode shows a real terminal running real commands. Nothing is
staged, nothing is mocked, and every number on screen was measured.

**Who it is for.** Developers who use an AI coding tool every day and are tired of the
"10 AI tools you need in 2026" videos. They do not want tips; they want to see a thing get
built and to see what it cost.

**What we sell.** Proof of work. The moat is the hundred videos and the real numbers
behind them, not an opinion about a tool.

---

## 1. The format

| | |
|---|---|
| Shape | vertical 1080x1920, 30 fps |
| Length | 15-30 s. Under 30 s is a project rule, not a style choice |
| Codec | H.264 video, AAC stereo audio |
| Voice | the cloned voice: Chatterbox on the cpu, from a reference clip held in the repo secrets. Edge TTS (`en-US-GuyNeural`) is the fallback when the clone cannot run |
| Captions | burned in, one line per spoken sentence, at the bottom |
| Visuals | the terminal, one small character, a caption band. Nothing else |
| Music | one bed under the voice at low volume, or none |

**The one screen.** A terminal window fills the frame. A dim breadcrumb sits at the top with
the episode title. Commands are typed one character at a time while the voice-over talks over
them. Output prints as it arrives. Nothing else is ever on screen.

**The character.** A small figure sits in its own card in the bottom-right corner of the
terminal, and it moves while the command types. It is the channel's one piece of warmth in a
cold terminal, and it is what makes the frame feel inhabited rather than recorded. Two
options, one switch (`--mascot`, or `"mascot"` in the episode spec):

| mode | what it is |
|---|---|
| `dancer` | a small person drawn in code, dancing while the command types. No asset, no network, identical in CI and on this machine |
| `portrait` | a generated anime face cut into a circle, bobbing in the same corner. Uses `assets/mascot/portrait.png` and falls back to the dancer when that file is absent |
| `none` | no character. The terminal alone |

The rules it follows: it is small, it lives in its own opaque card so terminal text never
bleeds through it, it uses only the three colours already in the world, it never covers the
command line or the caption band, and it never carries a claim. The accent colour on its
eyes and collar is the only bright thing on it.

**The caption band** is a solid bar across the bottom with one orange rule on its left edge -
the only accent in the frame. It is a broadcast lower-third over terminal footage, not part of
the terminal, and that is the deliberate break from the rest of the look.

### The look

| token | value |
|---|---|
| background | `#0A0A0A` |
| panel | `#141414` |
| ink | `#EDEDED` |
| mute | `#8A8A8A` |
| accent | `#FF4D00` |
| ok | `#39D98A` |
| hairline | `#2A2A2A` |

Type is JetBrains Mono only, in two sizes: 28 px for the terminal body, 34 px for the
command. The font is bundled in `assets/fonts/` so a Linux CI run draws the same frames as a
Windows one. Shapes: 1 px borders, a strict 8 px grid, zero radius, ASCII rules. Motion:
instant, a one-frame cursor blink, 12 ms per character for the typing.

---

## 2. The hook

The first 0.4 seconds must contain a **real command being typed**. Not a title card, not a
logo, not a stock intro. A developer decides in under a second whether this is another
generated video, and a terminal that is already moving settles it before they can decide
otherwise.

Four hook patterns, in order of preference:

| pattern | shape | example |
|---|---|---|
| **the number** | lead with a measured number, then show the command that produced it | "This video was made with zero API keys." |
| **the wall** | lead with the failure, then the fix | "I copied my Chrome profile and it logged me out." |
| **the artefact** | lead with the finished thing, then how it was made | "103 videos in 12 days. Here is the pipeline." |
| **the cost** | lead with what it took | "This cost 4 minutes and no credits." |

The hook line and the first command are the same beat. The voice says the hook while the
command types under it.

**Never** open on a promise the video does not deliver. "I made $500 with this" is a
BANNED hook: the channel does not do income claims.

---

## 3. One idea, one number

Each episode carries **one** idea and **one** number that the viewer can repeat. A number
that is spoken is also on screen. The number is the reason to watch; the terminal is the
proof.

The title follows one formula:

```
[the number] + [the thing] + [the tool]
```

Worked examples, all live phrases measured on 2026-12-02:

- `I Made This Video With Zero API Keys`
- `The App-Bound Encryption Wall That Logged Me Out`
- `103 Videos in 12 Days - Here Is The Pipeline`
- `20 Credits a Day: What AI Video Actually Costs`

### Title, description and tags

**Title.** The formula above, in sentence case, no emoji, no `#`, under 70 characters. The
target search phrase goes in the title in the form people actually type it.

**Description.** Three lines: what was built and measured, the one command that proves it,
and the next episode's promise. Then the target phrase and four close variants. No keyword
list, no hashtags, no links to nothing.

**Tags.** The exact target phrase, then its close variants, then the tool names in lower
case. Measured phrases only - the phrase list comes from `tools/keywords.py`, never from
memory.

---

## 4. The subscribe hook

**One line, under 8 seconds, inside the value, before the last shot.** Never an end card,
never a frozen frame, never a narrator asking for a like.

The shape that works: a promise of the next episode, phrased as a thing they will want to
see solved.

> "Where the images came from costs credits I'll show you next time. Subscribe if you want
> that."

What does not work:

> "Don't forget to like and subscribe for more AI content."

That is the generic version of a line, and a developer switches off there. A hook that names
the next episode's problem is worth staying for; a hook that asks for a favour is not.

The hook lands on the last beat, which carries no command. The terminal holds the finished
output while the hook plays. If the hook is under 8 seconds, the last shot has time to
breathe.

---

## 5. What we do not do

- **No staged output.** Every command is re-run live and captured. If it cannot be re-run
  safely, it is cut from the video, not faked.
- **No income or revenue claims.** No "I made $X". We show what was built and what it cost.
- **No fake gameplay, no fake product screenshots.** The terminal is the screen.
- **No text burned into the image.** The caption band and the voice carry every word, so
  nothing can be misread.
- **No secrets on screen.** No keys, no tokens, no account addresses, no user names. The
  credential check in episode 1 exists to prove that on screen.
- **No AI-generated footage standing in for work.** Generated stills may frame a video, but
  they may never depict a terminal, a browser or a result.
- **No emoji.** One accent colour, no icons.
- **No more than 30 seconds.**
- **No detail for its own sake.** One idea, one number. The character is warmth, not content:
  it never carries a claim, a fact or a second idea.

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

## 7. This channel is its own island

The channel shares nothing with any other channel. Not the account, not the cloud
project, not the quota, not the credentials, not the playlist, not the pipeline.

| | build-in-public | the gaming channel |
|---|---|---|
| YouTube channel | its own | its own |
| Google account | its own | its own |
| Cloud project | 588865980482 | 396880979339 |
| Daily API quota | 10,000 units, this project alone | 10,000 units, that project alone |
| OAuth client | `scripts/youtube_client_secret_v2.json` | its own |
| Token | `scripts/youtube_token_bip.json` | its own |
| Playlist | `PLYdGEbyQrVfM` | its own |
| Repository | `github.com/rachel1hen/build-in-public` | its own |
| Workspace | `Downloads/build-in-public` | `Downloads/gta6-tips` |

Two different clients in two different projects means two different quota pools, so
an upload on one channel can never eat the other's daily units, and a token that
expires on one leaves the other working.

**Why.** They are different channels for different audiences: this one posts
developer work, the other one gaming tips. Sharing a token would mean one channel's
upload schedule could starve the other's, and the two would drift into looking like
the same operation.

**The voice is different on purpose.** This channel speaks in the cloned voice
(Chatterbox, on the cpu, from a reference clip in the repo secrets). The gaming
channel keeps the stock Edge TTS voice it has shipped a hundred videos with. A
cloned voice is not a shared asset either - it lives here and nowhere else.

---

## 8. A worked example

`episodes/ep01/spec.json` is the whole episode, including the words.

```json
{
  "id": "ep01",
  "title": "I Made This Video With Zero API Keys",
  "voice": "en-US-GuyNeural",
  "beats": [
    { "say": "This video was made with zero API keys.",
      "cmd": "python -c \"import edge_tts;print('edge-tts',edge_tts.__version__,'- no account, no key')\"",
      "label": "build-in-public - voice" },
    { "say": "The voice you are hearing is Edge TTS. No account. No key." },
    { "say": "So let me count the credentials in the whole config.",
      "cmd": "python tools/check_keys.py assets/pipeline-config.toml" },
    { "say": "Zero. And the video is running right now.",
      "cmd": "ffprobe -v error ... assets/source.mp4" },
    { "say": "Where the images came from costs credits I'll show you next time. Subscribe if you want that." }
  ]
}
```

Every command in that file is executed for real when the episode builds, and its real output
is what appears on screen. The finished video is 28.6 s, 1080x1920, and its captions come
from the same sentence boundaries that produced the audio.
