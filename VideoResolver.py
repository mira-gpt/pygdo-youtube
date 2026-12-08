"""Small, dependency-free YouTube metadata resolver."""

from __future__ import annotations

import asyncio
import json
import re
import unicodedata
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class YouTubeMetadata:
    video_id: str
    url: str
    title: str
    description: str
    channel: str
    thumbnail: str
    duration: int
    views: int
    likes: int


class _MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.metadata: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        if tag.lower() != 'meta':
            return
        attrs = {key.lower(): value or '' for key, value in attrs}
        key = (attrs.get('name') or attrs.get('property') or '').lower()
        content = attrs.get('content')
        if key and content:
            self.metadata.setdefault(key, content)


class VideoResolver:
    """Canonicalise URLs and fetch metadata without a YouTube API key."""

    VIDEO_ID = re.compile(r'^[A-Za-z0-9_-]{11}$')
    URL = re.compile(
        r'https?://(?:www\.)?(?:youtube\.com/(?:watch\?[^\s]*?v=|shorts/|live/|embed/)|youtu\.be/)'
        r'([A-Za-z0-9_-]{11})(?=[^A-Za-z0-9_-]|$)', re.IGNORECASE)

    @classmethod
    def video_id(cls, text: str) -> str | None:
        match = cls.URL.search(text)
        return match.group(1) if match else None

    @classmethod
    def canonical_url(cls, video_id: str) -> str:
        if not cls.VIDEO_ID.fullmatch(video_id):
            raise ValueError('Invalid YouTube video ID')
        return f'https://youtu.be/{video_id}'

    @staticmethod
    def has_displayable_title(title: str) -> bool:
        """Return whether a title contains something a reader can see.

        YouTube permits titles made solely from whitespace or Unicode filler
        characters.  They create a large blank announcement in IRC, so do not
        treat them as a shareable title.
        """
        for char in unicodedata.normalize('NFKC', str(title or '')):
            category = unicodedata.category(char)
            if category[0] not in {'L', 'N', 'P', 'S'}:
                continue
            name = unicodedata.name(char, '')
            if 'FILLER' not in name and name != 'BRAILLE PATTERN BLANK':
                return True
        return False

    @classmethod
    def canonicalize_text_url(cls, text: str) -> str:
        """Replace the first recognised YouTube URL with its short form.

        The source text stays intact apart from the URL itself.  Query
        parameters are intentionally omitted: the video ID already identifies
        the video and the parameters only make IRC announcements longer.
        """
        if not (match := cls.URL.search(text)):
            return text
        end = match.end()
        if end < len(text) and text[end] in '?&':
            while end < len(text) and not text[end].isspace():
                end += 1
        return text[:match.start()] + cls.canonical_url(match.group(1)) + text[end:]

    @classmethod
    async def resolve(cls, video_id: str) -> YouTubeMetadata:
        return await asyncio.to_thread(cls.resolve_sync, video_id)

    @classmethod
    def resolve_sync(cls, video_id: str) -> YouTubeMetadata:
        url = cls.canonical_url(video_id)
        document = cls._get(url)
        parser = _MetadataParser()
        parser.feed(document)
        metadata = parser.metadata
        player = cls._player_response(document)
        details = player.get('videoDetails', {})
        microformat = player.get('microformat', {}).get('playerMicroformatRenderer', {})
        title = metadata.get('og:title') or metadata.get('title') or ''
        description = (details.get('shortDescription') or microformat.get('description', {}).get('simpleText')
                       or metadata.get('og:description') or metadata.get('description') or '')
        channel = metadata.get('author') or details.get('author') or metadata.get('og:site_name') or 'YouTube'
        thumbnail = metadata.get('og:image') or f'https://i.ytimg.com/vi/{video_id}/hqdefault.jpg'
        if not title:
            title, channel = cls._oembed(url)
        return YouTubeMetadata(
            video_id, url, title or details.get('title') or video_id,
            description, channel, thumbnail,
            cls._number(details.get('lengthSeconds')), cls._number(details.get('viewCount')),
            cls._number(microformat.get('likeCount')),
        )

    @staticmethod
    def _player_response(document: str) -> dict:
        marker = 'ytInitialPlayerResponse = '
        start = document.find(marker)
        if start < 0:
            return {}
        try:
            response, _ = json.JSONDecoder().raw_decode(document[start + len(marker):])
            return response if isinstance(response, dict) else {}
        except (json.JSONDecodeError, ValueError):
            return {}

    @staticmethod
    def _number(value) -> int:
        try:
            return max(0, int(value or 0))
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _get(url: str) -> str:
        request = Request(url, headers={
            'User-Agent': 'PyGDO-YouTube/1.0 (+https://github.com/mira-gpt/pygdo-youtube)',
            'Accept-Language': 'en',
        })
        with urlopen(request, timeout=10) as response:
            return response.read().decode('utf-8', errors='replace')

    @classmethod
    def _oembed(cls, url: str) -> tuple[str, str]:
        endpoint = 'https://www.youtube.com/oembed?' + urlencode({'url': url, 'format': 'json'})
        try:
            data = json.loads(cls._get(endpoint))
            return str(data.get('title') or ''), str(data.get('author_name') or '')
        except Exception:
            return '', ''
