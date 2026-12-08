import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from gdo.base.Application import Application
from gdo.base.ParseArgs import ParseArgs
from gdo.base.Render import Mode
from gdo.core.GDO_User import GDO_User
from gdo.form.GDT_CSRF import GDT_CSRF
from gdo.form.MethodForm import MethodForm
from gdo.youtube.AdDebug import MAX_DEBUG_LENGTH, ad_video_id
from gdo.youtube.method.ads import ads
from gdo.youtube.method.adtracked import _DebugInput, adtracked
from gdo.youtube.module_youtube import module_youtube


AD = 'aLGBKqODZZg'
CONTENT = 'Zi16o7cgNa8'


class AdDebugTest(unittest.TestCase):
    def test_extracts_only_the_ad_id(self):
        self.assertEqual(AD, ad_video_id(json.dumps({
            'addocid': AD, 'addebug_videoId': AD, 'adcontent_v': CONTENT,
            'docid': CONTENT, 'debug_videoId': CONTENT, 'extra': '<ignored>',
        })))
        for field in ('addocid', 'addebug_videoId'):
            self.assertEqual(AD, ad_video_id(json.dumps({field: AD})))

    def test_rejects_bad_or_ambiguous_reports(self):
        for raw in ('!', '[]', '{}', json.dumps({'docid': CONTENT}),
                    json.dumps({'addocid': AD, 'addebug_videoId': CONTENT}),
                    json.dumps({'addocid': AD, 'debug_videoId': AD}),
                    json.dumps({'addocid': f'https://youtu.be/{AD}'}),
                    json.dumps({'addocid': AD, 'addebug_videoId': False}),
                    f'{{"addocid":"{AD}","addocid":"{CONTENT}"}}', ' ' * (MAX_DEBUG_LENGTH + 1)):
            with self.subTest(raw=raw[:90]), self.assertRaises(ValueError):
                ad_video_id(raw)


class AdTrackedMethodTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        Application.mode(Mode.render_html)
        self.method = adtracked()
        self.method._env_user = MagicMock()
        self.method.param_val = MagicMock(return_value=json.dumps({'addocid': AD, 'extra': 'unrelated'}))
        self.method.clear_form = MagicMock()
        self.method.msg = MagicMock()
        self.method.render_page = MagicMock()

    async def test_only_clip_is_given_to_catalog(self):
        with patch.object(module_youtube, 'instance') as module:
            module.return_value.on_ad_observed = AsyncMock()
            await self.method.form_submitted()
            module.return_value.on_ad_observed.assert_awaited_once_with(AD, submitter=self.method._env_user,
                                                                       yt_debug=True)
        self.method.clear_form.assert_called_once_with()
        self.method.msg.assert_called_once_with('msg_youtube_adtracked', (AD,))

    async def test_bad_payload_is_cleared_without_catalog_write(self):
        self.method.param_val.return_value = '{invalid}'
        self.method.err = MagicMock()
        with patch.object(module_youtube, 'instance') as module, patch.object(Application, 'status') as status:
            await self.method.form_submitted()
            module.assert_not_called()
        status.assert_called_once_with('409 Conflict')
        self.method.clear_form.assert_called_once_with()
        self.method.err.assert_called_once_with('err_youtube_adtracked_debug')
        self.assertEqual('', _DebugInput('debug_info').val('<sensitive>').html_value())

    def test_staff_web_post_only(self):
        self.assertEqual('staff', self.method.gdo_user_permission())
        self.assertEqual('', self.method.gdo_trigger())
        user = self.method._env_user
        user.is_authenticated.return_value = True
        user.is_staff.return_value = True
        with patch.object(Application, 'IS_HTTP', True), patch.object(Application, 'status'), \
                patch.object(Application, 'get_request_method', return_value='GET') as verb, \
                patch.object(MethodForm, 'gdo_execute') as submit:
            self.method.gdo_execute()
            submit.assert_not_called()
            verb.return_value = 'POST'
            user.is_staff.return_value = False
            self.method.gdo_execute()
            submit.assert_not_called()
            user.is_staff.return_value = True
            self.method.gdo_execute()
            submit.assert_called_once_with()

    def test_expired_csrf_is_reported_separately_from_invalid_debug_json(self):
        args = ParseArgs().add_post_vars({
            'debug_info': [json.dumps({'addocid': AD})], 'csrf': ['old-token'], 'submit': ['Submit'],
        })
        self.method.args(args)
        self.method.clear_form = MethodForm.clear_form.__get__(self.method)
        self.method.err = MagicMock()
        with (patch.object(Application, 'IS_HTTP', True),
              patch.object(Application, 'get_request_method', return_value='POST'),
              patch.object(Application, 'current_href', return_value='/youtube.adtracked.html'),
              patch.object(Application, 'is_unit_test', return_value=False),
              patch.object(Application, 'status') as status,
              patch.object(GDO_User, 'current', return_value=self.method._env_user),
              patch.object(GDT_CSRF, 'get_storage', return_value=[]),
              patch.object(self.method, 'href', return_value='/youtube.adtracked.html'),
              patch.object(module_youtube, 'instance') as module):
            self.method.gdo_execute()
        status.assert_called_once_with('403 Forbidden')
        self.method.err.assert_called_once_with('err_youtube_adtracked_csrf')
        module.assert_not_called()
        self.assertNotIn('debug_info', args.args)

    def test_ads_overview_link_is_staff_only(self):
        method = ads()
        method._env_http = True
        method._env_user = MagicMock()
        method._env_user.is_authenticated.return_value = True
        with patch.object(ads, 'get_table') as table, patch.object(ads, 'gdo_module') as module, \
                patch.object(ads, 'gdo_paginated', return_value=False):
            method._env_user.is_staff.return_value = False
            module.return_value.href.side_effect = lambda name: f'/youtube.{name}.html'
            help_link, page = method.gdo_execute().get_fields()
            self.assertEqual('/youtube.how_to.html', help_link.get_href())
            self.assertIs(table.return_value, page)
            method._env_user.is_staff.return_value = True
            link, page = method.gdo_execute().get_fields()
            self.assertEqual('/youtube.adtracked.html', link.get_href())
            self.assertIs(table.return_value, page.get_fields()[1])
