import hashlib
from unittest import TestCase
from unittest.mock import Mock, patch

from gdo.base.Application import Application
from gdo.base.Render import Mode
from gdo.core.GDT_UserSetting import GDT_UserSetting
from gdo.core.GDO_Server import GDO_Server
from gdo.core.GDO_User import GDO_User
from gdo.core.GDO_UserSetting import GDO_UserSetting
from gdo.form.GDT_CSRF import GDT_CSRF
from gdo.form.GDT_Form import GDT_Form
from gdo.form.MethodForm import MethodForm
from gdo.youtube.PlayHistoryToken import (
    GDT_PlayHistoryDigest, PLAY_HISTORY_DIGEST, authenticate_play_history_token, recreate_play_history_token,
)
from gdo.youtube.method.how_to import how_to
from gdo.youtube.method.play_history_token import play_history_token
from gdo.youtube.module_youtube import module_youtube


class PlayHistoryTokenTest(TestCase):
    def setUp(self):
        Application.mode(Mode.render_html)

    def test_play_history_config_can_be_registered_in_the_settings_enum(self):
        module = module_youtube()
        with patch.object(module, 'href', return_value='/youtube.play_history_token.html'), \
                patch.object(GDT_UserSetting, 'KNOWN', {}):
            for field in module.gdo_user_config():
                GDT_UserSetting.register(field)
            sql = GDT_UserSetting('uset_key').gdo_column_define()
        self.assertIn(f"'{PLAY_HISTORY_DIGEST}'", sql)
        self.assertIn("'yt_play_history_token_link'", sql)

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

    def test_authentication_is_scoped_to_the_named_server_and_current_token(self):
        alice = Mock(is_deleted=Mock(return_value=False))
        token = 'ytp_' + 'a' * 43
        setting = Mock(get_val=Mock(return_value=hashlib.sha256(token.encode()).hexdigest()))
        with (patch.object(GDO_Server, 'table') as servers, patch.object(GDO_User, 'table') as users,
              patch.object(GDO_UserSetting, 'get_setting', return_value=setting)):
            server = Mock(get_id=Mock(return_value='24'))
            servers.return_value.get_by_vals.side_effect = lambda v: server if v == {'serv_name': 'web'} else None
            users.return_value.get_by_vals.side_effect = lambda v: alice if v['user_name'] == 'alice' else None
            self.assertIs(alice, authenticate_play_history_token('alice{web}', token))
            users.return_value.get_by_vals.assert_called_once_with({'user_server': '24', 'user_name': 'alice'})
            self.assertIsNone(authenticate_play_history_token('alice{irc}', token))
            self.assertIsNone(authenticate_play_history_token('bob{web}', token))
            setting.get_val.return_value = '0' * 64
            self.assertIsNone(authenticate_play_history_token('alice{web}', token))

    def test_public_guide_links_to_private_token_page(self):
        method = how_to()
        self.assertFalse(method.gdo_needs_authentication())
        with patch.object(method, 'gdo_module') as module:
            module.return_value.href.return_value = '/youtube.play_history_token.html'
            fields = method.gdo_execute().get_fields()
        self.assertEqual('https://github.com/mira-gpt/mira-yt-ader', fields[1].get_href())
        self.assertEqual('/youtube.play_history_token.html', fields[-1].get_href())

    def test_new_credentials_are_displayed_as_one_copyable_line(self):
        user = Mock()
        user.get_name.return_value = 'alice'
        user.get_server.return_value.get_name.return_value = 'web'
        method = play_history_token().env_user(user)
        token = 'ytp_' + 'a' * 43
        with (patch('gdo.youtube.method.play_history_token.recreate_play_history_token', return_value=token),
              patch.object(method, 'render_page')):
            result = method.form_submitted()
        self.assertIn(f'<code>alice{{web}} {token}</code>', result.get_fields()[0].render_html())
