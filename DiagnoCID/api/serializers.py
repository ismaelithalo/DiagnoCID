from django.contrib.auth.hashers import make_password
from rest_framework import serializers

from api.models import CodigoCID, Diagnostico, Medico, Paciente
from api.services.who_icd import CIDNotFoundError, WHOICDApiError, obter_ou_importar_cid


class MedicoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medico
        fields = [
            'id_medico',
            'username',
            'nome_completo',
            'email',
            'crm',
            'especialidade',
            'ativo',
            'criado_em',
        ]
        read_only_fields = ['id_medico', 'ativo', 'criado_em']


class MedicoRegistroSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        min_length=6,
        style={'input_type': 'password'},
    )

    class Meta:
        model = Medico
        fields = [
            'id_medico',
            'username',
            'nome_completo',
            'email',
            'password',
            'crm',
            'especialidade',
            'ativo',
            'criado_em',
        ]
        read_only_fields = ['id_medico', 'ativo', 'criado_em']

    def create(self, validated_data):
        password = validated_data.pop('password')
        validated_data['password_hash'] = make_password(password)
        return super().create(validated_data)


class MedicoUpdateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=False,
        min_length=6,
        style={'input_type': 'password'},
    )

    class Meta:
        model = Medico
        fields = [
            'id_medico',
            'username',
            'nome_completo',
            'email',
            'password',
            'crm',
            'especialidade',
            'ativo',
            'criado_em',
        ]
        read_only_fields = ['id_medico', 'username', 'ativo', 'criado_em']

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        if password:
            instance.password_hash = make_password(password)
        return super().update(instance, validated_data)


class PacienteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paciente
        fields = [
            'id_paciente',
            'nome_completo',
            'cpf',
            'data_nascimento',
            'sexo_biologico',
            'criado_em',
        ]
        read_only_fields = ['id_paciente', 'criado_em']

    def validate_cpf(self, value):
        digits = ''.join(ch for ch in value if ch.isdigit())
        if len(digits) != 11:
            raise serializers.ValidationError('O CPF deve conter exatamente 11 dígitos numéricos.')
        return digits


class CodigoCIDSerializer(serializers.ModelSerializer):
    class Meta:
        model = CodigoCID
        fields = [
            'id_cid',
            'codigo',
            'titulo_pt',
            'definicao_pt',
            'uri_oms',
            'sincronizado_em',
        ]
        read_only_fields = fields


class DiagnosticoSerializer(serializers.ModelSerializer):
    medico_nome = serializers.CharField(source='medico.nome_completo', read_only=True)
    paciente_nome = serializers.CharField(source='paciente.nome_completo', read_only=True)
    cid = serializers.PrimaryKeyRelatedField(
        queryset=CodigoCID.objects.all(),
        required=False,
    )
    codigo_cid = serializers.CharField(
        write_only=True,
        required=False,
        help_text='Código CID-11 (ex: 1D2Z). Se não existir localmente, será importado automaticamente da OMS.',
    )
    cid_detalhes = CodigoCIDSerializer(source='cid', read_only=True)

    class Meta:
        model = Diagnostico
        fields = [
            'id_diagnostico',
            'medico',
            'medico_nome',
            'paciente',
            'paciente_nome',
            'cid',
            'codigo_cid',
            'cid_detalhes',
            'sintomas_relatados',
            'status',
            'observacoes',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = [
            'id_diagnostico',
            'medico',
            'medico_nome',
            'paciente_nome',
            'cid_detalhes',
            'criado_em',
            'atualizado_em',
        ]

    def validate(self, attrs):
        codigo_cid = attrs.pop('codigo_cid', None)
        cid = attrs.get('cid')

        if codigo_cid:
            try:
                attrs['cid'] = obter_ou_importar_cid(codigo_cid)
            except CIDNotFoundError as exc:
                raise serializers.ValidationError({'codigo_cid': str(exc)}) from exc
            except WHOICDApiError as exc:
                raise serializers.ValidationError({'codigo_cid': str(exc)}) from exc
        elif not cid and self.instance is None:
            raise serializers.ValidationError(
                {'cid': 'Informe "cid" (ID local) ou "codigo_cid" (código CID-11).'}
            )

        return attrs
