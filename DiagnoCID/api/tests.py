import base64
from unittest.mock import patch

from rest_framework import status
from rest_framework.test import APITestCase

from api.models import CodigoCID, Diagnostico, Medico, Paciente


def basic_auth_header(username, password):
    token = base64.b64encode(f'{username}:{password}'.encode('utf-8')).decode('utf-8')
    return f'Basic {token}'


class DiagnoCIDApiTests(APITestCase):
    def setUp(self):
        self.medico1_data = {
            'username': 'dr_ana',
            'nome_completo': 'Dra. Ana Silva',
            'email': 'ana@hospital.com',
            'password': 'senha_segura_123',
            'crm': 'CRM-SP-12345',
            'especialidade': 'Clínica Médica',
        }
        self.medico2_data = {
            'username': 'dr_carlos',
            'nome_completo': 'Dr. Carlos Souza',
            'email': 'carlos@hospital.com',
            'password': 'outra_senha_123',
            'crm': 'CRM-RJ-54321',
            'especialidade': 'Infectologia',
        }
        resp1 = self.client.post('/api/v1/medicos/registro/', self.medico1_data, format='json')
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)
        self.medico1_id = resp1.data['id_medico']

        resp2 = self.client.post('/api/v1/medicos/registro/', self.medico2_data, format='json')
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        self.medico2_id = resp2.data['id_medico']

        self.auth1 = basic_auth_header('dr_ana', 'senha_segura_123')
        self.auth2 = basic_auth_header('dr_carlos', 'outra_senha_123')

        self.cid = CodigoCID.objects.create(
            codigo='1D2Z',
            titulo_pt='Febre da dengue, não especificada',
            definicao_pt='Doença viral transmitida por mosquito.',
            uri_oms='http://id.who.int/icd/release/11/2024-01/mms/1959883044/unspecified',
        )

    def test_acesso_negado_sem_autenticacao(self):
        resp = self.client.get('/api/v1/medicos/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_medico_me_get_e_patch(self):
        self.client.credentials(HTTP_AUTHORIZATION=self.auth1)
        resp = self.client.get('/api/v1/medicos/me/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['username'], 'dr_ana')
        self.assertNotIn('password_hash', resp.data)

        patch_resp = self.client.patch(
            '/api/v1/medicos/me/',
            {'especialidade': 'Cardiologia'},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data['especialidade'], 'Cardiologia')

    def test_paciente_crud_e_bloqueio_exclusao_com_diagnostico(self):
        self.client.credentials(HTTP_AUTHORIZATION=self.auth1)
        resp = self.client.post(
            '/api/v1/pacientes/',
            {
                'nome_completo': 'João Pereira',
                'cpf': '12345678901',
                'data_nascimento': '1990-05-20',
                'sexo_biologico': 'M',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        paciente_id = resp.data['id_paciente']

        # Busca por nome
        list_resp = self.client.get('/api/v1/pacientes/?search=João')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data), 1)

        # Cria diagnóstico vinculado
        diag_resp = self.client.post(
            '/api/v1/diagnosticos/',
            {
                'paciente': paciente_id,
                'cid': self.cid.id_cid,
                'sintomas_relatados': 'Febre alta, dor retro-orbital e mialgia',
                'status': 'INVESTIGACAO',
            },
            format='json',
        )
        self.assertEqual(diag_resp.status_code, status.HTTP_201_CREATED)

        # Histórico do paciente
        hist_resp = self.client.get(f'/api/v1/pacientes/{paciente_id}/diagnosticos/')
        self.assertEqual(hist_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(hist_resp.data), 1)

        # Exclusão bloqueada
        del_resp = self.client.delete(f'/api/v1/pacientes/{paciente_id}/')
        self.assertEqual(del_resp.status_code, status.HTTP_409_CONFLICT)

    def test_diagnostico_restrito_ao_autor_e_sugerir(self):
        paciente = Paciente.objects.create(
            nome_completo='Maria Oliveira',
            cpf='98765432100',
            data_nascimento='1985-10-10',
            sexo_biologico='F',
        )
        self.client.credentials(HTTP_AUTHORIZATION=self.auth1)
        create_resp = self.client.post(
            '/api/v1/diagnosticos/',
            {
                'paciente': paciente.id_paciente,
                'cid': self.cid.id_cid,
                'sintomas_relatados': 'Febre alta e dor no corpo',
                'status': 'INVESTIGACAO',
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        diag_id = create_resp.data['id_diagnostico']

        # Outro médico não pode editar nem excluir
        self.client.credentials(HTTP_AUTHORIZATION=self.auth2)
        forbid_patch = self.client.patch(
            f'/api/v1/diagnosticos/{diag_id}/',
            {'status': 'CONFIRMADO'},
            format='json',
        )
        self.assertEqual(forbid_patch.status_code, status.HTTP_403_FORBIDDEN)

        # Autor pode atualizar para CONFIRMADO
        self.client.credentials(HTTP_AUTHORIZATION=self.auth1)
        ok_patch = self.client.patch(
            f'/api/v1/diagnosticos/{diag_id}/',
            {'status': 'CONFIRMADO'},
            format='json',
        )
        self.assertEqual(ok_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_patch.data['status'], 'CONFIRMADO')

        # Motor de sugestão híbrida (mockando WHO ICD-API)
        with patch('api.views.buscar_oms', return_value=[{'codigo': '1D2Z', 'titulo_pt': 'Febre da dengue'}]):
            sug_resp = self.client.get('/api/v1/diagnosticos/sugerir/?sintomas=febre alta')
        self.assertEqual(sug_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(sug_resp.data['sugestoes_oms']), 1)
        self.assertEqual(len(sug_resp.data['sugestoes_base_local']), 1)
        self.assertEqual(sug_resp.data['sugestoes_base_local'][0]['codigo'], '1D2Z')

    def test_documentacao_swagger_e_schema_publicos(self):
        root_resp = self.client.get('/')
        self.assertEqual(root_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(root_resp.data['status'], 'online')
        self.assertIn('swagger', root_resp.data['docs'])

        schema_resp = self.client.get('/api/v1/schema/')
        self.assertEqual(schema_resp.status_code, status.HTTP_200_OK)

        docs_resp = self.client.get('/api/v1/docs/')
        self.assertEqual(docs_resp.status_code, status.HTTP_200_OK)

