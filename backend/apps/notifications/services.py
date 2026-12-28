from abc import ABC, abstractmethod

from rest_framework.exceptions import NotFound

from config.constants import NOTIFICATION_LIST_LIMIT

from .models import Notification


class INotificationService(ABC):
    @abstractmethod
    def notify(
        self,
        *,
        recipient,
        notification_type: str,
        title: str,
        message: str,
        metadata: dict | None = None,
    ) -> Notification:
        raise NotImplementedError

    @abstractmethod
    def list_for_user(self, user) -> dict:
        raise NotImplementedError

    @abstractmethod
    def mark_read(self, user, notification_id: int) -> dict:
        raise NotImplementedError

    @abstractmethod
    def mark_all_read(self, user) -> int:
        raise NotImplementedError


def serialize_notification(notification: Notification) -> dict:
    return {
        "id": notification.id,
        "notification_type": notification.notification_type,
        "title": notification.title,
        "message": notification.message,
        "metadata": notification.metadata,
        "is_read": notification.is_read,
        "created_at": notification.created_at.isoformat(),
    }


class DatabaseNotificationService(INotificationService):
    def notify(
        self,
        *,
        recipient,
        notification_type: str,
        title: str,
        message: str,
        metadata: dict | None = None,
    ) -> Notification:
        return Notification.objects.create(
            recipient=recipient,
            notification_type=notification_type,
            title=title,
            message=message,
            metadata=metadata or {},
        )

    def list_for_user(self, user) -> dict:
        queryset = Notification.objects.filter(recipient=user)
        unread_count = queryset.filter(is_read=False).count()
        items = list(queryset[:NOTIFICATION_LIST_LIMIT])
        return {
            "unread_count": unread_count,
            "notifications": [serialize_notification(item) for item in items],
        }

    def mark_read(self, user, notification_id: int) -> dict:
        try:
            notification = Notification.objects.get(pk=notification_id, recipient=user)
        except Notification.DoesNotExist:
            raise NotFound("Notification not found.")
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read"])
        return serialize_notification(notification)

    def mark_all_read(self, user) -> int:
        return Notification.objects.filter(recipient=user, is_read=False).update(is_read=True)
