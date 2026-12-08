import hashlib
import hmac
import re
import secrets

from gdo.core.GDO_Server import GDO_Server
from gdo.core.GDO_User import GDO_User
from gdo.core.GDO_UserSetting import GDO_UserSetting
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


def authenticate_play_history_token(user_name: str, token: str):
    if not isinstance(user_name, str) or not isinstance(token, str) or not re.fullmatch(r'ytp_[A-Za-z0-9_-]{43}', token):
        return None
    identity = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9_-]{1,63})(?:\{([A-Za-z0-9][A-Za-z0-9_-]{0,63})\})?', user_name)
    if not identity:
        return None
    name, server_name = identity.groups()
    server = (GDO_Server.table().get_by_vals({'serv_name': server_name}) if server_name
              else GDO_Server.get_by_connector('web'))
    if not server:
        return None
    user = GDO_User.table().get_by_vals({'user_server': server.get_id(), 'user_name': name})
    if not (user and user.is_user() and not user.is_deleted()):
        return None
    setting = GDO_UserSetting.get_setting(user, PLAY_HISTORY_DIGEST)
    digest = setting.get_val() if setting else None
    if isinstance(digest, str) and hmac.compare_digest(digest, hashlib.sha256(token.encode('ascii')).hexdigest()):
        return user
    return None
