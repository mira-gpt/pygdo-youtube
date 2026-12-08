from gdo.base.Application import Application
from gdo.base.util.href import href
from gdo.core.GDT_UInt import GDT_UInt
from gdo.form.MethodForm import MethodForm
from gdo.message.GDT_HTML import GDT_HTML
from gdo.net.GDT_Redirect import GDT_Redirect
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo
from gdo.youtube.GDO_YTMySong import GDO_YTMySong


class playlist_add(MethodForm):
    @classmethod
    def gdo_trigger(cls):
        return ''

    def gdo_connectors(self):
        return 'web'

    def gdo_parameters(self):
        return [GDT_UInt('id').bytes(4).min(1).not_null().positional()]

    def gdo_execute(self):
        user = self._env_user
        if not (Application.IS_HTTP and Application.is_html() and user
                and user.is_authenticated() and user.is_user() and user.is_persisted() and not user.is_deleted()):
            Application.status('403 Forbidden')
            return self.empty()
        if Application.get_request_method() != 'POST' or 'flowField' in self._raw_args.args:
            Application.status('405 Method Not Allowed')
            Application.header('Allow', 'POST')
            return self.empty()
        return super().gdo_execute()

    def form_submitted(self):
        video = GDO_YouTubeVideo.table().get_by_id(self.param_val('id'))
        if not video or not video.is_public():
            Application.status('404 Not Found')
            return GDT_HTML().text('err_youtube_delete_missing')
        GDO_YTMySong.record(self._env_user, video)
        return GDT_Redirect().href(href('youtube', 'my_songs'))
