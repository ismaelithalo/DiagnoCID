# DiagnoCID

Projeto da disciplina de Programação para Web II. Trata-se de uma API RESTful desenvolvida em Python com Django e Django REST Framework (DRF), integrada à API oficial da Organização Mundial da Saúde (WHO ICD-API) para consulta de códigos CID-11 em português e apoio ao registro de diagnósticos clínicos.

## Como funciona o projeto

A aplicação organiza o fluxo clínico em quatro recursos principais:

1. **Médicos:** profissionais se cadastram na API e utilizam suas credenciais (`username` e senha) via HTTP Basic Authentication para acessar os demais endpoints.
2. **Pacientes:** qualquer médico autenticado pode cadastrar, consultar, editar e listar o histórico de diagnósticos dos pacientes. Um paciente não pode ser excluído enquanto possuir diagnósticos vinculados.
3. **Códigos CID-11:** funciona como um catálogo local em cache integrado à WHO ICD-API. Ao consultar um código que ainda não está salvo no banco local, a API busca automaticamente os dados oficiais na OMS em português e grava localmente. Também é possível pesquisar termos diretamente na OMS e consultar subcategorias (subtipos).
4. **Diagnósticos:** vinculam um médico, um paciente e um código CID-11, armazenando sintomas relatados, observações e status (`INVESTIGACAO`, `CONFIRMADO` ou `DESCARTADO`). Apenas o médico autor pode editar ou excluir o próprio diagnóstico. A API também oferece um endpoint de sugestão híbrida que combina resultados em tempo real da OMS com os códigos mais confirmados na base local para sintomas parecidos.

## Tecnologias utilizadas

- Python 3
- Django e Django REST Framework (DRF)
- django-filter (filtros de consulta)
- drf-spectacular (geração do schema OpenAPI 3.0, Swagger UI e ReDoc)
- requests (integração HTTP com a WHO ICD-API)
- python-dotenv (leitura de variáveis de ambiente)
- SQLite (banco de dados de desenvolvimento)

## Como executar localmente

### 1. Ambiente virtual e dependências

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r DiagnoCID/requirements.txt
```

### 2. Variáveis de ambiente

Copie o arquivo `.env.example` para `.env` na raiz do repositório e preencha suas credenciais da WHO ICD-API:

```bash
cp .env.example .env
```

Variáveis esperadas no `.env`:

- `SECRET_KEY`: chave secreta do Django.
- `DEBUG`: `True` para desenvolvimento.
- `ALLOWED_HOSTS`: hosts permitidos separados por vírgula (ex.: `localhost,127.0.0.1`).
- `WHO_ICD_CLIENT_ID` e `WHO_ICD_CLIENT_SECRET`: credenciais OAuth 2.0 obtidas no portal da WHO ICD-API.
- `WHO_ICD_TOKEN_URL`: endpoint de autenticação OAuth 2.0 da OMS.
- `WHO_ICD_API_BASE_URL`: URL base da API ICD da OMS.

### 3. Banco de dados e servidor

```bash
python DiagnoCID/manage.py migrate
python DiagnoCID/manage.py runserver
```

Para executar os testes automatizados:

```bash
python DiagnoCID/manage.py test api
```

## Autenticação

Com exceção do cadastro de médicos (`POST /api/v1/medicos/registro/`) e da documentação (`/api/v1/schema/`, `/api/v1/docs/` e `/api/v1/redoc/`), todas as rotas exigem **HTTP Basic Authentication**:

```text
Authorization: Basic <base64(username:password)>
```

No Swagger UI (`/api/v1/docs/`), basta clicar no botão **Authorize** e informar o `username` e a senha do médico cadastrado.

## Rotas da API

Todas as rotas estão versionadas sob o prefixo `/api/v1/`.

### Profissionais de Saúde (`/api/v1/medicos/`)

| Método | Rota | Descrição |
| --- | --- | --- |
| `POST` | `/api/v1/medicos/registro/` | Cadastrar novo médico (acesso público). |
| `GET` | `/api/v1/medicos/` | Listar médicos cadastrados (somente leitura). |
| `GET` | `/api/v1/medicos/{id}/` | Consultar detalhes de um médico. |
| `GET` | `/api/v1/medicos/me/` | Consultar o perfil do médico autenticado. |
| `PATCH` | `/api/v1/medicos/me/` | Atualizar dados do próprio perfil autenticado. |

### Pacientes (`/api/v1/pacientes/`)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/api/v1/pacientes/` | Listar pacientes (aceita `?search=`, `?nome_completo=` e `?cpf=`). |
| `POST` | `/api/v1/pacientes/` | Cadastrar novo paciente. |
| `GET` | `/api/v1/pacientes/{id}/` | Consultar detalhes de um paciente. |
| `PUT` | `/api/v1/pacientes/{id}/` | Atualizar todos os dados de um paciente. |
| `PATCH` | `/api/v1/pacientes/{id}/` | Atualizar parcialmente os dados de um paciente. |
| `DELETE` | `/api/v1/pacientes/{id}/` | Excluir paciente (retorna `409 Conflict` se houver diagnósticos vinculados). |
| `GET` | `/api/v1/pacientes/{id}/diagnosticos/` | Listar todo o histórico de diagnósticos do paciente. |

### Catálogo e Integração CID-11 (`/api/v1/cids/`)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/api/v1/cids/` | Listar códigos CID-11 salvos localmente (aceita `?search=`, `?codigo=` e `?titulo_pt=`). |
| `GET` | `/api/v1/cids/{codigo}/` | Consultar detalhes de um código CID-11 (usa o cache local ou importa automaticamente da OMS). |
| `GET` | `/api/v1/cids/buscar-oms/?q={termo}` | Realizar busca semântica em português diretamente na WHO ICD-API. |
| `GET` | `/api/v1/cids/{codigo}/subtipos/` | Consultar subcategorias (entidades filhas) de um código na hierarquia MMS da OMS. |

### Diagnósticos e Apoio à Decisão (`/api/v1/diagnosticos/`)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/api/v1/diagnosticos/` | Listar diagnósticos (filtros: `paciente`, `medico`, `cid`, `codigo_cid`, `status`, `data_inicio`, `data_fim`, `sintomas` e `search`). |
| `POST` | `/api/v1/diagnosticos/` | Registrar diagnóstico (aceita `cid` local ou `codigo_cid`, importando da OMS automaticamente se necessário). |
| `GET` | `/api/v1/diagnosticos/{id}/` | Consultar detalhes de um diagnóstico. |
| `PUT` | `/api/v1/diagnosticos/{id}/` | Atualizar integralmente um diagnóstico (restrito ao médico autor). |
| `PATCH` | `/api/v1/diagnosticos/{id}/` | Atualizar parcialmente um diagnóstico, como mudar `status` para `CONFIRMADO` (restrito ao médico autor). |
| `DELETE` | `/api/v1/diagnosticos/{id}/` | Excluir um diagnóstico (restrito ao médico autor). |
| `GET` | `/api/v1/diagnosticos/sugerir/?sintomas={texto}` | Sugerir códigos CID-11 combinando busca na OMS e diagnósticos confirmados na base local. |

### Documentação Interativa

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/api/v1/schema/` | Baixar a especificação OpenAPI 3.0. |
| `GET` | `/api/v1/docs/` | Acessar a interface interativa Swagger UI. |
| `GET` | `/api/v1/redoc/` | Acessar a documentação em formato ReDoc. |

