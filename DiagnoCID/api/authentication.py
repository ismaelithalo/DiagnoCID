import base64
import binascii

from django.contrib.auth.hashers import check_password
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions

from api.models import Medico


class MedicoBasicAuthentication(authentication.BaseAuthentication):
    """Autenticação HTTP Basic baseada no model Medico."""

    www_authenticate_realm = 'DiagnoCID'

    def authenticate(self, request):
        auth_header = authentication.get_authorization_header(request).split()

        if not auth_header or auth_header[0].lower() != b'basic':
            return None

        if len(auth_header) == 1:
            raise exceptions.AuthenticationFailed(
                'Cabeçalho Basic inválido. Nenhuma credencial fornecida.'
            )
        if len(auth_header) > 2:
            raise exceptions.AuthenticationFailed(
                'Cabeçalho Basic inválido. As credenciais não devem conter espaços.'
            )

        try:
            decoded = base64.b64decode(auth_header[1]).decode('utf-8')
        except (TypeError, UnicodeDecodeError, binascii.Error):
            raise exceptions.AuthenticationFailed(
                'Cabeçalho Basic inválido. Erro ao decodificar base64.'
            )

        username, separator, password = decoded.partition(':')
        if not separator:
            raise exceptions.AuthenticationFailed(
                'Cabeçalho Basic inválido. Formato esperado: usuario:senha.'
            )

        try:
            medico = Medico.objects.get(username=username)
        except Medico.DoesNotExist:
            raise exceptions.AuthenticationFailed('Usuário ou senha inválidos.')

        if not medico.ativo:
            raise exceptions.AuthenticationFailed('Usuário inativo.')

        if not check_password(password, medico.password_hash):
            raise exceptions.AuthenticationFailed('Usuário ou senha inválidos.')

        return (medico, None)

    def authenticate_header(self, request):
        return f'Basic realm="{self.www_authenticate_realm}"'


class MedicoBasicAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = 'api.authentication.MedicoBasicAuthentication'
    name = 'basicAuth'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'http',
            'scheme': 'basic',
        }
