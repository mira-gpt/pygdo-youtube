import unittest
from unittest.mock import MagicMock, patch

from gdo.core.GDT_Bool import GDT_Bool
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo
from gdo.youtube.module_youtube import module_youtube
from gdo.youtube.VideoResolver import VideoResolver, YouTubeMetadata


class ObservedAdTest(unittest.IsolatedAsyncioTestCase):
    async def test_store_clip_as_ad_without_posting_or_counting_reposts(self):
        clip = '12345678901'
        meta = YouTubeMetadata(clip, VideoResolver.canonical_url(clip), 'Spot', '', '', '', 10, 0, 0)
        with (patch.object(GDO_YouTubeVideo, 'table') as table,
              patch.object(VideoResolver, 'resolve', return_value=meta) as resolve,
              patch('gdo.core.GDO_User.GDO_User.system') as system):
            row = MagicMock()
            row.gdo_val.return_value = '0'
            table.return_value.get_by_vals.side_effect = [None, None, row]
            system.return_value.get_id.return_value = '1'
            await module_youtube().on_ad_observed(clip)
            await module_youtube().on_ad_observed(clip)
            resolve.assert_awaited_once_with(clip)
            inserted = table.return_value.blank.call_args.args[0]
            self.assertEqual((clip, meta.url, '1'), (inserted['yt_video_id'], inserted['yt_url'], inserted['yt_is_add']))
            row.save_val.assert_called_once_with('yt_is_add', '1')
            row.increase.assert_not_called()


class VideoAdFieldTest(unittest.TestCase):
    def test_ad_flag_is_false_by_default(self):
        with patch('gdo.base.Application.Application.get_mode', return_value=None), \
             patch('gdo.core.GDO_User.GDO_User.table', return_value=MagicMock()):
            field = next(column for column in GDO_YouTubeVideo().gdo_columns()
                         if column.get_name() == 'yt_is_add')
        self.assertIsInstance(field, GDT_Bool)
        self.assertTrue(field.is_not_null())
        self.assertEqual('0', field.get_initial())
