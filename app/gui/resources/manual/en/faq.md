# Frequently asked questions

## Getting started

### Do I need the Internet?
Only the first time you use a separator or a transcriber, to download its model or install a component. You are always asked first. After that everything works offline.

### Are my songs sent anywhere?
No. Everything is processed on your computer.

### Which audio formats are supported?
MP3, WAV, FLAC, OGG, M4A, AAC and anything FFmpeg can read.

## Processing

### Can I process several songs at once?
Not at the same time (the models already use the whole processor), but you can **one after another**: choose several songs or a folder in *Process*, or press **Add to queue** while another one is being processed. Meanwhile you can listen to and explore other songs.

### Which separator should I choose?
If in doubt, use the recommended settings in Process (Speed, Balanced, Quality). **Spleeter** is the fastest, with somewhat lower quality. **SCNet** gives very good vocals, drums and bass in a reasonable time (*large* is a bit better and slower). **Mega 53** separates many more instruments (guitar, piano…), but it is much slower without a powerful graphics card.

### What is chaining separators?
Running a second separator on what the first one left in “Other instruments”. For example, Spleeter for vocals, drums and bass, and then Mega 53 for the guitar.

### How much space does a processed song take?
About 10 MB per minute and per track. A 4-minute song with 5 tracks ≈ 200 MB. You are told the figure before saving.

### I chose “Don't save”; what happens on exit?
You are asked whether to save the unsaved processed songs or delete them to free space.

### How long will it take?
While processing, the small window at the bottom right shows the time spent and **the time left**. The first time with a separator it works it out from the progress bar; afterwards, also from how long it took before.

## Player

### Why does the original mix start muted?
Because it is the sum of the tracks: if they played together it would sound twice as loud.

### The piano roll stopped following the song
Moving the view by hand turns **Follow** off. Press it (or **Follow in all** in the top bar).

### I can't click after dragging a window
Wait a second: the app detects it and fixes it by itself. If not, press **Ctrl + R**.

### How do I export only some tracks?
Press **Export mix** in the player's top bar, tick the tracks and choose the file.

### Can I listen to the same track with two instruments?
Yes: **Duplicate track** makes a copy (no disk space used). In the copy, choose another instrument under **Synthesized**.

## Evaluating

### What is a dataset with ground truth?
A collection of songs whose real tracks are available separately (for example, MUSDB18). It is used to measure a separator's quality.

<!-- si: museval -->
### What is the difference between SDR and museval SDR?
The app's SDR is computed over the whole song and is fast. **museval** (BSS Eval v4) allows small equalisation corrections, measures in 1-second windows and is the one published in papers. It is much slower.

<!-- fin -->
### Can I see old evaluations?
Yes: **Past evaluations** button, top right. Comparisons of several models are saved too and show up as “Comparison: …”. Pick several to compare them together.

### How do I change the speakers or headphones?
**Options → Audio → Output**. It applies immediately, even while playing. If you just plugged something in, press **Refresh**.

## Problems

### The application closed by itself
Look at `gui_crash.log` in the logs folder (by default `data/logs/`).

### It says FluidSynth is missing
It is needed for the **Synthesized** version. The app offers to install it; on Linux you can also install `libfluidsynth3`.