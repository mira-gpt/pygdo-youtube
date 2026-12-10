import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from gdo.base.Application import Application
from gdo.base.Query import Query
from gdo.base.Render import Mode
from gdo.table.GDT_PageMenu import GDT_PageMenu
from gdo.table.GDT_Search import GDT_Search
from gdo.youtube.method.ads import ads
from gdo.youtube.method.videos import videos
from gdo.ui.IconUTF8 import IconUTF8


class TestVideoLists(unittest.TestCase):
    def test_each_list_filters_its_own_kind(self):
        for method, expected in ((videos, 'yt_is_add=0 AND yt_times_added>0'), (ads, 'yt_is_add=1')):
            query = MagicMock()
            table = MagicMock()
            table.select.return_value = query
            with self.subTest(method=method), patch.object(method, 'gdo_table', return_value=table):
                method.gdo_table_query(object.__new__(method))
            query.where.assert_called_once_with(expected)

    def test_ad_trigger_does_not_override_subscription(self):
        self.assertEqual('ytads', ads.gdo_trig())
        self.assertEqual('yt', videos.gdo_trig())

    def test_ads_cards_enable_search_not_column_filters(self):
        method = object.__new__(ads)
        self.assertTrue(method.gdo_searched())
        self.assertFalse(method.gdo_filtered())

    def test_search_is_scoped_to_ads_for_results_and_count(self):
        method = object.__new__(ads)
        method.gdo_table = MagicMock()
        queries = []

        def select():
            query = Query().select()
            query.exec = MagicMock()
            query.exec.return_value.fetch_val.return_value = 30
            queries.append(query)
            return query

        method.gdo_table.return_value.select.side_effect = select
        method.gdo_table.return_value.columns.return_value = {}
        method.gdo_table.return_value._vals = {}
        method.gdo_table.return_value._values = {}
        method.table_order_field = MagicMock()
        method.table_paginate_field = MagicMock()
        method.gdo_paginate_size = MagicMock(return_value=10)
        with patch.object(Application, 'get_mode', return_value=Mode.render_html):
            method.table_search_field = MagicMock(return_value=GDT_Search('s').val('spring'))
            method.get_table_result()
            self.assertEqual(30, method.get_num_results())
        for query in queries:
            self.assertEqual("(yt_is_add=1) AND (yt_title LIKE '%spring%' OR yt_description LIKE '%spring%')",
                             query._where)
        self.assertEqual('COUNT(*)', queries[1]._columns)
        method.table_paginate_field.return_value.paginate_query.assert_called_once_with(queries[0], 10)

    def test_ads_pagination_keeps_search_and_language(self):
        method = object.__new__(ads)
        method.table_paginate_field = MagicMock()
        method.table_paginate_field.return_value.get_name.return_value = 'page'
        method.get_num_results = MagicMock(return_value=30)
        method.get_page_num = MagicMock(return_value=1)
        method.gdo_paginate_size = MagicMock(return_value=10)
        method.get_page_menu_run_len = MagicMock(return_value=2)
        with (patch.object(Application, 'get_mode', return_value=Mode.render_html),
              patch.object(Application, 'current_href', return_value='/youtube.ads.html?s=summer+%26+sun&_lang=de')):
            pages = list(GDT_PageMenu('ads_pages').paginate(method).page_items())
        self.assertEqual({'s': ['summer & sun'], '_lang': ['de'], 'page': ['2']},
                         parse_qs(urlsplit(pages[1][2]).query))

    def test_video_lists_default_to_newest_first(self):
        for method in (videos, ads):
            self.assertEqual('yt_created DESC', method.gdo_order_default(object.__new__(method)))

    def test_sidebar_icon_has_fallback(self):
        self.assertIn('youtube', IconUTF8.MAP())
