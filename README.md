# pygdo-youtube

`pygdo-youtube` records YouTube links posted to PyGDO connectors, fetches their
public metadata, announces the title, and keeps a searchable, likeable video
catalogue. Repeated posts increase the persistent **Times added** counter.
Announcements include duration, public YouTube likes/views, repost count, and
local PyGDO likes.

## Install

Clone this repository into `gdo/youtube`, then install the module:

```sh
./gdo_adm.sh install youtube
```

The module needs no YouTube API key. It reads the public page metadata with a
short timeout and falls back to the canonical video link when metadata cannot
be fetched.

## Use

- Post a `youtube.com`, `youtu.be`, `shorts`, `live`, or `embed` video URL in a
  connected chat. New videos are stored and announced once.
- `$yt` shows the command overview. `$youtube <page>` or `$yt <page>` lists
  stored videos; use `--search=<term>` to search title and description.
- `$youtube.like <id>` or `$ytl <id>` likes a video through PyGDO Votes.
- `$youtube.abbo [1|0]` or `$yta [1|0]` enables or disables global new-video
  announcements for the current channel or private-message context.

Only public metadata is fetched. The resolver does not execute page scripts or
use account cookies.

With Mira's Chromeus now-playing monitor enabled in show or recording mode,
the first observed clip in a YouTube ad break is catalogued under `$ytads`
only if its player URL identifies a different YouTube video from the watch
tab. A time offset or playlist parameter alone does not count. Additional
clips in the same break are ignored until the main video resumes. Observing
an ad does not post it to chat or increment a repost counter.
