import re

from django.db.models import Count, ProtectedError, Q
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import filters, mixins, permissions, status, viewsets
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.response import Response

from api.filters import CodigoCIDFilter, DiagnosticoFilter, PacienteFilter
from api.models import CodigoCID, Diagnostico, Medico, Paciente
from api.permissions import IsDiagnosticoAuthor
from api.serializers import (
    CodigoCIDSerializer,
    DiagnosticoSerializer,
    MedicoRegistroSerializer,
    MedicoSerializer,
    MedicoUpdateSerializer,
    PacienteSerializer,
)
from api.services.who_icd import (
    CIDNotFoundError,
    WHOICDApiError,
    buscar_oms,
    buscar_subtipos_oms,
    obter_ou_importar_cid,
)


@extend_schema(exclude=True)
@api_view(['GET'])
@authentication_classes([])
@permission_classes([permissions.AllowAny])
def api_root(request):
    return Response(
        {
            'name': 'DiagnoCID API',
            'version': '1.0.0',
            'status': 'online',
            'docs': {
                'swagger': request.build_absolute_uri('/api/v1/docs/'),
                'redoc': request.build_absolute_uri('/api/v1/redoc/'),
                'schema': request.build_absolute_uri('/api/v1/schema/'),
            },
            'endpoints': {
                'api_v1': request.build_absolute_uri('/api/v1/'),
            },
        }
    )


class MedicoViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Medico.objects.all().order_by('nome_completo')
    serializer_class = MedicoSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['especialidade', 'ativo']
    search_fields = ['nome_completo', 'crm', 'especialidade', 'username']

    @extend_schema(
        request=MedicoRegistroSerializer,
        responses={201: MedicoSerializer},
        auth=[],
    )
    @action(
        detail=False,
        methods=['post'],
        url_path='registro',
        permission_classes=[permissions.AllowAny],
        authentication_classes=[],
    )
    def registro(self, request):
        serializer = MedicoRegistroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        medico = serializer.save()
        return Response(MedicoSerializer(medico).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=MedicoUpdateSerializer,
        responses={200: MedicoSerializer},
    )
    @action(detail=False, methods=['get', 'patch'], url_path='me')
    def me(self, request):
        medico = request.user
        if request.method == 'GET':
            return Response(MedicoSerializer(medico).data)

        serializer = MedicoUpdateSerializer(medico, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(MedicoSerializer(medico).data)


class PacienteViewSet(viewsets.ModelViewSet):
    queryset = Paciente.objects.all().order_by('nome_completo')
    serializer_class = PacienteSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = PacienteFilter
    search_fields = ['nome_completo', 'cpf']
    ordering_fields = ['nome_completo', 'criado_em', 'data_nascimento']

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            self.perform_destroy(instance)
        except ProtectedError:
            return Response(
                {
                    'detail': (
                        'Não é possível excluir o paciente pois existem diagnósticos vinculados.'
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'], url_path='diagnosticos')
    def diagnosticos(self, request, pk=None):
        paciente = self.get_object()
        qs = (
            Diagnostico.objects.filter(paciente=paciente)
            .select_related('medico', 'paciente', 'cid')
            .order_by('-criado_em')
        )
        serializer = DiagnosticoSerializer(qs, many=True)
        return Response(serializer.data)


class CodigoCIDViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = CodigoCID.objects.all().order_by('codigo')
    serializer_class = CodigoCIDSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'codigo'
    lookup_value_regex = '[^/]+'
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_class = CodigoCIDFilter
    search_fields = ['codigo', 'titulo_pt']

    def retrieve(self, request, *args, **kwargs):
        codigo = kwargs.get(self.lookup_field, '').strip()
        try:
            cid = obter_ou_importar_cid(codigo)
        except CIDNotFoundError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except WHOICDApiError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        serializer = self.get_serializer(cid)
        return Response(serializer.data)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name='q',
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=True,
                description='Termo para busca semântica em português na WHO ICD-API.',
            )
        ]
    )
    @action(detail=False, methods=['get'], url_path='buscar-oms')
    def buscar_oms_view(self, request):
        termo = request.query_params.get('q', '').strip()
        if not termo:
            return Response(
                {'detail': 'O parâmetro de consulta "q" é obrigatório.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            resultados = buscar_oms(termo)
        except WHOICDApiError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response({'termo': termo, 'total': len(resultados), 'resultados': resultados})

    @action(detail=True, methods=['get'], url_path='subtipos')
    def subtipos(self, request, codigo=None):
        try:
            dados = buscar_subtipos_oms(codigo)
        except CIDNotFoundError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except WHOICDApiError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(dados)


class DiagnosticoViewSet(viewsets.ModelViewSet):
    queryset = (
        Diagnostico.objects.all()
        .select_related('medico', 'paciente', 'cid')
        .order_by('-criado_em')
    )
    serializer_class = DiagnosticoSerializer
    permission_classes = [permissions.IsAuthenticated, IsDiagnosticoAuthor]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = DiagnosticoFilter
    search_fields = ['sintomas_relatados', 'observacoes']
    ordering_fields = ['criado_em', 'atualizado_em', 'status']

    def perform_create(self, serializer):
        serializer.save(medico=self.request.user)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name='sintomas',
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=True,
                description='Descrição dos sintomas para sugestão híbrida (OMS + base local).',
            )
        ]
    )
    @action(detail=False, methods=['get'], url_path='sugerir')
    def sugerir(self, request):
        sintomas = request.query_params.get('sintomas', '').strip()
        if not sintomas:
            return Response(
                {'detail': 'O parâmetro de consulta "sintomas" é obrigatório.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 1. Sugestões em tempo real via WHO ICD-API
        erro_oms = None
        try:
            sugestoes_oms = buscar_oms(sintomas, limite=10)
        except WHOICDApiError as exc:
            sugestoes_oms = []
            erro_oms = str(exc)

        # 2. Frequência de códigos CID confirmados localmente para sintomas semelhantes
        termos = [t for t in re.findall(r'\w+', sintomas.lower()) if len(t) >= 3]
        query = Q()
        for termo in termos:
            query |= Q(sintomas_relatados__icontains=termo)

        sugestoes_locais = []
        if termos:
            agregados = (
                Diagnostico.objects.filter(status='CONFIRMADO')
                .filter(query)
                .values('cid__id_cid', 'cid__codigo', 'cid__titulo_pt', 'cid__uri_oms')
                .annotate(frequencia=Count('id_diagnostico'))
                .order_by('-frequencia')[:10]
            )
            sugestoes_locais = [
                {
                    'id_cid': item['cid__id_cid'],
                    'codigo': item['cid__codigo'],
                    'titulo_pt': item['cid__titulo_pt'],
                    'uri_oms': item['cid__uri_oms'],
                    'frequencia_confirmados': item['frequencia'],
                }
                for item in agregados
            ]

        payload = {
            'sintomas': sintomas,
            'sugestoes_oms': sugestoes_oms,
            'sugestoes_base_local': sugestoes_locais,
        }
        if erro_oms:
            payload['aviso_oms'] = erro_oms

        return Response(payload)
