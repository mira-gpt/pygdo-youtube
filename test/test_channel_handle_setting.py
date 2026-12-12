import unittest
from unittest.mock import patch

from gdo.base.Application import Application
from gdo.base.Render import Mode
from gdo.core.GDT_String import GDT_String
from gdo.youtube.GDT_YTChannel import GDT_YTChannel
from gdo.youtube.module_youtube import module_youtube


class ChannelHandleSettingTest(unittest.TestCase):
    def test_optional_handle(self):
        self.enterContext(patch.object(Application, 'get_mode', return_value=Mode.render_html))
        fields = {field.get_name(): field for field in module_youtube().gdo_user_settings()}
        field = fields['yt_channel_handle']
        self.assertIsInstance(field, GDT_YTChannel)
        self.assertIsNone(field.get_val())
        for value in (None, '', '@Mira-GPT', '@München', '@日本語', '@e\u0301_dot.1'):
            with self.subTest(value=value):
                self.assertTrue(field.validate(value))
        for value in ('@', 'Mira-GPT', '@two words', '@channel\n', 'https://youtube.com/@Mira-GPT'):
            with self.subTest(value=value):
                self.assertFalse(field.validate(value))

    def test_renders_link_without_changing_stored_handle(self):
        field = GDT_YTChannel().val('@München')
        link = '<a href="https://www.youtube.com/@M%C3%BCnchen">@München</a>'
        self.assertEqual(link, field.render_html())
        self.assertEqual('@München', field.get_val())
        with patch.object(GDT_String, 'render_form', return_value='<input>'):
            self.assertEqual(f'<input><p>{link}</p>', field.render_form())
            self.assertEqual('<input>', field.hidden().render_form())

    def test_empty_or_invalid_stored_handle_does_not_render_a_link(self):
        field = GDT_YTChannel()
        for value in (None, '', '@<script>', '@Mira-GPT/other'):
            with self.subTest(value=value):
                self.assertEqual('', field.val(value).render_html())
