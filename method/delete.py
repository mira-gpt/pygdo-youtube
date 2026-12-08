from gdo.base.Application import Application
from gdo.base.util.href import href
from gdo.core.GDT_UInt import GDT_UInt
from gdo.form.MethodForm import MethodForm
from gdo.message.GDT_HTML import GDT_HTML
from gdo.net.GDT_Redirect import GDT_Redirect
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo


class delete(MethodForm):
    @classmethod
    def gdo_trigger(cls):
        return ''

    def gdo_connectors(self):
        return 'web'

    def gdo_user_permission(self):
        return 'staff'

    def gdo_parameters(self):
        return [GDT_UInt('id').bytes(4).min(1).not_null().positional()]

    def gdo_submit_button(self):
        return super().gdo_submit_button().text('mt_youtube_delete').icon('delete')

    def gdo_execute(self):
        if not (Application.IS_HTTP and Application.is_html() and
                GDO_YouTubeVideo.can_delete(self._env_user)):
            Application.status('403 Forbidden')
            return self.empty()
        verb = Application.get_request_method()
        if verb not in ('GET', 'POST') or 'flowField' in self._raw_args.args:
            Application.status('405 Method Not Allowed')
            Application.header('Allow', 'GET, POST')
            return self.empty()

        self._video = GDO_YouTubeVideo.table().get_by_id(self.param_val('id'))
        if not self._video:
            Application.status('404 Not Found')
            return GDT_HTML().text('err_youtube_delete_missing')
        self.get_form().href(href('youtube', 'delete', positional=(self._video.get_id(),))).text(
            'youtube_confirm_delete', (self._video.render_name(),), escaped=True)
        if verb == 'GET':
            return self.render_page()
        return super().gdo_execute()

    def form_submitted(self):
        destination = 'ads' if self._video.gdo_val('yt_is_add') == '1' else 'videos'
        self._video.delete()
        return GDT_Redirect().href(href('youtube', destination))
