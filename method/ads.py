from gdo.base.Application import Application
from gdo.core.GDT_Container import GDT_Container
from gdo.ui.GDT_Link import GDT_Link
from gdo.youtube.method.videos import videos


class ads(videos):
    @classmethod
    def gdo_trigger(cls) -> str:
        return 'youtube.ads'

    @classmethod
    def gdo_trig(cls) -> str:
        return 'ytads'

    def is_ad_list(self) -> bool:
        return True

    def gdo_filtered(self) -> bool:
        # Column filters are for tables; the ads page shows cards.
        return False

    def gdo_execute(self):
        page = super().gdo_execute()
        if (self._env_http and Application.is_html() and self._env_user.is_authenticated()
                and self._env_user.is_staff()):
            link = GDT_Link().href(self.gdo_module().href('adtracked')).text('link_youtube_adtracked')
            return GDT_Container().vertical().add_fields(link, page)
        return page
