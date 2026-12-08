from gdo.base.Application import Application
from gdo.core.GDT_Container import GDT_Container
from gdo.core.GDT_Text import GDT_Text
from gdo.form.MethodForm import MethodForm
from gdo.message.GDT_HTML import GDT_HTML
from gdo.youtube.AdDebug import MAX_DEBUG_LENGTH, ad_video_id
from gdo.youtube.module_youtube import module_youtube


class _DebugInput(GDT_Text):
    def html_value(self) -> str:
        return ''  # Never echo pasted telemetry, even on validation failure.


class adtracked(MethodForm):
    @classmethod
    def gdo_trigger(cls) -> str:
        return ''

    def gdo_connectors(self) -> str:
        return 'web'

    def gdo_user_permission(self) -> str:
        return 'staff'

    def gdo_transactional(self) -> bool:
        return False  # The shared catalog path may await public metadata.

    def gdo_create_form(self, form):
        form.href(self.href())
        form.add_field(_DebugInput('debug_info').not_null().maxlen(MAX_DEBUG_LENGTH)
                       .label('youtube_adtracked_debug'))
        super().gdo_create_form(form)

    def gdo_execute(self):
        if not Application.IS_HTTP or not Application.is_html():
            return self.empty()
        if not self._env_user.is_authenticated() or not self._env_user.is_staff():
            Application.status('403 Forbidden')
            return self.empty()
        if Application.get_request_method() != 'POST':
            return self.render_page()
        return super().gdo_execute()

    def form_invalid(self):
        csrf = self.get_form().get_field('csrf')
        self.clear_form()
        if csrf and csrf.has_error():
            Application.status('403 Forbidden')
            self.err('err_youtube_adtracked_csrf')
            return self.render_page()
        return self.invalid_debug()

    def render_page(self):
        return GDT_Container().vertical().add_fields(
            GDT_HTML().text('youtube_adtracked_instructions'), super().render_page())

    def invalid_debug(self):
        Application.status('409 Conflict')
        self.err('err_youtube_adtracked_debug')
        return self.render_page()

    async def form_submitted(self):
        try:
            clip = ad_video_id(self.param_val('debug_info'))
        except ValueError:
            clip = None
        self.clear_form()
        if clip is None:
            return self.invalid_debug()
        await module_youtube.instance().on_ad_observed(clip, submitter=self._env_user, yt_debug=True)
        self.msg('msg_youtube_adtracked', (clip,))
        return self.render_page()
