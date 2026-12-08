from unittest import TestCase
from unittest.mock import Mock, patch

from gdo.base.Application import Application
from gdo.base.ParseArgs import ParseArgs
from gdo.base.Render import Mode
from gdo.form.GDT_CSRF import GDT_CSRF
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo
from gdo.youtube.GDO_YTMySong import GDO_YTMySong
from gdo.youtube.method.playlist_add import playlist_add


class PlaylistAddTest(TestCase):
    def setUp(self):
        self.enterContext(patch.object(Application, 'IS_HTTP', True))
        self.enterContext(patch.object(Application, 'get_mode', return_value=Mode.render_html))
        self.enterContext(patch.object(Application, 'current_href', return_value='/youtube.playlist_add.12.html'))
        self.enterContext(patch.object(Application, 'status'))
        self.header = self.enterContext(patch.object(Application, 'header'))
        self.verb = self.enterContext(patch.object(Application, 'get_request_method', return_value='POST'))
        self.user = Mock(is_deleted=Mock(return_value=False))

    def method(self):
        method = playlist_add().env_user(self.user)
        args = ParseArgs()
        args.add_path_vars('/youtube.playlist_add.12.html')
        args.resolve_web_path_args(method)
        args.add_post_vars({'submit': ['1'], 'csrf': ['test'], 'uid': ['999']})
        return method.args(args)

    def test_card_has_a_post_button_only_for_signed_in_users(self):
        video = GDO_YouTubeVideo().my_id('12')
        with (patch.object(Application, 'storage', return_value={}),
              patch.object(GDT_CSRF, 'generate_token', return_value='test') as mint):
            output = video.playlist_button(self.user)
            self.assertIn('method="post" action="/youtube.playlist_add.12.html', output)
            self.assertIn('name="csrf" value="test"', output)
            self.assertIn('name="submit" value="1"', output)
            video.playlist_button(self.user)
            mint.assert_called_once_with()
            self.user.is_authenticated.return_value = False
            self.assertEqual('', video.playlist_button(self.user))

    def test_only_valid_post_adds_the_public_video_to_the_session_user(self):
        video = Mock()
        with (patch.object(GDO_YouTubeVideo, 'table') as table,
              patch.object(GDO_YTMySong, 'record') as record,
              patch.object(GDT_CSRF, 'validate', return_value=False) as csrf):
            table.return_value.get_by_id.return_value = video
            self.verb.return_value = 'GET'
            self.method().gdo_execute()
            self.verb.return_value = 'POST'
            method = self.method()
            with patch.object(method, 'form_invalid') as invalid:
                method.gdo_execute()
                invalid.assert_called_once_with()
            record.assert_not_called()
            csrf.return_value = True
            video.is_public.return_value = False
            self.method().gdo_execute()
            record.assert_not_called()
            video.is_public.return_value = True
            self.method().gdo_execute()
            table.return_value.get_by_id.assert_called_with('12')
            record.assert_called_once_with(self.user, video)
            self.assertTrue(self.header.call_args.args[1].startswith('/youtube.my_songs.html'))
