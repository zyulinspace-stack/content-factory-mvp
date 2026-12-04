"""Buffer public API. Secrets remain server-side; mutations are never retried."""
import hashlib
import ipaddress
import json
import os
import socket
from datetime import datetime, timezone
from urllib.parse import urlsplit
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler

ENDPOINT = 'https://api.buffer.com'

def stamp():
    return datetime.now(timezone.utc).isoformat()

def key(data):
    p = data / 'buffer-key'
    return os.getenv('BUFFER_API_KEY') or (p.read_text().strip() if p.exists() else '')

def save_key(data, value):
    value = value.strip()
    if len(value) < 20 or any(c.isspace() for c in value):
        raise ValueError('Некорректный ключ Buffer')
    p = data / 'buffer-key'
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.chmod(p, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write(value)
    (data / 'buffer-status.json').unlink(missing_ok=True)

def query(data, document, variables=None):
    token = key(data)
    if not token:
        raise ValueError('Добавьте API-ключ Buffer в Подключениях')
    req = Request(ENDPOINT, data=json.dumps({'query': document, 'variables': variables or {}}).encode(),
                  headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    try:
        with urlopen(req, timeout=45) as r:
            result = json.load(r)
    except Exception as e:
        raise ValueError('Buffer не ответил: ' + type(e).__name__) from None
    if result.get('errors'):
        # Never echo provider request headers, token or entire response.
        raise ValueError('Buffer API: ' + str(result['errors'][0].get('message', 'Ошибка'))[:350].replace(token, '[скрыто]'))
    return result['data']

def connect(data):
    (data / 'buffer-status.json').write_text(json.dumps({'channels': [], 'checked_at': None, 'error': 'Проверка ещё не завершена'}))
    orgs = query(data, '{ account { organizations { id } } }')['account']['organizations']
    channels = []
    for org in orgs:
        rows = query(data, 'query($input: ChannelsInput!){channels(input:$input){id name service serviceId externalLink organizationId isDisconnected isLocked isQueuePaused}}',
                     {'input': {'organizationId': org['id']}})['channels']
        channels.extend(rows)
    result = {'checked_at': stamp(), 'channels': channels, 'error': None}
    (data / 'buffer-status.json').write_text(json.dumps(result, ensure_ascii=False))
    return result

def status(data):
    p = data / 'buffer-status.json'
    result = json.loads(p.read_text()) if p.exists() else {'channels': [], 'checked_at': None}
    return {**result, 'key_saved': bool(key(data)), 'media_requirement': 'Публичная HTTPS-ссылка на проверенный MP4',
            'automatic': False}

def resolve_channel(data, network, account):
    matches = [c for c in status(data)['channels'] if c['service'] == network and
               (c['name'].lstrip('@').lower() == account.lstrip('@').lower() or
                (c.get('externalLink') or '').rstrip('/').split('/')[-1].lstrip('@').lower() == account.lstrip('@').lower())]
    if len(matches) != 1:
        raise ValueError('В Buffer не найден однозначный канал ' + account + '. Обновите подключение.')
    ch = matches[0]
    if ch['isDisconnected'] or ch['isLocked'] or ch['isQueuePaused']:
        raise ValueError('Канал Buffer отключён, заблокирован или приостановлен')
    return ch

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Нужна прямая ссылка на MP4, без перенаправлений')

def verify_media(url, expected_hash):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError('Нужна публичная HTTPS-ссылка на MP4')
    try:
        addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise ValueError('Хост видео недоступен') from None
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('Локальные адреса для Buffer не подходят')
    digest = hashlib.sha256()
    total = 0
    with build_opener(NoRedirect()).open(url, timeout=45) as r:
        while True:
            block = r.read(65536)
            if not block:
                break
            total += len(block)
            if total > 70 * 1024 * 1024:
                raise ValueError('Удалённый файл больше 70 МБ')
            digest.update(block)
    if digest.hexdigest() != expected_hash:
        raise ValueError('По ссылке другой файл: SHA-256 не совпал с загруженным MP4')
    return {'url': url, 'sha256': expected_hash, 'checked_at': stamp()}

def payload(job, item, channel):
    remote = item.get('buffer_media', {})
    if not remote.get('url') or remote.get('sha256') != item['media']['sha256']:
        raise ValueError('Сначала подключите публичную ссылку на этот MP4')
    net = job['network']
    metadata = {'instagram': {'type': 'reel', 'shouldShareToFeed': True}} if net == 'instagram' else {
        'youtube': {'type': 'short', 'title': item['title'][:100], 'categoryId': '28',
                    'privacy': 'public', 'madeForKids': False, 'notifySubscribers': True}}
    return {'channelId': channel['id'], 'text': item['caption'], 'assets': [{'video': {'url': remote['url']}}],
            'metadata': metadata, 'mode': 'customScheduled', 'schedulingType': 'automatic',
            'dueAt': job['due'], 'needsApproval': False, 'saveToDraft': False}

def create(data, post):
    doc = '''mutation($input:CreatePostInput!){createPost(input:$input){__typename
      ... on PostActionSuccess {post{id status channelId externalLink dueAt}}
      ... on InvalidInputError {message} ... on LimitReachedError {message}
      ... on UnauthorizedError {message} ... on UnexpectedError {message}
      ... on NotFoundError {message} ... on RestProxyError {message}}}'''
    result = query(data, doc, {'input': post})['createPost']
    if result.get('__typename') != 'PostActionSuccess' or not result.get('post', {}).get('id'):
        raise ValueError('Buffer: ' + str(result.get('message', 'Не подтверждена отправка'))[:350])
    return result['post']

def get_post(data, post_id):
    return query(data, 'query($input:PostInput!){post(input:$input){id status channelId externalLink sentAt error{message}}}',
                 {'input': {'id': post_id}})['post']

def fetch_metrics(data, brand):
    """Personal experimental API; preserve missing values and provider timestamps."""
    channels = [resolve_channel(data,n,brand[n]) for n in ('instagram','youtube')]
    rows=[]; skipped=0
    doc='''query($input:PostsInput!,$after:String){posts(input:$input,first:50,after:$after){
      edges{node{id text channelId externalLink sentAt metricsUpdatedAt metrics{type value unit}}}
      pageInfo{hasNextPage endCursor}}}'''
    for ch in channels:
        after=None
        for page in range(10):
            result=query(data,doc,{'input':{'organizationId':ch['organizationId'],'filter':{'channelIds':[ch['id']],'status':['sent']}},'after':after})['posts']
            for edge in result['edges']:
                p=edge['node']
                if not p.get('metricsUpdatedAt') or not p.get('metrics'):
                    skipped+=1;continue
                values={m['type']:m['value'] for m in p['metrics'] if m.get('unit')=='count'}
                r={'network':ch['service'],'account':brand[ch['service']],'post_id':p['id'],
                   'title':(p.get('text') or 'Без описания')[:120],'url':p.get('externalLink'),
                   'published_at':p.get('sentAt'),'as_of':p['metricsUpdatedAt'],'window':'lifetime',
                   'source':'Buffer API · экспериментальные метрики'}
                for dst,src in [('views','views'),('saves','saves'),('shares','shares'),('followers','follows')]:
                    v=values.get(src)
                    r[dst]=int(v) if isinstance(v,(int,float)) and not isinstance(v,bool) and v>=0 and float(v).is_integer() else None
                r['leads']=None;rows.append(r)
            if not result['pageInfo']['hasNextPage']:break
            cursor=result['pageInfo']['endCursor']
            if not cursor or cursor==after:raise ValueError('Buffer вернул некорректную пагинацию')
            after=cursor
        else:raise ValueError('Более 500 постов в канале. Нужен ограниченный период импорта.')
    return rows,skipped
