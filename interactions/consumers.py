from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import Conversation


class MessageConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope['user']
        if not user.is_authenticated:
            await self.close()
            return
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        is_member = await self.user_is_member(user.pk, self.conversation_id)
        if not is_member:
            await self.close()
            return

        self.group_name = f'conversation_{self.conversation_id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def message_created(self, event):
        message = event['message'].copy()
        message['is_mine'] = message.pop('sender_id') == self.scope['user'].pk
        await self.send_json(message)

    @database_sync_to_async
    def user_is_member(self, user_id, conversation_id):
        return Conversation.objects.filter(pk=conversation_id).filter(
            participant_one_id=user_id
        ).exists() or Conversation.objects.filter(pk=conversation_id).filter(
            participant_two_id=user_id
        ).exists()


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope['user']
        if not user.is_authenticated:
            await self.close()
            return

        self.group_name = f'notifications_{user.pk}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def notification_created(self, event):
        await self.send_json(event['notification'])
