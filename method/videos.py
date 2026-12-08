from gdo.base.Application import Application
from gdo.base.GDO import GDO
from gdo.base.GDT import GDT
from gdo.base.Query import Query
from gdo.base.Render import Mode
from gdo.core.GDT_Bool import GDT_Bool
from gdo.core.GDT_Container import GDT_Container
from gdo.core.GDT_Enum import GDT_Enum
from gdo.table.MethodQueryTable import MethodQueryTable
from gdo.table.GDT_Table import TableMode
from gdo.message.GDT_HTML import GDT_HTML
from gdo.ui.GDT_Link import GDT_Link
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo


class videos(MethodQueryTable):
    @classmethod
    def gdo_trigger(cls) -> str:
        return 'youtube'

    @classmethod
    def gdo_trig(cls) -> str:
        return 'yt'

    def gdo_table(self) -> GDO:
        return GDO_YouTubeVideo.table()

    def is_ad_list(self) -> bool:
        return False

    def gdo_table_query(self) -> Query:
        return super().gdo_table_query().where('yt_is_add=1' if self.is_ad_list()
                                             else 'yt_is_add=0 AND yt_times_added>0')

    @classmethod
    def gdo_method_config_channel(cls) -> list[GDT]:
        return [
            # Output is governed solely by the explicit $yta subscription.
            # This per-channel setting only controls link analysis.
            GDT_Bool('yt_peek').not_null().initial('1'),
            GDT_Enum('yt_announce').choices({
                'multiple': 'Announce every share',
                'once': 'Announce new videos once',
                'never': 'Do not announce videos',
            }).not_null().initial('once'),
        ]

    def gdo_execute(self) -> GDT:
        if not self._env_http and not self._raw_args.pargs and not self._raw_args.args:
            return GDT_HTML().text(self.gdo_module().t('msg_youtube_commands'))
        page = super().gdo_execute()
        if self._env_http and Application.is_html():
            help_link = GDT_Link().href(self.gdo_module().href('how_to')).text('mt_youtube_how_to')
            return GDT_Container().vertical().add_fields(help_link, page)
        return page

    def gdo_table_mode(self) -> TableMode:
        return TableMode.CARDS

    def gdo_order_default(self):
        return 'yt_created DESC'

    def gdo_table_search_query(self, query: Query, term: str):
        if term:
            escaped = GDT.escape_search(term)
            query.search_where(f"yt_title LIKE '%{escaped}%' OR yt_description LIKE '%{escaped}%'")

    def render_gdo(self, gdo: GDO, mode: Mode):
        return gdo.render_card() if mode == Mode.render_html else f'{gdo.get_id()}-{gdo.render_name()}'
