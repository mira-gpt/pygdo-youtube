import unittest
from unittest.mock import AsyncMock, patch

from gdo.youtube.VideoResolver import VideoResolver
from gdo.youtube.GDO_YouTubeAbo import GDO_YouTubeAbo
from gdo.youtube.module_youtube import module_youtube


class VideoResolverTest(unittest.TestCase):
    def test_extracts_common_youtube_urls(self):
        video_id = 'dQw4w9WgXcQ'
        urls = [
            f'https://www.youtube.com/watch?v={video_id}',
            f'https://youtu.be/{video_id}?feature=share',
            f'https://www.youtube.com/shorts/{video_id}',
            f'https://www.youtube.com/live/{video_id}',
            f'https://www.youtube.com/embed/{video_id}',
        ]
        for url in urls:
            self.assertEqual(video_id, VideoResolver.video_id(url))

    def test_rejects_non_youtube_and_invalid_ids(self):
        self.assertIsNone(VideoResolver.video_id('https://example.com/watch?v=dQw4w9WgXcQ'))
        with self.assertRaises(ValueError):
            VideoResolver.canonical_url('nope')

    def test_canonical_url_uses_the_short_youtu_be_host(self):
        self.assertEqual('https://youtu.be/dQw4w9WgXcQ', VideoResolver.canonical_url('dQw4w9WgXcQ'))

    def test_rejects_titles_made_only_from_whitespace_or_unicode_fillers(self):
        for title in ('', '   ', '\u200b\u2060', '\u3164' * 8, '\u2800' * 8):
            self.assertFalse(VideoResolver.has_displayable_title(title))
        self.assertTrue(VideoResolver.has_displayable_title('Actual title'))

    def test_canonicalize_text_url_preserves_words_and_removes_parameters(self):
        self.assertEqual(
            'Watch https://youtu.be/dQw4w9WgXcQ please.',
            VideoResolver.canonicalize_text_url(
                'Watch https://www.youtube.com/watch?v=dQw4w9WgXcQ&pp=tracking please.'))

    def test_extracts_player_response_counts(self):
        document = 'prefix ytInitialPlayerResponse = {"videoDetails":{"lengthSeconds":"303","viewCount":"42"},"microformat":{"playerMicroformatRenderer":{"likeCount":"7"}}}; suffix'
        data = VideoResolver._player_response(document)
        self.assertEqual('303', data['videoDetails']['lengthSeconds'])
        self.assertEqual(42, VideoResolver._number(data['videoDetails']['viewCount']))
        self.assertEqual(7, VideoResolver._number(data['microformat']['playerMicroformatRenderer']['likeCount']))

    def test_prefers_full_description_over_truncated_preview(self):
        document = (
            '<meta property="og:title" content="Test">'
            '<meta property="og:description" content="Only a preview...">'
            '<script>ytInitialPlayerResponse = {"videoDetails":{"shortDescription":'
            '"The full text, including its ending."}};</script>'
        )
        with patch.object(VideoResolver, '_get', return_value=document):
            self.assertEqual('The full text, including its ending.',
                             VideoResolver.resolve_sync('dQw4w9WgXcQ').description)

    def test_announcement_uses_the_short_like_prompt(self):
        class Video:
            def gdo_val(self, field):
                return {'yt_duration': 151, 'yt_views': 29414845, 'yt_likes': 216809}.get(field)

            def get_id(self):
                return 35

            def render_name(self):
                return 'Touch The Sky'

        with patch('gdo.youtube.module_youtube.Render.bold', side_effect=lambda text, mode: text):
            text = module_youtube.render_announcement(Video())

        self.assertEqual(
            'YouTube #35: Touch The Sky - 2:31 - 216,809 YouTube likes - 29,414,845 views - Like with $ytl 35',
            text,
        )

    def test_announcement_url_appends_the_complete_original_message_last(self):
        class Video:
            def gdo_val(self, field):
                return {'yt_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'}.get(field)

        self.assertEqual(
            'You should watch this: https://youtu.be/dQw4w9WgXcQ',
            GDO_YouTubeAbo.render_announcement_url(
                Video(), 'You should watch this: https://www.youtube.com/watch?v=dQw4w9WgXcQ'))

    def test_announcement_modes_handle_duplicate_shares(self):
        self.assertTrue(module_youtube.should_announce(True, 'multiple'))
        self.assertTrue(module_youtube.should_announce(False, 'multiple'))
        self.assertTrue(module_youtube.should_announce(True, 'once'))
        self.assertFalse(module_youtube.should_announce(False, 'once'))
        self.assertFalse(module_youtube.should_announce(True, 'never'))

    def test_channel_announcement_mode_uses_the_enum_key(self):
        class Message:
            _message = 'https://youtu.be/dQw4w9WgXcQ'
            _env_channel = object()
            _env_user = object()

            def get_trigger(self):
                return '$'

        class ChannelConfig:
            def env_copy(self, message):
                return self

            def get_config_channel_value(self, key):
                if key == 'yt_peek':
                    return True
                raise AssertionError(f'Enum {key} must be read as its raw key.')

            def get_config_channel_val(self, key):
                if key != 'yt_announce':
                    raise AssertionError(f'Unexpected raw enum {key}.')
                return 'once'

        module = module_youtube()
        module.store_video = AsyncMock(return_value=(object(), False))
        with patch('gdo.youtube.method.videos.videos', return_value=ChannelConfig()), \
             patch.object(GDO_YouTubeAbo, 'announce', new_callable=AsyncMock) as announce:
            import asyncio
            asyncio.run(module.on_new_message(Message()))
        announce.assert_not_awaited()

    def test_invisible_title_is_not_announced(self):
        class Message:
            _message = 'https://youtu.be/dQw4w9WgXcQ'
            _env_channel = object()
            _env_user = object()

            def get_trigger(self):
                return '$'

        class ChannelConfig:
            def env_copy(self, message):
                return self

            def get_config_channel_value(self, key):
                return True

            def get_config_channel_val(self, key):
                return 'once'

        class Video:
            def gdo_val(self, field):
                return '\u3164' * 8 if field == 'yt_title' else None

        module = module_youtube()
        module.store_video = AsyncMock(return_value=(Video(), True))
        with patch('gdo.youtube.method.videos.videos', return_value=ChannelConfig()), \
             patch.object(GDO_YouTubeAbo, 'announce', new_callable=AsyncMock) as announce:
            import asyncio
            asyncio.run(module.on_new_message(Message()))
        announce.assert_not_awaited()
