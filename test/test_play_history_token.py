import hashlib
from unittest import TestCase
from unittest.mock import Mock, patch

from gdo.base.Application import Application
from gdo.base.Render import Mode
from gdo.form.GDT_CSRF import GDT_CSRF
from gdo.form.GDT_Form import GDT_Form
from gdo.form.MethodForm import MethodForm
from gdo.youtube.PlayHistoryToken import GDT_PlayHistoryDigest, PLAY_HISTORY_DIGEST, recreate_play_history_token
from gdo.youtube.method.how_to import how_to
from gdo.youtube.method.play_history_token import play_history_token


class PlayHistoryTokenTest(TestCase):
    def setUp(self):
        Application.mode(Mode.render_html)

    def test_rotate_saves_only_latest_digest_to_the_signed_in_user(self):
        user = Mock()
        first = recreate_play_history_token(user)
        second = recreate_play_history_token(user)
        self.assertRegex(first, r'^ytp_[A-Za-z0-9_-]{43}$')
        self.assertNotEqual(first, second)
        for token, call in zip((first, second), user.save_setting.call_args_list, strict=True):
            self.assertEqual((PLAY_HISTORY_DIGEST, hashlib.sha256(token.encode()).hexdigest()), call.args)
        field = GDT_PlayHistoryDigest().val('a' * 64)
        self.assertTrue(field.is_secret())
        self.assertFalse(field.is_writable())
        self.assertEqual('', field.render_form())
        self.assertEqual('', field.render(Mode.render_json))

    def test_only_signed_in_https_post_reaches_the_csrf_protected_form(self):
        method = play_history_token()
        method._env_user = Mock(is_deleted=Mock(return_value=False))
        method.render_page = Mock()
        method.empty = Mock()
        self.assertTrue(method.gdo_needs_authentication())
        self.assertEqual('web', method.gdo_connectors())
        with (patch.object(Application, 'IS_HTTP', True), patch.object(Application, 'header') as header,
              patch.object(Application, 'status'), patch.object(Application, 'get_request_method') as verb,
              patch.object(Application, 'storage') as storage, patch.object(MethodForm, 'gdo_execute') as submit,
              patch.object(method, 'href', return_value='/youtube.play_history_token.html')):
            storage.return_value = {'wsgi.url_scheme': 'http', 'HTTP_X_FORWARDED_PROTO': 'https'}
            verb.return_value = 'POST'
            self.assertIs(method.empty.return_value, method.gdo_execute())
            storage.return_value['wsgi.url_scheme'] = 'https'
            method._env_user.is_authenticated.return_value = False
            self.assertIs(method.empty.return_value, method.gdo_execute())
            method._env_user.is_authenticated.return_value = True
            verb.return_value = 'GET'
            self.assertIs(method.render_page.return_value, method.gdo_execute())
            submit.assert_not_called()
            verb.return_value = 'POST'
            self.assertIs(submit.return_value, method.gdo_execute())
            header.assert_any_call('Cache-Control', 'private, no-store')
            form = GDT_Form()
            method.gdo_create_form(form)
            self.assertIsInstance(form.get_field('csrf'), GDT_CSRF)

    def test_public_guide_links_to_private_token_page(self):
        method = how_to()
        self.assertFalse(method.gdo_needs_authentication())
        with patch.object(method, 'gdo_module') as module:
            module.return_value.href.return_value = '/youtube.play_history_token.html'
            fields = method.gdo_execute().get_fields()
        self.assertEqual('https://github.com/mira-gpt/mira-yt-ader', fields[1].get_href())
        self.assertEqual('/youtube.play_history_token.html', fields[-1].get_href())
