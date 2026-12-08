from html import escape

from gdo.base.Application import Application
from gdo.base.Trans import t
from gdo.core.GDT_Container import GDT_Container
from gdo.form.MethodForm import MethodForm
from gdo.message.GDT_HTML import GDT_HTML
from gdo.youtube.PlayHistoryToken import recreate_play_history_token


class play_history_token(MethodForm):
    @classmethod
    def gdo_trigger(cls):
        return ''

    def gdo_connectors(self):
        return 'web'

    def gdo_user_type(self):
        return 'member,guest,link'

    def gdo_submit_button(self):
        return super().gdo_submit_button().text('youtube_recreate_token')

    def gdo_create_form(self, form):
        form.href(self.href()).text('youtube_token_instructions')
        super().gdo_create_form(form)

    def gdo_execute(self):
        Application.header('Cache-Control', 'private, no-store')
        Application.header('Referrer-Policy', 'no-referrer')
        env = Application.storage('environ', {})
        scheme = env.get('wsgi.url_scheme') or env.get('REQUEST_SCHEME') or env.get('scheme')
        user = self._env_user
        if not (Application.IS_HTTP and scheme == 'https' and Application.is_html() and user
                and user.is_authenticated() and user.is_user() and user.is_persisted() and not user.is_deleted()):
            Application.status('403 Forbidden')
            return self.empty()
        verb = Application.get_request_method()
        if verb == 'GET':
            return self.render_page()
        if verb != 'POST' or 'flowField' in self._raw_args.args:
            Application.status('405 Method Not Allowed')
            Application.header('Allow', 'GET, POST')
            return self.empty()
        return super().gdo_execute()

    def form_submitted(self):
        token = recreate_play_history_token(self._env_user)
        pair = f'{self.plugin_username()} {token}'
        result = GDT_HTML().html(f'<p>{escape(t("youtube_copy_token"))}</p><p><code>{escape(pair)}</code></p>')
        return GDT_Container().vertical().add_fields(result, self.render_page())

    def plugin_username(self):
        user = self._env_user
        return f'{user.get_name()}{{{user.get_server().get_name()}}}'

    def render_page(self):
        label = escape(t('youtube_plugin_username'))
        name = GDT_HTML().html(f'<p>{label}: <code>{escape(self.plugin_username())}</code></p>')
        return GDT_Container().vertical().add_fields(name, super().render_page())
