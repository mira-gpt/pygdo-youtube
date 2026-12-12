from html import escape
from urllib.parse import quote

import regex

from gdo.core.GDT_String import GDT_String


class GDT_YTChannel(GDT_String):
    """Store a YouTube @handle and render a link to the channel."""

    HANDLE_PATTERN = r'^@[\p{L}\p{M}\p{N}_.\-\u00b7]+(?![\s\S])'

    def __init__(self, name: str = 'yt_channel_handle'):
        super().__init__(name)
        self.pattern(self.HANDLE_PATTERN)

    def get_url(self) -> str | None:
        handle = self.get_val()
        if handle and regex.fullmatch(self.HANDLE_PATTERN, handle):
            return 'https://www.youtube.com/' + quote(handle, safe='@')
        return None

    def render_html(self) -> str:
        if url := self.get_url():
            return f'<a href="{escape(url)}">{escape(self.get_val())}</a>'
        return self.EMPTY_STR

    def render_form(self) -> str:
        form = super().render_form()
        if not self.is_hidden() and (link := self.render_html()):
            return f'{form}<p>{link}</p>'
        return form
