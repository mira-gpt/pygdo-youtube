import json

from gdo.base.Application import Application
from gdo.base.GDT_RawResponse import GDT_RawResponse
from gdo.base.Method import Method
from gdo.youtube.ExtensionRequest import extension_budget, extension_token
from gdo.youtube.GDO_YouTubeAdPlacement import GDO_YouTubeAdPlacement
from gdo.youtube.GDO_YTMySong import GDO_YTMySong
from gdo.youtube.PlayHistoryToken import authenticate_play_history_token
from gdo.youtube.VideoResolver import VideoResolver
from gdo.youtube.module_youtube import module_youtube


def parse_report(raw):
    def unique_fields(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError('Duplicate field')
        return fields

    data = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or data.keys() - {'ad_id', 'video_id', 'yt_debug', 'user_name'}:
        raise ValueError('Invalid report shape')
    ad, video = data.get('ad_id'), data.get('video_id')
    if (ad == video or any(not isinstance(value, str) or not VideoResolver.VIDEO_ID.fullmatch(value)
                           for value in (ad, video))):
        raise ValueError('Invalid video IDs')
    # Older add-ons may still send the removed flag. Never store it.
    if 'yt_debug' in data and type(data['yt_debug']) is not bool:
        raise ValueError('Expected boolean yt_debug')
    if 'user_name' in data and not isinstance(data['user_name'], str):
        raise ValueError('Expected user_name string')
    return ad, video, data.get('user_name')


class ad_report(Method):
    @classmethod
    def gdo_trigger(cls):
        return ''

    def gdo_method_hidden(self):
        return True

    def gdo_connectors(self):
        return 'web'

    def gdo_needs_authentication(self):
        return False

    def gdo_transactional(self):
        return False

    def gdo_raw_post_limit(self):
        return 256

    @staticmethod
    def response(name, status='200 OK'):
        return GDT_RawResponse.json({'status': name}, status=status)

    async def gdo_execute(self):
        Application.header('Cache-Control', 'no-store')
        if not (Application.IS_HTTP and Application.is_tls()):
            return self.response('https_required', '403 Forbidden')
        if Application.get_request_method() != 'POST':
            Application.header('Allow', 'POST')
            return self.response('post_required', '405 Method Not Allowed')
        module = module_youtube.instance()
        if not module.get_config_value('yt_ader_reports'):
            return self.response('reporting_disabled', '503 Service Unavailable')
        raw = Application.environ('pygdo.raw_body')
        content_type = Application.environ('CONTENT_TYPE') or Application.get_client_header('content-type', '')
        if (not isinstance(raw, bytes) or len(raw) > self.gdo_raw_post_limit()
                or content_type.partition(';')[0].strip().lower() != 'application/json'):
            return self.response('invalid_report', '409 Conflict')
        try:
            ad_id, video_id, user_name = parse_report(raw)
        except (ValueError, RecursionError):
            return self.response('invalid_report', '409 Conflict')

        # Bound unauthenticated catalog work across all workers.
        budget = extension_budget('youtube:ad-report:budget')
        if budget is None:
            return self.response('reporting_unavailable', '503 Service Unavailable')
        if not budget:
            Application.header('Retry-After', '60')
            return self.response('rate_limited', '429 Too Many Requests')
        token = extension_token()
        identified = user_name is not None or token is not None
        if identified:
            submitter = authenticate_play_history_token(user_name, token)
            if not submitter:
                return self.response('invalid_credentials', '401 Unauthorized')
        else:
            submitter = module.anonymous_submitter()
        if not submitter:
            return self.response('reporting_unavailable', '503 Service Unavailable')
        ad = await module.on_ad_observed(ad_id, submitter=submitter, from_extension=True)
        if not ad:
            return self.response('metadata_unavailable', '422 Unprocessable Content')
        if ad.gdo_val('yt_is_add') != '1':
            return self.response('existing_video_not_ad', '409 Conflict')
        video, _ = await module.store_video(video_id, extension_submitter=submitter)
        if not video:
            return self.response('metadata_unavailable', '422 Unprocessable Content')
        GDO_YouTubeAdPlacement.record(ad, video)
        if identified:
            GDO_YTMySong.record(submitter, ad)
            GDO_YTMySong.record(submitter, video)
        return self.response('accepted')
