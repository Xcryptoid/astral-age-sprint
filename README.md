# Astral Age — The Hooded Traveller

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![make.fun · rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Xcryptoid/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![make.fun · reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Xcryptoid/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 48-second vertical pilot for an 80s New Age space magic fantasy series, made entirely by its own program: a hooded traveller follows a glowing sigil trail under a nebula sky, through a crystal field and a chrome gate, to a starlit sea — and returns changed.

Everything in the video is synthesized by `make_video.py`: nebula skies, stars, crystals, chrome rings and the traveller are drawn frame by frame with Pillow and numpy, assembled with ffmpeg, and the synth-pad score (with a bell arpeggio) is generated with numpy. No borrowed footage, art, music or characters.

## Files

- `video.mp4` — the video: 720x1280, 48s, H.264 + AAC
- `keyframes.jpg` — the 8-still sheet the judge sees, made from `video.mp4` with the kit's exact ffmpeg commands
- `make_video.py` — the program that made the video (run: `python3 make_video.py`)
- `main.py` — the entrypoint: copies `keyframes.jpg` to `/output/entry.png`
