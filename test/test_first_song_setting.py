import unittest

from gdo.net.GDT_Url import GDT_Url
from gdo.youtube.module_youtube import module_youtube


class FirstSongSettingTest(unittest.TestCase):
    def test_optional_external_song_url(self):
        field, = module_youtube().gdo_user_settings()
        self.assertIsInstance(field, GDT_Url)
        self.assertEqual('yt_my_first_song', field.get_name())
        self.assertTrue(field.validate(None))
        self.assertTrue(field.validate('https://youtu.be/abcdefghijk'))
        self.assertFalse(field.validate('javascript:alert(1)'))
