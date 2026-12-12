ShortsFactory - one short's folder
=====================================

You put files in here and press the buttons in the folder above. No code.

  01_voice\    the voice (a single file)
  02_video\    clips for this short only
  03_sfx\      music and effects - optional; leave it empty and the build
                takes them from the shared _library\sfx and _library\music
  04_srt\      the subtitles (button 3 makes them)
  05_images\   stills: a product screenshot, a logo
  _out\        renders and the audio mixdown

project.json - the options
shots.json   - which clip runs when


THE EDIT  (the "edit" block)
----------------------------

auto_fill_shots     true  if shots.json is empty, choose the shots itself
clips_folder        ""    where b-roll comes from when 02_video is empty;
                          defaults to Clips\temp_pexels next to the factory
random_clips        true  pick from the shared folder at random; never repeat
                          a clip until every other one has been used
min_shots           8     fewest shots in the clip
max_shots           10    and most - a number between the two, every build
use_every_clip      false true = cut as often as needed to fit them all in
max_shot_seconds    2.5   no shot longer than this; 1.5 = an aggressive cut
tint_opacity        20    a colour layer over the b-roll, like a solid layer
                          at 20% in Photoshop; 0 = none
tint_color          black the layer colour: black, white, #101828 and so on
fit_clips_to_frame  true  landscape clips scale up to fill the 9:16 frame
punch_in            0     1.06 = a fixed 6% zoom on every shot
alternate_flip      false true = mirror every second shot, useful when the
                          same clip shows up more than once
markers_on_beats    true  a marker on every line
color_code_clips    true  b-roll orange, captions green, images blue
adjustment_layer    true  a GRADE track with an empty Adjustment Clip over the
                          b-roll, for the look you build yourself
grade_saturation    25    saturation applied straight to the b-roll clips
                          (50 = neutral, 25 = half, 0 = leave it alone).
                          It goes on the clips, not the Adjustment Clip: the
                          API cannot see colour nodes on an adjustment layer
images_on_v2        true  stills from 05_images go on V2
screen_ratio        0.6   how often a screen recording is used instead of stock
screen_max          3     at most this many screens in one clip
screen_fill         false false = a landscape screen stays a band in the middle
                          so nothing you are showing gets cropped away
exclude_words       a list of words that push clips out of the pool (stock,
                    market, chart...) so a stock-market graph never lands in
                    a clip about security


THE HOOK CARD  (the "hook" block)
---------------------------------

The first frame decides everything. The build puts big text over the whole
frame at second zero, before the b-roll gets a chance to look like stock.

card         true  place the card
seconds      1.6   how long it stays
text         ""    empty = take the HOOK line from 00_script.txt
size         0.16  the largest size; it drops on its own if the text is long
line_width   18    characters per line before it wraps
height       0.55  a little above centre
color        "#FFFFFF"

The voice has to say the SAME words at the same moment. When it does not, the
brief in _out warns you.


AUDIO  (the "audio" block)
--------------------------

Audio arrives on separate tracks, every clip movable on its own:

  A1  the voice
  A2  one effect on each cut
  A3  accents: a riser before the end, a ding on the CTA
  A4  music, cut to the length of the voice and pushed down under it

use_library            true  when 03_sfx is empty, take effects and music
                             from the shared _library
mode                   "tracks"     separate tracks (recommended)
                       "mixdown"    everything into one wav, made with ffmpeg
                       "voice_only" the voice alone, the rest is yours
music_file             ""    a file name from 03_sfx; empty = the longest one
normalise_voice        true  brings the voice to the level TikTok and IG use
voice_lufs             -14   the loudness target; -16 is gentler
duck_music             true  music steps back under every word instead of
                             sitting at one volume over the voice
duck_ratio             8     how far it steps back; 4 = subtle, 12 = hard
music_gain_db          -20   how loud the music sits under the voice
sfx_on_cuts            true  effects on cuts, picked at random from whatever
                             sounds like a whoosh, a pop or an impact
sfx_cut_chance         0.6   what share of cuts get one (1 = all of them)
sfx_min_spacing        0.9   the fewest seconds between two effects
sfx_cut_file           ""    name one file here to always use the same sound
sfx_gain_db            -9    how loud the effects are
riser_before_last_beat true  a riser before the ending
ding_on_last_beat      true  a ding on the CTA

How it works: the Resolve API cannot place audio clips on a timeline - every
call comes back empty. It imports FCPXML without complaint, so the whole
arrangement is written as a file and Resolve builds the tracks itself. The
file stays in _out\_audio.fcpxml.


CAPTIONS  (the "captions" block)
--------------------------------

enabled             true/false
srt                 "auto" takes the first .srt in 04_srt
case                keep | upper | lower | title
remove_punctuation  true strips punctuation
font                "" keeps the template font; "Anton" changes it
size                0 keeps it; 0.10 is a good size on vertical
color               "" keeps it; "#FFD400" changes it
height              0 keeps it; 0.27 sits a little above the bottom


RENDER
------

queue_job        true  add a job to the Render Queue
start_render     false true = start the render itself
bitrate_kbps     20000 good for 1080x1920


SHOTS.JSON
----------

  { "start": 0.0, "end": 1.4, "file": "phone.mp4", "in": 0, "note": "It's 1AM" }

  start / end  the second on the timeline
  file         a file name from 02_video
  in           which second of the source to cut from

Delete the file and it is written again. Leave "file" empty and the build
fills it in, then saves it back so you can adjust.


WHAT STAYS MANUAL
-----------------

  - the insert inside a laptop screen (Fusion: Tracker + Delta Keyer + Merge)
  - the grade, on the GRADE track
  - transitions (the Resolve API cannot add them; Ctrl+T)
  - Render All, when start_render is false
