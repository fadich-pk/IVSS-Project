import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Notification

logger = logging.getLogger(__name__)

class NotificationConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for handling real-time notifications
    """
    
    async def connect(self):
        """
        Handle new WebSocket connection for notifications
        """
        # Accept all connections (no authentication required for demo mode)
        await self.accept()
        
        # Add this channel to the notifications group
        await self.channel_layer.group_add("notifications", self.channel_name)
        
        logger.info("Notification consumer connected")
    
    async def disconnect(self, close_code):
        """
        Handle WebSocket disconnection
        """
        # Remove this channel from the notifications group
        await self.channel_layer.group_discard("notifications", self.channel_name)
        
        logger.info("Notification consumer disconnected")
    
    async def receive(self, text_data=None, bytes_data=None):
        """
        Handle incoming WebSocket messages (if any)
        """
        # For notifications, we primarily send messages out, not receive them
        pass
    
    async def notification_message(self, event):
        """
        Send notification message to WebSocket
        """
        # Send notification to WebSocket
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'notification': event['notification']
        }))