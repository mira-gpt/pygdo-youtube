from gdo.base.Application import Application
from gdo.base.Exceptions import GDODBException
from gdo.base.GDO import GDO
from gdo.base.GDO_Module import GDO_Module
from gdo.base.Logger import Logger
from gdo.base.Message import Message
from gdo.base.Render import Render
from gdo.core.GDO_Server import GDO_Server
from gdo.core.GDO_User import GDO_User
from gdo.core.GDT_Bool import GDT_Bool
from gdo.core.GDT_UserType import GDT_UserType
from gdo.net.GDT_Url import GDT_Url
from gdo.ui.GDT_Link import GDT_Link
from gdo.youtube.GDO_YouTubeVideo import GDO_YouTubeVideo
from gdo.youtube.GDO_YouTubeVote import GDO_YouTubeVote
from gdo.youtube.GDO_YouTubeAbo import GDO_YouTubeAbo
from gdo.youtube.GDO_YouTubeAdPlacement import GDO_YouTubeAdPlacement
from gdo.youtube.GDO_YTMySong import GDO_YTMySong
from gdo.youtube.GDT_YTChannel import GDT_YTChannel
from gdo.youtube.PlayHistoryToken import GDT_PlayHistoryDigest
from gdo.youtube.VideoResolver import VideoResolver


class module_youtube(GDO_Module):
    """Persist and announce YouTube links posted to a PyGDO connector."""

    ANONYMOUS_SUBMITTER = 'YTAnon'

    def gdo_dependencies(self) -> list[str]:
        return ['vote', 'net', 'form']

    def gdo_classes(self) -> list[type[GDO]]:
        return [GDO_YouTubeVideo, GDO_YouTubeVote, GDO_YouTubeAbo, GDO_YouTubeAdPlacement, GDO_YTMySong]

    def gdo_module_config(self):
        return [GDT_Bool('yt_ader_reports').not_null().initial('0'),
                GDT_YTChannel('yt_stream_channel').tooltip('tt_yt_channel_handle')]

    @classmethod
    def _anonymous_user_values(cls):
        if bash := GDO_Server.get_by_connector('bash'):
            return {'user_server': bash.get_id(), 'user_name': cls.ANONYMOUS_SUBMITTER}
        return None

    @classmethod
    def anonymous_submitter(cls):
        if (values := cls._anonymous_user_values()) and (user := GDO_User.table().get_by_vals(values)):
            if user.is_type(GDT_UserType.BOT):
                return user
        return None

    async def gdo_install(self):
        if not (values := self._anonymous_user_values()):
            raise RuntimeError('YouTube needs the Bash server to seed YTAnon.')
        if user := GDO_User.table().get_by_vals(values):
            if not user.is_type(GDT_UserType.BOT):
                raise RuntimeError('YTAnon is already used by a non-bot Bash account.')
            return
        # Attribution only. The System type would bypass permission checks.
        GDO_User.blank({**values, 'user_type': GDT_UserType.BOT,
                        'user_displayname': self.ANONYMOUS_SUBMITTER}).insert()

    def gdo_user_settings(self):
        return [
            GDT_Url('yt_my_first_song').external().maxlen(192).tooltip('tt_yt_my_first_song'),
            GDT_YTChannel().tooltip('tt_yt_channel_handle'),
        ]

    def gdo_user_config(self):
        return [GDT_PlayHistoryDigest(), GDT_Link('yt_play_history_token_link').href(self.href('play_history_token'))
                .text('mt_youtube_play_history_token')]

    def gdo_init_sidebar(self, page):
        page._left_bar.add_field(
            GDT_Link().href(self.href('videos', '&page=1')).text('link_youtube_popular').icon('youtube')
        )
        page._left_bar.add_field(
            GDT_Link().href(self.href('ads', '&page=1')).text('link_youtube_ads').icon('youtube')
        )

    def gdo_subscribe_events(self):
        self.subscribe('video_stream_sources', self.on_stream_sources)
        Application.EVENTS.subscribe('new_message', self.on_new_message)
        Application.EVENTS.subscribe('youtube_ad_observed', self.on_ad_observed)

    def on_stream_sources(self, sources):
        channel = GDT_YTChannel().val(self.get_config_val('yt_stream_channel'))
        if url := channel.get_url():
            sources['YouTube'] = url + '/live'

    async def on_ad_observed(self, video_id: str, *, submitter: GDO_User | None = None,
                             from_extension: bool = False):
        if not VideoResolver.VIDEO_ID.fullmatch(video_id):
            return
        flags = {'yt_is_add': '1'}
        def update_flags(video):
            # Untrusted reports cannot move an existing video into the ad catalog.
            if not from_extension and video.gdo_val('yt_is_add') != '1':
                video.save_vals(flags)

        table = GDO_YouTubeVideo.table()
        if existing := table.get_by_vals({'yt_video_id': video_id}):
            update_flags(existing)
            return existing
        try:
            values = self.metadata_values(await VideoResolver.resolve(video_id))
        except Exception as error:
            Logger.exception(error)
            if from_extension:
                return False
            values = {'yt_video_id': video_id, 'yt_url': VideoResolver.canonical_url(video_id),
                      'yt_title': video_id}
        if from_extension and (values['yt_title'] == video_id or
                               not VideoResolver.has_displayable_title(values['yt_title'])):
            return False
        # A chat post may have inserted it while the metadata fetch was pending.
        if existing := table.get_by_vals({'yt_video_id': video_id}):
            update_flags(existing)
            return existing
        else:
            creator = submitter or self.anonymous_submitter() or GDO_User.system()
            try:
                return table.blank(dict(values, **flags, yt_creator=creator.get_id())).insert()
            except GDODBException:
                # Another web request or Dog may have won the unique-key race.
                if not (existing := table.get_by_vals({'yt_video_id': video_id})):
                    raise
                update_flags(existing)
                return existing

    async def on_new_message(self, message: Message):
        text = message._message
        if text.startswith(message.get_trigger()):
            return
        announce_mode = 'once'
        if message._env_channel:
            from gdo.youtube.method.videos import videos
            method = videos().env_copy(message)
            if not method.get_config_channel_value('yt_peek'):
                return
            # Enums need their stored key (``once``/``multiple``/``never``),
            # not their human-readable translated display value.
            announce_mode = method.get_config_channel_val('yt_announce')
        video_id = VideoResolver.video_id(text)
        if not video_id:
            return
        video, created = await self.store_video(video_id, shared_by=message._env_user)
        if self.should_announce(created, announce_mode):
            if not VideoResolver.has_displayable_title(video.gdo_val('yt_title')):
                return
            await GDO_YouTubeAbo.announce(
                video, message._env_channel, message._env_user,
                text)

    @staticmethod
    def should_announce(created: bool, mode: str) -> bool:
        return mode == 'multiple' or (mode == 'once' and created)

    async def store_video(
        self, video_id: str, *, extension_submitter: GDO_User | None = None, shared_by: GDO_User | None = None,
    ) -> tuple[GDO_YouTubeVideo | None, bool]:
        table = GDO_YouTubeVideo.table()
        if existing := table.get_by_vals({'yt_video_id': video_id}):
            if extension_submitter is not None:
                return existing, False
            first_share = not existing.is_public()
            if first_share and shared_by:
                existing.save_val('yt_creator', shared_by.get_id())
            existing.increase('yt_times_added')
            if not int(existing.gdo_val('yt_duration') or 0):
                try:
                    metadata = await VideoResolver.resolve(video_id)
                    self.apply_metadata(existing, metadata).save()
                except Exception as error:
                    Logger.exception(error)
            return existing, first_share
        try:
            metadata = await VideoResolver.resolve(video_id)
        except Exception as error:
            Logger.exception(error)
            if extension_submitter is not None:
                return None, False
            return table.blank({
                'yt_video_id': video_id,
                'yt_url': VideoResolver.canonical_url(video_id),
                'yt_title': video_id,
            }).insert(), True
        values = self.metadata_values(metadata)
        if extension_submitter is None:
            return table.blank(values).insert(), True
        if values['yt_title'] == video_id or not VideoResolver.has_displayable_title(values['yt_title']):
            return None, False
        values.update(yt_creator=extension_submitter.get_id(), yt_times_added='0')
        try:
            return table.blank(values).insert(), True
        except GDODBException:
            if existing := table.get_by_vals({'yt_video_id': video_id}):
                return existing, False
            raise

    @staticmethod
    def metadata_values(metadata) -> dict:
        return {
            'yt_video_id': metadata.video_id,
            'yt_url': metadata.url,
            'yt_title': metadata.title,
            'yt_description': metadata.description,
            'yt_channel': metadata.channel,
            'yt_thumbnail': metadata.thumbnail,
            'yt_duration': metadata.duration,
            'yt_views': metadata.views,
            'yt_likes': metadata.likes,
        }

    def apply_metadata(self, video: GDO_YouTubeVideo, metadata) -> GDO_YouTubeVideo:
        values = self.metadata_values(metadata)
        values.pop('yt_video_id')
        return video.set_values(values)

    @staticmethod
    def render_announcement(video: GDO_YouTubeVideo, mode=None) -> str:
        duration = int(video.gdo_val('yt_duration') or 0)
        minutes, seconds = divmod(duration, 60)
        views = int(video.gdo_val('yt_views') or 0)
        likes = int(video.gdo_val('yt_likes') or 0)
        video_id = video.get_id()
        return (
            f'YouTube #{video_id}: {Render.bold(video.render_name(), mode)} - {minutes}:{seconds:02d} - '
            f'{likes:,} YouTube likes - {views:,} views - Like with $ytl {video_id}'
        )
