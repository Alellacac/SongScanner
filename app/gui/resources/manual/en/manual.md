# Welcome to SongScanner - Àlex Llamas Cáceres

SongScanner takes a song and **splits it into tracks**: vocals, drums, bass, guitar, piano… It can then **transcribe** each track to **MIDI** (the notes being played) and show them as a **piano roll** and as a **score**. You can listen to each instrument alone, mute the ones you don't want, or hear them played by another instrument.

**What for:** learning to play a part, practising with the song without your instrument, studying an arrangement, getting the lyrics from the isolated vocals or comparing separation algorithms.

Everything runs **on your computer**: your songs are not sent anywhere. You only need the Internet the first time you use a separator, to download its model (you are always asked first).

> Move with **Next** / **Previous**, the ← → keys or by clicking the **index** on the left. **Full screen** (F5) makes it bigger; Esc to leave.

---

# A tour in 4 steps

1. **Process** → choose a song, the separator and whether you want MIDI. Press *Process* and wait (the small window at the bottom right tells you how long is left).
2. **Library** → the song appears. Choose the separation and press *Open in the player*.
3. **Player** → listen to the tracks, look at the piano roll or the score and export what you need.
4. **Evaluate** (optional) → if you have a dataset with the real tracks, measure which separator works best.

While a song is being processed you can keep listening to another: jobs run in the background.

---

# The menu on the left

| Button | What it is for |
|---|---|
| **Home** | This manual, the explanatory video and the FAQ |
| **Library** | The songs you have already processed, with every separation you made |
| **Process** | Split (and transcribe) a new song |
| **Evaluate** | Measure and compare separators with a dataset |
| **Options** | Language, theme and colours, audio output and advanced settings |
| **Quit** | Close the application (if there are unsaved songs, you are asked) |

The song open in the player **keeps playing** when you switch screens. So does the Home video.

---

# Process · 1: the song

Processing has **three steps**. Use **Back / Next** or press any step in the bar at the top.

1. **Drag** the songs onto the box or press **Choose files…** (you can pick several at once) or **Choose folder…** (every song in the folder). Almost any format works: MP3, WAV, FLAC, OGG, M4A, AAC…
2. If you choose **several**, they are processed **one after another** with what you pick in the next steps.
3. Prefer to go one at a time? The **From the last folder** list lets you pick the next one without browsing again.

At the top right you always see **how much disk space** the result will take.

---

# Process · 2: the separator

A **separator** is the algorithm (usually a neural network) that splits the song into tracks.

**Not sure which one?** At the top there are three **recommended settings**: press one and the separator and tracks are set for you.

| Setting | Separator | What for |
|---|---|---|
| **Speed** | Spleeter (4 tracks) | The fastest |
| **Balanced** | SCNet | Good quality in a reasonable time |
| **Quality** | Mega 53 | The best quality, plus guitar and piano. Slow without a graphics card |

You can change anything afterwards. Each separator shows its state:

- ✓ **ready**: can be used now, offline.
- ⬇ **needs download**: its model must be downloaded (the size is shown). You are asked when you press *Process*.
- ⚠ **not installed**: a component is missing. You are asked first too.

| Separator | Tracks | When to use it |
|---|---|---|
| **SCNet** (normal or *large*, on the right) | vocals, drums, bass, other | Very good quality; *large* is a bit better and slower |
| **Spleeter** (4 or 5 tracks) | vocals, drums, bass, other (+ piano with 5) | The fastest; somewhat lower quality |
| **Mega 53** | up to 53 instruments (guitar, piano, strings, brass…) | When you want a specific instrument. Slow without a graphics card |

Below, tick **the tracks you keep**. Whatever you leave unticked is not lost: it goes to **Other instruments**.

---

# Process · 3: chaining separators

No separator is the best at everything. That is why you can **chain** them: press **Chain another separator** and each new step works on what the previous one left in **Other instruments**.

Example with Spleeter:

1. **Spleeter 4 tracks** → keep *Vocals*, *Drums* and *Bass*.
2. **Mega 53** → on what is left, take *Guitar* and *Piano*.

Result: each track on its own and, at the end, **Other instruments** with whatever remains. The ▲ ▼ arrows of each step change the order and the ✕ removes it.

---

# Process · 4: MIDI, saving and waiting

- **Transcribe after separating** creates the **MIDI** of each track. With MIDI you get piano roll, score and synthesised sound. If you don't tick it now, you can do it later from the player (*Transcribe*).
- The last step shows a **summary** of your choices.
- Press **Process**: you are asked whether to **save** the result in the library. If you choose *Don't save*, you can still listen to it and you are asked again when you exit.
- The **progress window** (bottom right) shows the time spent and **the time left**. The first time with a separator it works it out as it goes; afterwards it remembers how long it took. You can drag, minimise and cancel it.
- Something already running? The button says **Add to queue**: it will be processed when the previous one finishes (this works for *Evaluate* too). The small window shows how many are **pending**.

---

# The library

At the top you choose what to see: **Separated songs** (the ones you processed) or **Evaluations** (the ones you saved when evaluating: one folder per evaluation, with its models inside and each model's songs, which you can also listen to).

On the left, your songs (search by name at the top). On the right, the chosen song:

- its length and where it came from,
- **one button for each separation** you made (you can have several of the same song, with different separators),
- in lilac, whether it **is transcribed to MIDI**.

Press **Open in the player** (or double-click the song). **NOT SAVED** songs are marked as such until you decide.

---

# The player · 1: the tracks

Each track is a **window** you can drag, float, stack in tabs or close. **Reset layout** (Ctrl + R) puts everything back.

On each track:

- **volume**, **mute** (speaker) and **solo** (headphones: only that one plays),
- **Original / Synthesized**: the separated audio, or its MIDI played by an instrument you choose below,
- the view: **Waveform · Piano roll · Score**,
- **Duplicate track**: a copy to hear the same track with another instrument (no disk space used).

The **Tracks you hear** panel sums up what is playing. The bar at the bottom controls playback: **Space** plays or pauses and a **click on the time bar** jumps there.

---

# The player · 2: piano roll and score

- **Piano roll**: each note is a bar (height = pitch, length = duration). The **red line** marks what is playing.
- **Follow**: the red line stays put and the music scrolls under it. Moving the view with the wheel turns it off; press it to come back. **Follow in all** turns it on for every track.
- **Zoom**: **+ / −** or **Ctrl + wheel**. **Shift + wheel** moves up and down in pitch.
- **Full piano roll**: all tracks together, each in its own colour.
- **Score**: an approximate written version of the notes. The percentage button fits it to the width.

---

# The player · 3: exporting

| Button | What it does |
|---|---|
| **Export MIDI** | Saves each track's MIDI (“name - track.mid”) to open in another program |
| **Export piano rolls** | Copies the piano roll images |
| **Export mix** | One WAV with only the tracks you tick (e.g. everything but the guitar, to play along) |
| **Save to library** | Keeps a song you processed without saving |

**Close song** closes it and goes back to the list.

---

# Evaluate · 1: what it is and what you need

Evaluate **measures** how well a model separates. You need a **dataset with ground truth**: songs for which you have the mix **and** every track separately (MUSDB18, Slakh2100…). SongScanner splits the mix and compares the result with the real tracks.

It goes in steps:

1. **Dataset**: choose the folder. Below you see how many songs it has and which tracks; untick the ones you don't need.
2. **Models**: one or several (up to 6). Each model can be a single separator or a chain.
3. **Evaluate**: how many songs to use (“All” or a number). When you press it you are told the expected **time** and **space**.

<!-- si: museval -->
In the last step you can also tick **museval**, the measure used in research papers (much slower).

<!-- fin -->
With several models, the progress window says **“model 1 of 3”**, how long is left for the current model and **in total**.

---

# Evaluate · 2: the results

- **Comparison**: one column per model, the best one on each track and summary sentences like *“A is better than B at Vocals (+1.4 dB)”*. Differences under 2 dB count as a **tie**.
- **Charts**: bars per track (the shaded area is the **normal range**), average, speed, and pies of **who wins** (ties hatched) and of **levels**. *Save image* for your report.
- On the right, the **detail** of the chosen model: **Quick reading** (each measure with a coloured dot), the full **Table** and the **Full report**.

**Past evaluations** (top right) opens what you already evaluated: one evaluation, a saved **comparison** or several ticked at once to compare them.

---

# What do the numbers mean?

They are all in **decibels (dB)**: higher is better.

- **SDR**: overall quality of the track. The main number.
- **SIR**: how much **other instruments leak** in (e.g. drums in the vocals).
- **SAR**: the algorithm's **artefacts** (metallic sound, bubbling).
- **Captured**: how much of the real track was recovered (0 dB = all of it).
<!-- si: museval -->
- **museval SDR**: the SDR used in research papers (BSS Eval v4). Slower, but comparable with published results.
<!-- fin -->

**Green** dot = normal or better · **yellow** = somewhat below · **red** = clearly below. The ranges are **indicative**.

---

# Options

- **Language** of the whole interface.
- **Appearance**: light or dark mode, density (how tight everything is) and animated background.
- **Colours**: change any theme colour; *Restore colors* goes back to the defaults.
- **Audio**: where the music plays (speakers, headphones…). Changes immediately.
- **Advanced (.env)**: folders, compute device and other settings for advanced users. Applied on restart.

---

# Need help?

- Check the **FAQ** (tab at the top): it has an index and a search box.
- If something goes wrong, the log is in the application's data folder (`logs`).

Remember: separations, transcriptions and scores are **approximations**. Their quality depends on the song, the recording and the algorithm. Use them as an aid, not as the absolute truth.