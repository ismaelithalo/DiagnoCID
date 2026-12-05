import django_filters

from api.models import CodigoCID, Diagnostico, Paciente


class PacienteFilter(django_filters.FilterSet):
    nome_completo = django_filters.CharFilter(lookup_expr='icontains')
    cpf = django_filters.CharFilter(lookup_expr='icontains')

    class Meta:
        model = Paciente
        fields = ['nome_completo', 'cpf', 'sexo_biologico']


class CodigoCIDFilter(django_filters.FilterSet):
    codigo = django_filters.CharFilter(lookup_expr='icontains')
    titulo_pt = django_filters.CharFilter(lookup_expr='icontains')

    class Meta:
        model = CodigoCID
        fields = ['codigo', 'titulo_pt']


class DiagnosticoFilter(django_filters.FilterSet):
    paciente = django_filters.NumberFilter(field_name='paciente__id_paciente')
    medico = django_filters.NumberFilter(field_name='medico__id_medico')
    cid = django_filters.NumberFilter(field_name='cid__id_cid')
    codigo_cid = django_filters.CharFilter(field_name='cid__codigo', lookup_expr='icontains')
    status = django_filters.CharFilter(field_name='status', lookup_expr='iexact')
    data_inicio = django_filters.DateFilter(field_name='criado_em', lookup_expr='date__gte')
    data_fim = django_filters.DateFilter(field_name='criado_em', lookup_expr='date__lte')
    sintomas = django_filters.CharFilter(field_name='sintomas_relatados', lookup_expr='icontains')

    class Meta:
        model = Diagnostico
        fields = [
            'paciente',
            'medico',
            'cid',
            'codigo_cid',
            'status',
            'data_inicio',
            'data_fim',
            'sintomas',
        ]
