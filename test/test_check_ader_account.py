from unittest import TestCase
from unittest.mock import patch

from gdo.base.Application import Application
from gdo.youtube.method.check_ader_account import check_ader_account


class CheckAderAccountTest(TestCase):
    def test_https_post_validates_only_one_username_and_the_token_header(self):
        env = {'pygdo.raw_body': b'{"user_name":"alice{web}"}', 'CONTENT_TYPE': 'application/json',
               'HTTP_X_YT_TOKEN': 'test-token'}
        method = check_ader_account()
        with (patch.object(Application, 'IS_HTTP', True),
              patch.object(Application, 'is_tls', return_value=False) as tls,
              patch.object(Application, 'get_request_method', return_value='GET') as verb,
              patch.object(Application, 'header') as header,
              patch.object(Application, 'environ', side_effect=env.get),
              patch('gdo.youtube.method.check_ader_account.extension_budget', return_value=False) as budget,
              patch('gdo.youtube.method.check_ader_account.authenticate_play_history_token', return_value=None) as verify):
            self.assertTrue(method.gdo_execute().status.startswith('403'))
            tls.return_value = True
            self.assertTrue(method.gdo_execute().status.startswith('405'))
            verb.return_value = 'POST'
            raw = env['pygdo.raw_body']
            for bad in (b'{"user_name":"alice","user_name":"bob"}', b'[{"user_name":"alice"}]',
                        b'{"user_name":"alice","ad_id":"abcdef"}'):
                env['pygdo.raw_body'] = bad
                self.assertTrue(method.gdo_execute().status.startswith('409'))
            env['pygdo.raw_body'] = raw
            self.assertTrue(method.gdo_execute().status.startswith('429'))
            verify.assert_not_called()
            budget.return_value = True
            self.assertTrue(method.gdo_execute().status.startswith('401'))
            verify.assert_called_once_with('alice{web}', 'test-token')
            verify.return_value = object()
            self.assertEqual(b'{"status":"verified"}', method.gdo_execute().body)
            header.assert_any_call('Cache-Control', 'no-store')
