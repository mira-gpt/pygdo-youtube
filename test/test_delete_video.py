from unittest import TestCase
from unittest.mock import Mock, patch

from gdo.base.Application import Application
from gdo.base.ParseArgs import ParseArgs
from gdo.base.Render import Mode
from gdo.form.GDT_CSRF import GDT_CSRF
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo
from gdo.youtube.method.delete import delete


class DeleteVideoTest(TestCase):
    def setUp(self):
        self.enterContext(patch.object(Application, 'get_mode', return_value=Mode.render_html))
        self.enterContext(patch.object(Application, 'IS_HTTP', True))
        self.enterContext(patch.object(Application, 'current_href', return_value='/youtube.delete.12.html'))
        self.enterContext(patch.object(Application, 'status'))
        self.header = self.enterContext(patch.object(Application, 'header'))
        self.verb = self.enterContext(patch.object(Application, 'get_request_method', return_value='GET'))
        self.user = Mock(is_authenticated=Mock(return_value=True), is_staff=Mock(return_value=True))
        self.row = Mock(get_id=Mock(return_value='12'), render_name=Mock(return_value='A clip'))
        self.table = self.enterContext(patch.object(GDO_YouTubeVideo, 'table')).return_value
        self.table.get_by_id.return_value = self.row

    def method(self):
        method = delete().env_user(self.user)
        args = ParseArgs()
        args.add_path_vars('/youtube.delete.12.html')
        args.resolve_web_path_args(method)
        args.add_post_vars({'submit': ['1'], 'csrf': ['test']})
        return method.args(args)

    def test_staff_get_only_shows_confirmation_and_non_staff_cannot_delete(self):
        with patch.object(GDT_CSRF, 'validate') as csrf:
            form = self.method().gdo_execute()
            self.assertIsInstance(form.get_field('csrf'), GDT_CSRF)
            self.row.delete.assert_not_called()
            csrf.assert_not_called()
        self.table.get_by_id.reset_mock()
        self.verb.return_value = 'POST'
        self.user.is_staff.return_value = False
        self.method().gdo_execute()
        self.table.get_by_id.assert_not_called()
        self.row.delete.assert_not_called()

    def test_staff_post_checks_csrf_and_deletes_from_the_correct_listing(self):
        self.verb.return_value = 'POST'
        method = self.method()
        with patch.object(GDT_CSRF, 'validate', return_value=False), patch.object(method, 'form_invalid') as invalid:
            method.gdo_execute()
            invalid.assert_called_once_with()
        self.row.delete.assert_not_called()
        for flag, destination in (('0', 'videos'), ('1', 'ads')):
            self.row.gdo_val.return_value = flag
            self.row.delete.reset_mock()
            with patch.object(GDT_CSRF, 'validate', return_value=True) as csrf:
                self.method().gdo_execute()
                csrf.assert_called_once_with('test')
            self.row.delete.assert_called_once_with()
            self.assertTrue(self.header.call_args.args[1].startswith(f'/youtube.{destination}.html'))

    def test_staff_delete_link_follows_voting_in_the_card_footer(self):
        row = GDO_YouTubeVideo()
        with patch.object(row, 'is_persisted', return_value=True), \
             patch.object(row, 'get_id', return_value='12'), \
             patch.object(row, 'column'), patch.object(row, 'gdo_val'), \
             patch.object(row, 'playlist_button', return_value='<form>Playlist</form>'), \
             patch.object(row, 'get_votes_total', return_value=2), \
             patch.object(row, 'get_votes_score', return_value=3.0), \
             patch.object(row, 'gdo_votes_table', return_value=Mock(gdo_max_vote_score=Mock(return_value=4))), \
             patch.object(Application, 'get_current_user', return_value=self.user), \
             patch('gdo.youtube.GDO_YouTubeVideo.GDT_Card') as card, \
             patch('gdo.youtube.GDO_YouTubeVideo.GDT_VoteButtons') as vote:
            vote.return_value.render_html.return_value = '<form></form>'
            footer = card.return_value.gdo.return_value.get_footer.return_value
            row.render_card()
            self.assertEqual(3, footer.add_field.call_count)
            self.assertIn('<span data-vote-outcome>3.0/4.0</span>', footer.add_field.call_args_list[0].args[0].render_html())
            self.assertTrue(footer.add_field.call_args.args[0].get_href().startswith('/youtube.delete.12.html'))
            footer.reset_mock()
            self.user.is_staff.return_value = False
            row.render_card()
            self.assertEqual(2, footer.add_field.call_count)
