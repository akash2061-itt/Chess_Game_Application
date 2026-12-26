from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.games.broadcaster import broadcast_game_state
from apps.games.models import Game
from apps.games.services import GameService
from apps.notifications.models import Notification
from apps.notifications.services import DatabaseNotificationService, INotificationService
from config.constants import PLAYER_SEARCH_LIMIT

from .models import Friendship, GameInvitation

User = get_user_model()


def _serialize_player_summary(user, relationship_status: str = "NONE") -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "rating": user.rating,
        "country": user.country,
        "avatar_url": user.avatar_url,
        "relationship_status": relationship_status,
    }


def _relationship_status_for(user_id: int, other_user_id: int, friendships_by_other: dict) -> str:
    friendship = friendships_by_other.get(other_user_id)
    if friendship is None:
        return "NONE"
    if friendship.status == Friendship.Status.ACCEPTED:
        return "FRIEND"
    if friendship.status == Friendship.Status.BLOCKED:
        return "BLOCKED_BY_ME" if friendship.requester_id == user_id else "BLOCKED"
    if friendship.status == Friendship.Status.PENDING:
        return "PENDING_SENT" if friendship.requester_id == user_id else "PENDING_RECEIVED"
    return "NONE"


def _serialize_friendship_entry(friendship: Friendship, current_user_id: int) -> dict:
    other_user = (
        friendship.addressee if friendship.requester_id == current_user_id else friendship.requester
    )
    return {
        "id": friendship.id,
        "status": friendship.status,
        "requester_id": friendship.requester_id,
        "addressee_id": friendship.addressee_id,
        "player": _serialize_player_summary(other_user),
        "created_at": friendship.created_at.isoformat(),
        "updated_at": friendship.updated_at.isoformat(),
    }


def _serialize_invitation(invitation: GameInvitation) -> dict:
    return {
        "id": invitation.id,
        "game_id": str(invitation.game_id),
        "room_code": invitation.game.room_code,
        "is_rated": invitation.game.is_rated,
        "time_control_category": invitation.game.time_control_category,
        "initial_seconds": invitation.game.initial_seconds,
        "increment_seconds": invitation.game.increment_seconds,
        "sender": _serialize_player_summary(invitation.sender),
        "recipient": _serialize_player_summary(invitation.recipient),
        "status": invitation.status,
        "created_at": invitation.created_at.isoformat(),
        "responded_at": invitation.responded_at.isoformat() if invitation.responded_at else None,
    }


class SocialService:
    def __init__(
        self,
        notification_service: INotificationService | None = None,
        game_service: GameService | None = None,
    ):
        self.notification_service = notification_service or DatabaseNotificationService()
        self.game_service = game_service or GameService()

    def _get_friendship_between(self, user_a_id: int, user_b_id: int) -> Friendship | None:
        return Friendship.objects.filter(
            Q(requester_id=user_a_id, addressee_id=user_b_id)
            | Q(requester_id=user_b_id, addressee_id=user_a_id)
        ).first()

    def _load_friendships_map(self, user_id: int) -> dict[int, Friendship]:
        friendships = Friendship.objects.filter(
            Q(requester_id=user_id) | Q(addressee_id=user_id)
        )
        mapping = {}
        for friendship in friendships:
            other_id = (
                friendship.addressee_id
                if friendship.requester_id == user_id
                else friendship.requester_id
            )
            mapping[other_id] = friendship
        return mapping

    def _is_blocked_between(self, user_a_id: int, user_b_id: int) -> bool:
        return Friendship.objects.filter(
            Q(requester_id=user_a_id, addressee_id=user_b_id)
            | Q(requester_id=user_b_id, addressee_id=user_a_id),
            status=Friendship.Status.BLOCKED,
        ).exists()

    def _get_active_target_user(self, target_user_id: int):
        try:
            target = User.objects.get(pk=target_user_id)
        except User.DoesNotExist:
            raise NotFound("Player not found.")
        if target.is_suspended or not target.is_active:
            raise ValidationError("Target player account is not active.")
        return target

    def search_players(self, query: str, current_user=None) -> list[dict]:
        queryset = User.objects.filter(
            status=User.Status.ACTIVE,
            is_active=True,
        ).order_by("-rating", "username")
        cleaned_query = query.strip()
        if cleaned_query:
            queryset = queryset.filter(username__icontains=cleaned_query)
        if current_user and current_user.is_authenticated:
            queryset = queryset.exclude(pk=current_user.id)
        players = list(queryset[:PLAYER_SEARCH_LIMIT])
        friendships_map = (
            self._load_friendships_map(current_user.id)
            if current_user and current_user.is_authenticated
            else {}
        )
        current_id = current_user.id if current_user and current_user.is_authenticated else 0
        return [
            _serialize_player_summary(
                player,
                _relationship_status_for(current_id, player.id, friendships_map),
            )
            for player in players
        ]

    def get_public_profile(self, player_id: int, current_user=None) -> dict:
        try:
            target = User.objects.get(pk=player_id)
        except User.DoesNotExist:
            raise NotFound("Player not found.")
        relationship_status = "NONE"
        if current_user and current_user.is_authenticated and current_user.id != target.id:
            friendships_map = self._load_friendships_map(current_user.id)
            relationship_status = _relationship_status_for(
                current_user.id,
                target.id,
                friendships_map,
            )
        completed_games = Game.objects.filter(
            Q(white_player=target) | Q(black_player=target),
            status=Game.Status.COMPLETED,
        )
        wins = completed_games.filter(winner=target).count()
        total_games = completed_games.count()
        return {
            "id": target.id,
            "username": target.username,
            "rating": target.rating,
            "bio": target.bio,
            "avatar_url": target.avatar_url,
            "country": target.country,
            "date_joined": target.date_joined.isoformat(),
            "relationship_status": relationship_status,
            "games_played": total_games,
            "wins": wins,
        }

    def list_friends(self, user) -> dict:
        friendships = Friendship.objects.filter(
            Q(requester=user) | Q(addressee=user)
        ).select_related("requester", "addressee")
        friends = []
        incoming_requests = []
        outgoing_requests = []
        blocked_users = []

        for friendship in friendships:
            entry = _serialize_friendship_entry(friendship, user.id)
            if friendship.status == Friendship.Status.ACCEPTED:
                friends.append(entry)
            elif friendship.status == Friendship.Status.PENDING:
                if friendship.addressee_id == user.id:
                    incoming_requests.append(entry)
                else:
                    outgoing_requests.append(entry)
            elif friendship.status == Friendship.Status.BLOCKED and friendship.requester_id == user.id:
                blocked_users.append(entry)

        return {
            "friends": friends,
            "incoming_requests": incoming_requests,
            "outgoing_requests": outgoing_requests,
            "blocked_users": blocked_users,
        }

    def send_friend_request(self, requester, addressee_id: int) -> dict:
        if requester.id == addressee_id:
            raise ValidationError("You cannot send a friend request to yourself.")
        addressee = self._get_active_target_user(addressee_id)
        existing = self._get_friendship_between(requester.id, addressee.id)

        if existing:
            if existing.status == Friendship.Status.ACCEPTED:
                raise ValidationError("You are already friends with this player.")
            if existing.status == Friendship.Status.PENDING:
                raise ValidationError("A pending friend request already exists.")
            if existing.status == Friendship.Status.BLOCKED:
                raise PermissionDenied("Cannot send a friend request to this player.")
            existing.requester = requester
            existing.addressee = addressee
            existing.status = Friendship.Status.PENDING
            existing.save(update_fields=["requester", "addressee", "status", "updated_at"])
            friendship = existing
        else:
            friendship = Friendship.objects.create(
                requester=requester,
                addressee=addressee,
                status=Friendship.Status.PENDING,
            )

        self.notification_service.notify(
            recipient=addressee,
            notification_type=Notification.Type.FRIEND_REQUEST,
            title="New Friend Request",
            message=f"{requester.username} sent you a friend request.",
            metadata={
                "friendship_id": friendship.id,
                "from_user_id": requester.id,
                "from_username": requester.username,
            },
        )
        return _serialize_friendship_entry(friendship, requester.id)

    def respond_friend_request(self, user, request_id: int, action: str) -> dict:
        try:
            friendship = Friendship.objects.select_related("requester", "addressee").get(pk=request_id)
        except Friendship.DoesNotExist:
            raise NotFound("Friend request not found.")

        if user.id not in (friendship.requester_id, friendship.addressee_id):
            raise PermissionDenied("You are not part of this friend request.")

        if action == "cancel":
            if friendship.requester_id != user.id or friendship.status != Friendship.Status.PENDING:
                raise ValidationError("Only the sender can cancel a pending request.")
            friendship.delete()
            return {"id": request_id, "status": "CANCELLED"}

        if action == "block":
            other_user = (
                friendship.addressee if friendship.requester_id == user.id else friendship.requester
            )
            friendship.requester = user
            friendship.addressee = other_user
            friendship.status = Friendship.Status.BLOCKED
            friendship.save(update_fields=["requester", "addressee", "status", "updated_at"])
            return _serialize_friendship_entry(friendship, user.id)

        if friendship.addressee_id != user.id or friendship.status != Friendship.Status.PENDING:
            raise ValidationError("Only the recipient can respond to a pending friend request.")

        if action == "accept":
            friendship.status = Friendship.Status.ACCEPTED
            friendship.save(update_fields=["status", "updated_at"])
            self.notification_service.notify(
                recipient=friendship.requester,
                notification_type=Notification.Type.FRIEND_ACCEPTED,
                title="Friend Request Accepted",
                message=f"{user.username} accepted your friend request.",
                metadata={
                    "friendship_id": friendship.id,
                    "from_user_id": user.id,
                    "from_username": user.username,
                },
            )
        else:
            friendship.status = Friendship.Status.DECLINED
            friendship.save(update_fields=["status", "updated_at"])

        return _serialize_friendship_entry(friendship, user.id)

    def remove_friend(self, user, friend_user_id: int) -> None:
        friendship = self._get_friendship_between(user.id, friend_user_id)
        if not friendship or friendship.status != Friendship.Status.ACCEPTED:
            raise NotFound("Friendship not found.")
        friendship.delete()

    def block_player(self, user, target_user_id: int) -> dict:
        if user.id == target_user_id:
            raise ValidationError("You cannot block yourself.")
        target = self._get_active_target_user(target_user_id)
        existing = self._get_friendship_between(user.id, target.id)
        if existing:
            existing.requester = user
            existing.addressee = target
            existing.status = Friendship.Status.BLOCKED
            existing.save(update_fields=["requester", "addressee", "status", "updated_at"])
            friendship = existing
        else:
            friendship = Friendship.objects.create(
                requester=user,
                addressee=target,
                status=Friendship.Status.BLOCKED,
            )
        return _serialize_friendship_entry(friendship, user.id)

    def send_game_invitation(self, *, game_id, sender, recipient_id: int) -> dict:
        if sender.id == recipient_id:
            raise ValidationError("You cannot invite yourself to a game.")
        game = self.game_service.get_game_by_id(game_id)
        if not game.is_participant(sender.id):
            raise PermissionDenied("Only participants can invite players to this game.")
        if game.status != Game.Status.WAITING:
            raise ValidationError("Invitations can only be sent for waiting games.")

        recipient = self._get_active_target_user(recipient_id)
        if self._is_blocked_between(sender.id, recipient.id):
            raise PermissionDenied("Cannot invite this player due to a block.")

        existing = GameInvitation.objects.filter(
            game=game,
            sender=sender,
            recipient=recipient,
            status=GameInvitation.Status.PENDING,
        ).first()
        if existing:
            raise ValidationError("A pending invitation already exists for this player and game.")

        invitation = GameInvitation.objects.create(
            game=game,
            sender=sender,
            recipient=recipient,
            status=GameInvitation.Status.PENDING,
        )
        game_type_label = "rated" if game.is_rated else "casual"
        self.notification_service.notify(
            recipient=recipient,
            notification_type=Notification.Type.GAME_INVITATION,
            title="Game Invitation",
            message=f"{sender.username} invited you to a {game_type_label} {game.time_control_category} game.",
            metadata={
                "invitation_id": invitation.id,
                "game_id": str(game.id),
                "room_code": game.room_code,
                "is_rated": game.is_rated,
                "from_user_id": sender.id,
                "from_username": sender.username,
            },
        )
        return _serialize_invitation(invitation)

    def list_invitations(self, user) -> dict:
        incoming = GameInvitation.objects.filter(
            recipient=user,
            status=GameInvitation.Status.PENDING,
        ).select_related("game", "sender", "recipient")
        outgoing = GameInvitation.objects.filter(
            sender=user,
            status=GameInvitation.Status.PENDING,
        ).select_related("game", "sender", "recipient")
        return {
            "incoming": [_serialize_invitation(item) for item in incoming],
            "outgoing": [_serialize_invitation(item) for item in outgoing],
        }

    def respond_game_invitation(self, *, user, invitation_id: int, action: str) -> dict:
        try:
            invitation = GameInvitation.objects.select_related(
                "game",
                "sender",
                "recipient",
            ).get(pk=invitation_id)
        except GameInvitation.DoesNotExist:
            raise NotFound("Game invitation not found.")

        if action == "cancel":
            if invitation.sender_id != user.id or invitation.status != GameInvitation.Status.PENDING:
                raise ValidationError("Only the sender can cancel a pending invitation.")
            invitation.status = GameInvitation.Status.CANCELLED
            invitation.responded_at = timezone.now()
            invitation.save(update_fields=["status", "responded_at"])
            return _serialize_invitation(invitation)

        if invitation.recipient_id != user.id or invitation.status != GameInvitation.Status.PENDING:
            raise ValidationError("Only the recipient can respond to a pending invitation.")

        now = timezone.now()
        if action == "decline":
            invitation.status = GameInvitation.Status.DECLINED
            invitation.responded_at = now
            invitation.save(update_fields=["status", "responded_at"])
            self.notification_service.notify(
                recipient=invitation.sender,
                notification_type=Notification.Type.INVITATION_DECLINED,
                title="Invitation Declined",
                message=f"{user.username} declined your game invitation.",
                metadata={
                    "invitation_id": invitation.id,
                    "game_id": str(invitation.game_id),
                    "from_username": user.username,
                },
            )
            return _serialize_invitation(invitation)

        with transaction.atomic():
            joined_game = self.game_service.join_game_by_code(
                joining_user=user,
                room_code=invitation.game.room_code,
                current_time=now,
            )
            invitation.status = GameInvitation.Status.ACCEPTED
            invitation.responded_at = now
            invitation.save(update_fields=["status", "responded_at"])

        state_payload = self.game_service.build_game_state_payload(joined_game, current_time=now)
        broadcast_game_state(str(joined_game.id), state_payload)

        self.notification_service.notify(
            recipient=invitation.sender,
            notification_type=Notification.Type.INVITATION_ACCEPTED,
            title="Invitation Accepted",
            message=f"{user.username} joined your game!",
            metadata={
                "invitation_id": invitation.id,
                "game_id": str(joined_game.id),
                "from_username": user.username,
            },
        )
        return _serialize_invitation(invitation)
