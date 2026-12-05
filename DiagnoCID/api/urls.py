from rest_framework.routers import DefaultRouter

from api.views import (
    CodigoCIDViewSet,
    DiagnosticoViewSet,
    MedicoViewSet,
    PacienteViewSet,
)

app_name = 'api'

router = DefaultRouter()
router.register(r'medicos', MedicoViewSet, basename='medico')
router.register(r'pacientes', PacienteViewSet, basename='paciente')
router.register(r'cids', CodigoCIDViewSet, basename='cid')
router.register(r'diagnosticos', DiagnosticoViewSet, basename='diagnostico')

urlpatterns = router.urls
