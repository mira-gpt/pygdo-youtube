from gdo.base.Exceptions import GDODBException
from gdo.base.GDO import GDO
from gdo.core.GDT_Index import GDT_Index
from gdo.core.GDT_Object import GDT_Object
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo


class GDO_YouTubeAdPlacement(GDO):
    """A distinct ad and watched video pair; no viewer or playback history."""

    def gdo_cached(self):
        return False

    def gdo_columns(self):
        videos = GDO_YouTubeVideo.table()
        return [
            GDT_Object('placement_ad').table(videos).primary().cascade_delete(),
            GDT_Object('placement_video').table(videos).primary().cascade_delete(),
            GDT_Index('placement_by_video').index_fields('placement_video'),
        ]

    @classmethod
    def record(cls, ad, video):
        table = cls.table()
        ad_id, video_id = ad.get_id(), video.get_id()
        if not table.get_by_id(ad_id, video_id):
            try:
                cls.blank({'placement_ad': ad_id, 'placement_video': video_id}).insert()
            except GDODBException:
                if not table.get_by_id(ad_id, video_id):
                    raise
