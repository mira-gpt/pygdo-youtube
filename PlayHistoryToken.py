import hashlib
import secrets

from gdo.core.GDT_Secret import GDT_Secret


PLAY_HISTORY_DIGEST = 'yt_play_history_token_digest'


class GDT_PlayHistoryDigest(GDT_Secret):
    def __init__(self):
        super().__init__(PLAY_HISTORY_DIGEST)
        self.ascii().maxlen(64).hidden().writable(False)

    def render(self, mode=None):
        return ''

    def render_form(self):
        return ''


def recreate_play_history_token(user) -> str:
    token = 'ytp_' + secrets.token_urlsafe(32)
    user.save_setting(PLAY_HISTORY_DIGEST, hashlib.sha256(token.encode('ascii')).hexdigest())
    return token
