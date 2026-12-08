from gdo.base.Exceptions import GDODBException
from gdo.base.GDO import GDO
from gdo.core.GDT_Object import GDT_Object
from gdo.core.GDT_User import GDT_User
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo


class GDO_YTMySong(GDO):
    """Private, distinct video entries for one PyGDO account."""

    def gdo_cached(self):
        return False

    def gdo_columns(self):
        return [
            GDT_User('song_uid').primary().cascade_delete(),
            GDT_Object('song_vid_id').table(GDO_YouTubeVideo.table()).primary().cascade_delete(),
        ]

    @classmethod
    def record(cls, user, video):
        uid, vid_id = user.get_id(), video.get_id()
        table = cls.table()
        if not table.get_by_id(uid, vid_id):
            try:
                cls.blank({'song_uid': uid, 'song_vid_id': vid_id}).insert()
            except GDODBException:
                if not table.get_by_id(uid, vid_id):
                    raise
