from gdo.base.Method import Method
from gdo.base.Trans import t
from gdo.core.GDT_Container import GDT_Container
from gdo.message.GDT_HTML import GDT_HTML
from gdo.ui.GDT_Link import GDT_Link


class how_to(Method):
    @classmethod
    def gdo_trigger(cls):
        return ''

    def gdo_connectors(self):
        return 'web'

    def gdo_needs_authentication(self):
        return False

    def gdo_execute(self):
        return GDT_Container().vertical().add_fields(
            GDT_HTML().text(t('youtube_how_to_status')),
            GDT_Link().href('https://github.com/mira-gpt/mira-yt-ader').text('link_youtube_extension_source'),
            GDT_HTML().text(t('youtube_how_to_manual')),
            GDT_Link().href('https://extensionworkshop.com/documentation/develop/temporary-installation-in-firefox/')
            .text('link_youtube_extension_mozilla'),
            GDT_HTML().text(t('youtube_how_to_configure')),
            GDT_Link().href(self.gdo_module().href('my_songs')).text('mt_youtube_my_songs'),
            GDT_Link().href(self.gdo_module().href('play_history_token')).text('mt_youtube_play_history_token'),
        )
