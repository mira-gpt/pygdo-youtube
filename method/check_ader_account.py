import json

from gdo.base.Application import Application
from gdo.base.GDT_RawResponse import GDT_RawResponse
from gdo.base.Method import Method
from gdo.youtube.ExtensionRequest import extension_budget, extension_token
from gdo.youtube.PlayHistoryToken import authenticate_play_history_token


class check_ader_account(Method):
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

    def gdo_execute(self):
        Application.header('Cache-Control', 'no-store')
        if not (Application.IS_HTTP and Application.is_tls()):
            return self.response('https_required', '403 Forbidden')
        if Application.get_request_method() != 'POST':
            Application.header('Allow', 'POST')
            return self.response('post_required', '405 Method Not Allowed')
        raw = Application.environ('pygdo.raw_body')
        content_type = Application.environ('CONTENT_TYPE') or Application.get_client_header('content-type', '')
        if (not isinstance(raw, bytes) or len(raw) > self.gdo_raw_post_limit()
                or content_type.partition(';')[0].strip().lower() != 'application/json'):
            return self.response('invalid_request', '409 Conflict')
        try:
            fields = json.loads(raw.decode('utf-8'), object_pairs_hook=list)
            if (not isinstance(fields, list) or len(fields) != 1 or not isinstance(fields[0], tuple)
                    or fields[0][0] != 'user_name' or not isinstance(fields[0][1], str)):
                raise ValueError
            user_name = fields[0][1]
        except (ValueError, RecursionError):
            return self.response('invalid_request', '409 Conflict')
        budget = extension_budget('youtube:check-ader-account:budget')
        if budget is None:
            return self.response('check_unavailable', '503 Service Unavailable')
        if not budget:
            Application.header('Retry-After', '60')
            return self.response('rate_limited', '429 Too Many Requests')
        if not authenticate_play_history_token(user_name, extension_token()):
            return self.response('invalid_credentials', '401 Unauthorized')
        return self.response('verified')
