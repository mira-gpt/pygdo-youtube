import json

from gdo.youtube.VideoResolver import VideoResolver


MAX_DEBUG_LENGTH = 65536
AD_KEYS = ('addocid', 'addebug_videoId')
CONTENT_KEYS = ('docid', 'debug_videoId', 'adcontent_v')


def ad_video_id(raw: str) -> str:
    """Return only a consistent ad clip ID, never the main video's ID."""
    def unique_ids(pairs):
        value = {}
        for key, item in pairs:
            if key in AD_KEYS + CONTENT_KEYS and key in value:
                raise ValueError('Duplicate YouTube debug field')
            value[key] = item
        return value

    if not isinstance(raw, str) or not raw or len(raw) > MAX_DEBUG_LENGTH:
        raise ValueError('Invalid YouTube debug data')
    try:
        data = json.loads(raw, object_pairs_hook=unique_ids)
    except (ValueError, RecursionError):
        raise ValueError('Invalid YouTube debug JSON') from None
    if not isinstance(data, dict):
        raise ValueError('Expected a YouTube debug object')
    candidates = [data[key] for key in AD_KEYS if key in data]
    if not candidates or any(not isinstance(clip, str) or not VideoResolver.VIDEO_ID.fullmatch(clip)
                             for clip in candidates):
        raise ValueError('No valid YouTube ad ID')
    clip = candidates[0]
    if any(other != clip for other in candidates) or any(data.get(key) == clip for key in CONTENT_KEYS):
        raise ValueError('Ambiguous YouTube ad ID')
    return clip
