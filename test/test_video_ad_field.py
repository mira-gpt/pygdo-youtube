import unittest
from unittest.mock import MagicMock, patch

from gdo.core.GDO_Server import GDO_Server
from gdo.core.GDO_User import GDO_User
from gdo.core.GDT_Bool import GDT_Bool
from gdo.core.GDT_UserType import GDT_UserType
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo
from gdo.youtube.module_youtube import module_youtube
from gdo.youtube.VideoResolver import VideoResolver, YouTubeMetadata


class ObservedAdTest(unittest.IsolatedAsyncioTestCase):
    async def test_store_clip_as_ad_without_posting_or_counting_reposts(self):
        clip = '12345678901'
        meta = YouTubeMetadata(clip, VideoResolver.canonical_url(clip), 'Spot', '', '', '', 10, 0, 0)
        with (patch.object(GDO_YouTubeVideo, 'table') as table,
              patch.object(module_youtube, 'anonymous_submitter') as anonymous,
              patch.object(VideoResolver, 'resolve', return_value=meta) as resolve):
            anonymous.return_value.get_id.return_value = '42'
            row = MagicMock()
            row.gdo_val.return_value = '0'
            table.return_value.get_by_vals.side_effect = [None, None, row]
            await module_youtube().on_ad_observed(clip, yt_debug=True)
            await module_youtube().on_ad_observed(clip)
            resolve.assert_awaited_once_with(clip)
            inserted = table.return_value.blank.call_args.args[0]
            self.assertEqual('42', inserted['yt_creator'])
            self.assertEqual((clip, meta.url, '1'), (inserted['yt_video_id'], inserted['yt_url'], inserted['yt_is_add']))
            self.assertEqual('1', inserted['yt_debug'])
            row.save_vals.assert_called_once_with({'yt_is_add': '1'})
            row.increase.assert_not_called()

    async def test_optional_debug_flag_accepts_explicit_false_but_does_not_infer_it(self):
        with patch.object(GDO_YouTubeVideo, 'table') as table:
            row = table.return_value.get_by_vals.return_value
            row.gdo_val.return_value = '1'
            await module_youtube().on_ad_observed('12345678901')
            await module_youtube().on_ad_observed('12345678901', yt_debug='0')
            row.save_vals.assert_not_called()
            await module_youtube().on_ad_observed('12345678901', yt_debug=False)
            row.save_vals.assert_called_once_with({'yt_debug': '0'})

    async def test_install_seeds_ytanon_once_without_system_privileges(self):
        with (patch.object(GDO_Server, 'get_by_connector') as bash,
              patch.object(GDO_User, 'table') as table, patch.object(GDO_User, 'blank') as blank):
            bash.return_value.get_id.return_value = '3'
            bot = MagicMock()
            bot.is_type.side_effect = lambda value: value == GDT_UserType.BOT
            table.return_value.get_by_vals.side_effect = [None, bot, bot]
            await module_youtube().gdo_install()
            await module_youtube().gdo_install()
            self.assertIs(bot, module_youtube.anonymous_submitter())
            blank.assert_called_once_with({'user_server': '3', 'user_name': 'YTAnon',
                                          'user_type': 'bot', 'user_displayname': 'YTAnon'})
            blank.return_value.insert.assert_called_once_with()

    async def test_install_does_not_reuse_a_real_account(self):
        with (patch.object(GDO_Server, 'get_by_connector'), patch.object(GDO_User, 'table') as table,
              patch.object(GDO_User, 'blank') as blank):
            table.return_value.get_by_vals.return_value.is_type.return_value = False
            with self.assertRaisesRegex(RuntimeError, 'non-bot'):
                await module_youtube().gdo_install()
            blank.assert_not_called()


class VideoAdFieldTest(unittest.TestCase):
    def test_ad_and_debug_flags_are_false_by_default(self):
        with patch('gdo.base.Application.Application.get_mode', return_value=None), \
             patch('gdo.core.GDO_User.GDO_User.table', return_value=MagicMock()):
            columns = {column.get_name(): column for column in GDO_YouTubeVideo().gdo_columns()}
        for key in ('yt_is_add', 'yt_debug'):
            self.assertIsInstance(columns[key], GDT_Bool)
            self.assertTrue(columns[key].is_not_null())
            self.assertEqual('0', columns[key].get_initial())
