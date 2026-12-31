from rest_framework import serializers


class SendFriendRequestSerializer(serializers.Serializer):
    addressee_id = serializers.IntegerField(min_value=1)


class RespondFriendRequestSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=("accept", "decline", "cancel", "block"))


class SendGameInvitationSerializer(serializers.Serializer):
    recipient_id = serializers.IntegerField(min_value=1)


class RespondGameInvitationSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=("accept", "decline", "cancel"))
