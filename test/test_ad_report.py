import json
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from gdo.base.Application import Application
from gdo.base.Cache import Cache
from gdo.youtube.GDO_YouTubeAdPlacement import GDO_YouTubeAdPlacement
from gdo.youtube.GDO_YTMySong import GDO_YTMySong
from gdo.youtube.method.ad_report import ad_report, parse_report
from gdo.youtube.module_youtube import module_youtube


AD = 'J-FB1tP2Npo'
VIDEO = 'ny2yqpCKDkc'


class AdReportTest(IsolatedAsyncioTestCase):
    def test_strict_allowlist_and_ignored_legacy_flag(self):
        body = {'ad_id': AD, 'video_id': VIDEO}
        self.assertEqual((AD, VIDEO, None), parse_report(json.dumps(body).encode()))
        for flag in (True, False):
            self.assertEqual((AD, VIDEO, None), parse_report(json.dumps(dict(body, yt_debug=flag)).encode()))
        for rejected in (dict(body, yt_debug='true'), dict(body, yt_debug=None),
                         dict(body, video_id=AD), dict(body, raw_debug='private'), dict(body, user_name=None)):
            with self.assertRaises(ValueError):
                parse_report(json.dumps(rejected).encode())
        with self.assertRaises(ValueError):
            parse_report(b'{"ad_id":"J-FB1tP2Npo","ad_id":"J-FB1tP2Npo","video_id":"ny2yqpCKDkc"}')

    async def test_only_enabled_https_post_with_budget_reaches_catalog(self):
        raw = json.dumps({'ad_id': AD, 'video_id': VIDEO, 'yt_debug': True}).encode()
        module = Mock()
        ad = Mock(gdo_val=Mock(return_value='1'))
        video = Mock()
        module.on_ad_observed = AsyncMock(return_value=ad)
        module.store_video = AsyncMock(return_value=(video, True))
        redis = Mock()
        env = {'pygdo.raw_body': raw, 'CONTENT_TYPE': 'application/json'}
        with (patch.object(Application, 'IS_HTTP', True),
              patch.object(Application, 'is_tls', return_value=True),
              patch.object(Application, 'get_mode', return_value=None),
              patch.object(Application, 'get_request_method', return_value='POST') as verb,
              patch.object(Application, 'header'),
              patch.object(Application, 'environ', side_effect=env.get),
              patch.object(Application, 'get_client_header', return_value=None),
              patch.object(Cache, 'RCACHE', redis),
              patch.object(GDO_YouTubeAdPlacement, 'record') as record,
              patch.object(GDO_YTMySong, 'record') as playlist,
              patch.object(module_youtube, 'instance', return_value=module)):
            method = ad_report()
            module.get_config_value.return_value = False
            self.assertTrue((await method.gdo_execute()).status.startswith('503'))
            redis.eval.assert_not_called()
            module.get_config_value.return_value = True
            verb.return_value = 'GET'
            self.assertTrue((await method.gdo_execute()).status.startswith('405'))
            verb.return_value = 'POST'
            redis.eval.return_value = 0
            self.assertTrue((await method.gdo_execute()).status.startswith('429'))
            module.on_ad_observed.assert_not_awaited()
            redis.eval.return_value = 1
            self.assertEqual(b'{"status":"accepted"}', (await method.gdo_execute()).body)
            record.assert_called_once_with(ad, video)
            playlist.assert_not_called()
        module.on_ad_observed.assert_awaited_once_with(
            AD, submitter=module.anonymous_submitter.return_value, from_extension=True)
        module.store_video.assert_awaited_once_with(VIDEO, extension_submitter=module.anonymous_submitter.return_value)

    async def test_identified_report_requires_matching_credentials_and_adds_both_videos(self):
        body = {'ad_id': AD, 'video_id': VIDEO, 'user_name': 'alice{web}'}
        env = {'pygdo.raw_body': json.dumps(body).encode(), 'CONTENT_TYPE': 'application/json',
               'HTTP_X_YT_TOKEN': 'test-token'}
        module = Mock()
        ad = Mock(gdo_val=Mock(return_value='1'))
        video, alice = Mock(), Mock()
        module.on_ad_observed = AsyncMock(return_value=ad)
        module.store_video = AsyncMock(return_value=(video, True))
        with (patch.object(Application, 'IS_HTTP', True),
              patch.object(Application, 'is_tls', return_value=True),
              patch.object(Application, 'get_mode', return_value=None),
              patch.object(Application, 'get_request_method', return_value='POST'),
              patch.object(Application, 'header'),
              patch.object(Application, 'environ', side_effect=env.get),
              patch.object(Cache, 'RCACHE', Mock()),
              patch.object(GDO_YouTubeAdPlacement, 'record'),
              patch.object(GDO_YTMySong, 'record') as playlist,
              patch.object(module_youtube, 'instance', return_value=module),
              patch('gdo.youtube.method.ad_report.authenticate_play_history_token', return_value=None) as auth):
            method = ad_report()
            self.assertTrue((await method.gdo_execute()).status.startswith('401'))
            auth.assert_called_once_with('alice{web}', 'test-token')
            module.anonymous_submitter.assert_not_called()
            module.on_ad_observed.assert_not_awaited()
            playlist.assert_not_called()
            auth.return_value = alice
            self.assertEqual(b'{"status":"accepted"}', (await method.gdo_execute()).body)
            module.on_ad_observed.assert_awaited_once_with(AD, submitter=alice, from_extension=True)
            module.store_video.assert_awaited_once_with(VIDEO, extension_submitter=alice)
            self.assertEqual([(alice, ad), (alice, video)], [call.args for call in playlist.call_args_list])

    def test_existing_pair_does_not_insert_again(self):
        ad, video = Mock(get_id=Mock(return_value='12')), Mock(get_id=Mock(return_value='42'))
        with patch.object(GDO_YouTubeAdPlacement, 'table') as table, \
                patch.object(GDO_YouTubeAdPlacement, 'blank') as blank:
            table.return_value.get_by_id.side_effect = [None, object()]
            GDO_YouTubeAdPlacement.record(ad, video)
            GDO_YouTubeAdPlacement.record(ad, video)
            blank.assert_called_once_with({'placement_ad': '12', 'placement_video': '42'})
            blank.return_value.insert.assert_called_once_with()
