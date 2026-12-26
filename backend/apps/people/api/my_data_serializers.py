"""Serializers de Meus dados (portal) e dos pedidos de alteração (Secretaria): HU-POR-003."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.people.api.serializers import (
    AddressWriteSerializer,
    ContactWriteSerializer,
    EmergencyContactWriteSerializer,
    PersonDocumentSerializer,
)
from apps.people.models import CRITICAL_FIELDS, PersonChangeRequest, PersonContact
from apps.people.self_service import PROOF_KINDS

STATUS = PersonChangeRequest.Status.choices
MAX_CONTACTS = 10
MAX_EMERGENCY = 5


def _field_name() -> serializers.ChoiceField:
    return serializers.ChoiceField(choices=[(f, f) for f in CRITICAL_FIELDS])


# ------------------------------------------------------------------ portal: respostas


class MyDataPersonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    is_self = serializers.BooleanField()


class IdentitySerializer(serializers.Serializer):  # type: ignore[type-arg]
    full_name = serializers.CharField()
    social_name = serializers.CharField(allow_blank=True)
    birth_date = serializers.DateField(allow_null=True)
    cpf = serializers.CharField(allow_null=True)
    rg_number = serializers.CharField(allow_blank=True)
    rg_issuer = serializers.CharField(allow_blank=True)
    rg_state = serializers.CharField(allow_blank=True)
    mother_name = serializers.CharField(allow_blank=True)
    father_name = serializers.CharField(allow_blank=True)


class MyContactSerializer(serializers.Serializer):  # type: ignore[type-arg]
    kind = serializers.ChoiceField(choices=PersonContact.Kind.choices)
    value = serializers.CharField()
    is_primary = serializers.BooleanField()


class MyAddressSerializer(serializers.Serializer):  # type: ignore[type-arg]
    postal_code = serializers.CharField()
    street = serializers.CharField()
    number = serializers.CharField()
    complement = serializers.CharField(allow_blank=True)
    district = serializers.CharField()
    city_ibge_code = serializers.CharField(allow_blank=True)
    city_name = serializers.CharField()
    state = serializers.CharField()


class MyEmergencyContactSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField()
    relationship = serializers.CharField()
    phone = serializers.CharField()


class RequestedValueSerializer(serializers.Serializer):  # type: ignore[type-arg]
    field = _field_name()
    value = serializers.CharField(allow_null=True, allow_blank=True)


class MyPendingChangeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
    values = RequestedValueSerializer(many=True)
    has_proof = serializers.BooleanField()


class MyLastDecisionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=STATUS)
    decided_at = serializers.DateTimeField()
    fields_changed = serializers.ListField(child=_field_name())
    rejection_reason = serializers.CharField(allow_blank=True)


class MyDataSerializer(serializers.Serializer):  # type: ignore[type-arg]
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    is_self = serializers.BooleanField()
    is_student = serializers.BooleanField()
    identity = IdentitySerializer()
    contacts = MyContactSerializer(many=True)
    address = MyAddressSerializer(allow_null=True)
    emergency_contacts = MyEmergencyContactSerializer(many=True)
    pending_change = MyPendingChangeSerializer(allow_null=True)
    last_decision = MyLastDecisionSerializer(allow_null=True)


# ------------------------------------------------------------------ portal: escrita


class MyContactsWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    contacts = ContactWriteSerializer(many=True, max_length=MAX_CONTACTS)  # type: ignore[call-arg]


class MyEmergencyWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    contacts = EmergencyContactWriteSerializer(many=True, max_length=MAX_EMERGENCY)  # type: ignore[call-arg]


class MyAddressWriteSerializer(AddressWriteSerializer):
    # Tipo, zona e "principal" são da ficha: quem usa o portal troca só o endereço onde mora.
    kind = None  # type: ignore[assignment]
    zone = None  # type: ignore[assignment]
    is_primary = None  # type: ignore[assignment]
    also_for = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=list, max_length=20,
        help_text="Outras pessoas de quem cuida e que passam a ter o mesmo endereço",
    )  # fmt: skip


class ChangeWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Só os campos enviados entram no pedido."""

    full_name = serializers.CharField(max_length=200, required=False)
    social_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    birth_date = serializers.DateField(required=False)
    cpf = serializers.CharField(max_length=14, required=False, allow_blank=True)
    rg_number = serializers.CharField(max_length=20, required=False, allow_blank=True)
    rg_issuer = serializers.CharField(max_length=20, required=False, allow_blank=True)
    rg_state = serializers.CharField(max_length=2, required=False, allow_blank=True)
    mother_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    father_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    proof_kind = serializers.ChoiceField(choices=[(k.value, k.label) for k in PROOF_KINDS], required=False)
    file = serializers.FileField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs.get("file") is not None and not attrs.get("proof_kind"):
            raise serializers.ValidationError({"proof_kind": "Escolha o tipo do comprovante."})
        return attrs


# ------------------------------------------------------------------ Secretaria


class ChangeRequestRowSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    person_id = serializers.UUIDField()
    person_name = serializers.CharField()
    registration_number = serializers.CharField(allow_null=True, help_text="RA, se a pessoa é aluno")
    wards = serializers.ListField(child=serializers.CharField(), help_text="Alunos por quem a pessoa responde")
    requester_name = serializers.CharField()
    is_self = serializers.BooleanField(help_text="A própria pessoa pediu")
    field_names = serializers.ListField(child=_field_name())
    status = serializers.ChoiceField(choices=STATUS)
    created_at = serializers.DateTimeField()
    decided_at = serializers.DateTimeField(allow_null=True)


class ChangeValueSerializer(serializers.Serializer):  # type: ignore[type-arg]
    field = _field_name()
    current = serializers.CharField(allow_null=True, allow_blank=True)
    requested = serializers.CharField(allow_null=True, allow_blank=True)


class ChangeRequestDetailSerializer(ChangeRequestRowSerializer):
    values = ChangeValueSerializer(many=True, help_text="Vazio depois da decisão: os valores são apagados")
    requester_is_entitled = serializers.BooleanField(help_text="Quem pediu ainda responde pela pessoa")
    document = PersonDocumentSerializer(allow_null=True)
    decided_by_name = serializers.CharField(allow_blank=True)
    rejection_reason = serializers.CharField(allow_blank=True)


class ChangeSummarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    pending = serializers.IntegerField()
    oldest_at = serializers.DateTimeField(allow_null=True)


class ChangeRejectSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=500)
