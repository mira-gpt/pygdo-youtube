from gdo.base.Application import Application
from gdo.table.MethodQueryTable import MethodQueryTable
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo
from gdo.youtube.GDO_YTMySong import GDO_YTMySong


class my_songs(MethodQueryTable):
    @classmethod
    def gdo_trigger(cls):
        return ''

    def gdo_connectors(self):
        return 'web'

    def gdo_needs_authentication(self):
        return True

    def gdo_table(self):
        return GDO_YouTubeVideo.table()

    def gdo_table_headers(self):
        return [self.gdo_table().column('yt_title'), self.gdo_table().column('yt_url')]

    def gdo_order_default(self):
        return 'yt_id DESC'

    def gdo_table_query(self):
        uid = int(self._env_user.get_id())
        songs = GDO_YTMySong.gdo_table_name()
        return super().gdo_table_query().where(f'yt_id IN (SELECT song_vid_id FROM {songs} WHERE song_uid={uid})')

    def gdo_execute(self):
        Application.header('Cache-Control', 'private, no-store')
        user = self._env_user
        if not (Application.IS_HTTP and user and user.is_authenticated()
                and user.is_user() and user.is_persisted() and not user.is_deleted()):
            Application.status('403 Forbidden')
            return self.empty()
        return super().gdo_execute()
