import re
import time
from urllib.parse import quote

import requests
from django.conf import settings

from api.models import CodigoCID

ICD11_RELEASE = '2024-01'
REQUEST_TIMEOUT = 15

_token_cache = {
    'access_token': None,
    'expires_at': 0.0,
}


class WHOICDApiError(Exception):
    """Erro ao comunicar com a API oficial da OMS (WHO ICD-API)."""


class CIDNotFoundError(WHOICDApiError):
    """Código CID-11 não encontrado na base local nem na API da OMS."""


def _strip_html(text):
    if not text:
        return ''
    return re.sub(r'<[^>]+>', '', text).strip()


def _to_https(uri):
    if uri and uri.startswith('http://id.who.int'):
        return uri.replace('http://id.who.int', 'https://id.who.int', 1)
    return uri


def _extract_value(field):
    if isinstance(field, dict):
        return field.get('@value', '')
    if isinstance(field, str):
        return field
    return ''


def get_access_token():
    """Obtém e faz cache em memória do token OAuth 2.0 da WHO ICD-API."""
    now = time.time()
    if _token_cache['access_token'] and now < _token_cache['expires_at']:
        return _token_cache['access_token']

    client_id = settings.WHO_ICD_CLIENT_ID
    client_secret = settings.WHO_ICD_CLIENT_SECRET
    token_url = settings.WHO_ICD_TOKEN_URL

    if not client_id or not client_secret:
        raise WHOICDApiError(
            'Credenciais WHO_ICD_CLIENT_ID e WHO_ICD_CLIENT_SECRET não configuradas.'
        )

    payload = {
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': 'icdapi_access',
        'grant_type': 'client_credentials',
    }

    try:
        response = requests.post(token_url, data=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        raise WHOICDApiError(f'Falha na autenticação com a WHO ICD-API: {exc}') from exc

    access_token = data.get('access_token')
    if not access_token:
        raise WHOICDApiError('A resposta de autenticação da OMS não retornou access_token.')

    expires_in = int(data.get('expires_in', 3600))
    _token_cache['access_token'] = access_token
    _token_cache['expires_at'] = now + max(expires_in - 60, 60)
    return access_token


def _get_headers():
    return {
        'Authorization': f'Bearer {get_access_token()}',
        'Accept': 'application/json',
        'Accept-Language': 'pt',
        'API-Version': 'v2',
    }


def _who_get(url, params=None):
    try:
        response = requests.get(
            _to_https(url),
            headers=_get_headers(),
            params=params,
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise WHOICDApiError(f'Erro de conexão com a WHO ICD-API: {exc}') from exc

    if response.status_code == 404:
        return None

    if not response.ok:
        raise WHOICDApiError(
            f'WHO ICD-API retornou HTTP {response.status_code}: {response.text[:300]}'
        )

    return response.json()


def buscar_oms(termo, limite=10):
    """Realiza busca semântica em português na WHO ICD-11 MMS API."""
    base_url = settings.WHO_ICD_API_BASE_URL.rstrip('/')
    search_url = f'{base_url}/release/11/{ICD11_RELEASE}/mms/search'
    data = _who_get(search_url, params={'q': termo})

    if not data:
        return []

    resultados = []
    for item in data.get('destinationEntities', [])[:limite]:
        codigo = (item.get('theCode') or '').strip()
        if not codigo:
            continue
        resultados.append({
            'codigo': codigo,
            'titulo_pt': _strip_html(item.get('title', '')),
            'uri_oms': item.get('id', ''),
            'score': item.get('score'),
        })

    return resultados


def buscar_entidade_por_codigo(codigo):
    """Consulta os metadados completos de um código CID-11 na WHO ICD-API."""
    codigo_norm = codigo.strip().upper()
    base_url = settings.WHO_ICD_API_BASE_URL.rstrip('/')
    codeinfo_url = f'{base_url}/release/11/{ICD11_RELEASE}/mms/codeinfo/{quote(codigo_norm)}'

    entity_uri = None
    info = _who_get(codeinfo_url)
    if info and info.get('stemId'):
        entity_uri = info['stemId']
    else:
        # Fallback via busca textual caso codeinfo não resolva diretamente
        resultados = buscar_oms(codigo_norm, limite=10)
        for item in resultados:
            if item['codigo'].upper() == codigo_norm:
                entity_uri = item['uri_oms']
                break

    if not entity_uri:
        raise CIDNotFoundError(f'Código CID-11 "{codigo_norm}" não encontrado na OMS.')

    entity = _who_get(entity_uri)
    if not entity:
        raise CIDNotFoundError(f'Detalhes do código CID-11 "{codigo_norm}" não encontrados na OMS.')

    return {
        'codigo': (entity.get('code') or codigo_norm).strip().upper(),
        'titulo_pt': _strip_html(_extract_value(entity.get('title'))),
        'definicao_pt': _strip_html(_extract_value(entity.get('definition'))) or None,
        'uri_oms': entity.get('@id', entity_uri),
        'children': entity.get('child', []),
    }


def obter_ou_importar_cid(codigo):
    """Retorna CodigoCID do cache local ou importa automaticamente da WHO ICD-API."""
    codigo_norm = codigo.strip().upper()
    cid_local = CodigoCID.objects.filter(codigo__iexact=codigo_norm).first()
    if cid_local:
        return cid_local

    dados = buscar_entidade_por_codigo(codigo_norm)
    cid_obj, _ = CodigoCID.objects.update_or_create(
        codigo=dados['codigo'],
        defaults={
            'titulo_pt': dados['titulo_pt'] or dados['codigo'],
            'definicao_pt': dados['definicao_pt'],
            'uri_oms': dados['uri_oms'],
        },
    )
    return cid_obj


def buscar_subtipos_oms(codigo, limite=20):
    """Consulta as entidades filhas (subcategorias) de um código CID-11 na OMS."""
    dados = buscar_entidade_por_codigo(codigo)
    child_uris = dados.get('children', [])[:limite]

    subtipos = []
    for child_uri in child_uris:
        child = _who_get(child_uri)
        if not child:
            continue
        subtipos.append({
            'codigo': (child.get('code') or '').strip(),
            'titulo_pt': _strip_html(_extract_value(child.get('title'))),
            'definicao_pt': _strip_html(_extract_value(child.get('definition'))) or None,
            'uri_oms': child.get('@id', child_uri),
        })

    return {
        'codigo': dados['codigo'],
        'titulo_pt': dados['titulo_pt'],
        'uri_oms': dados['uri_oms'],
        'subtipos': subtipos,
    }
