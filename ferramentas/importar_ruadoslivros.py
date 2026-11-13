#!/usr/bin/env python3
"""Livrarias e alfarrabistas da Rua dos Livros entram na base comum (a mesma regra das salas da Lagenda e dos recintos do asfeiras).

Uso: python3 ferramentas/importar_ruadoslivros.py [endereço ou ficheiro]
     (sem argumento lê https://ruadoslivros.com/livrarias.csv)

Lê o diretório publicado da Rua dos Livros (/livrarias.csv: só dados que já são públicos no site). Lá, quem anuncia
como livraria ou alfarrabista entra sozinho no diretório, «a confirmar», e fica para sempre (regra comum de
6/11/2026, docs/comum/entidades-entram-sozinhas.md no asfeiras).

Cada livraria que já é uma entidade da base (uma sala da Lagenda com o mesmo nome no mesmo concelho, o mesmo site
ou o mesmo email) não se repete: ganha só a linha «livraria na Rua dos Livros» em fontes.csv. As outras ficam com o
id «livraria-<slug da Rua>». Pode repetir-se sem duplicar; o que deixa de vir fica, marcado «arquivo:».
"""
import sys, os, io, csv, datetime, urllib.request
from urllib.parse import urlparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import ler_tabela, escrever_tabela, chave

ORIGEM = 'ruadoslivros'
URL = 'https://ruadoslivros.com/livrarias.csv'
HOJE = datetime.date.today().isoformat()
TIPOS = {'usados': 'livros usados', 'alfarrabista': 'alfarrabista', 'mista': 'novos e usados', 'solidaria': 'livraria solidária'}

if len(sys.argv) > 2:
    sys.exit(__doc__)
fonte = sys.argv[1] if len(sys.argv) == 2 else URL
if fonte.startswith('http'):
    pedido = urllib.request.Request(fonte, headers={'User-Agent': 'entidades (base comum asfeiras/Lagenda/Rua dos Livros)'})
    texto = urllib.request.urlopen(pedido, timeout=60).read().decode('utf-8-sig')
else:
    texto = open(fonte, encoding='utf-8-sig').read()
livrarias = list(csv.DictReader(io.StringIO(texto), delimiter=';'))
if not livrarias or 'slug' not in livrarias[0]:
    sys.exit('O ficheiro não parece o /livrarias.csv da Rua dos Livros: nada mudou.')


def dominio(u):
    h = urlparse(u if '://' in (u or '') else 'https://' + (u or '')).netloc.lower()
    return h[4:] if h.startswith('www.') else h


base = [x for x in ler_tabela('entidades') if not x.get('fonte', '').startswith(ORIGEM + ':')]
conc_cm = {chave(x['concelho']): x['concelho'] for x in base if x['tipo'] == 'camara'}
por_nome, por_site, por_email = {}, {}, {}
for x in base:
    if x['tipo'] in ('camara', 'junta'):
        continue  # uma livraria nunca é uma câmara nem uma junta
    por_nome.setdefault((chave(x['concelho']), chave(x['nome'])), x['id'])
    d = dominio(x.get('site', ''))
    if d and not any(r in d for r in ('facebook.', 'instagram.', 'lagenda.', 'cm-', 'gov.pt')):
        por_site.setdefault(d, x['id'])
ids_base = {x['id'] for x in base}
for c in ler_tabela('contactos'):
    if c['canal'] == 'email' and c['entidade'] in ids_base:
        por_email.setdefault(c['valor'].strip().lower(), c['entidade'])

ent, cont, fon = [], [], []
ligadas = novas = 0
for l in livrarias:
    if not l.get('slug') or not l.get('nome'):
        continue
    conc = conc_cm.get(chave(l.get('localidade', '')), '')
    alvo = (por_email.get((l.get('email') or '').strip().lower()) if l.get('email') else None) \
        or (por_site.get(dominio(l['site'])) if l.get('site') else None) \
        or (por_nome.get((chave(conc), chave(l['nome']))) if conc else None)
    estado = 'confirmada' if l.get('confirmada') == '1' else ('a confirmar' if l.get('a_confirmar') == '1' else 'diretório')
    n = int(l.get('n_livros') or 0)
    nota = f"{estado}; {n} livros à venda na Rua" + (f"; montra /loja/{l['montra']}" if l.get('montra') else '')
    if alvo:
        ligadas += 1
    else:
        novas += 1
        alvo = 'livraria-' + l['slug']
        ent.append({'id': alvo, 'tipo': 'livraria', 'nome': l['nome'], 'nome_curto': l['nome'], 'concelho': conc,
                    'distrito': l.get('distrito', ''), 'morada': l.get('morada', ''), 'codigo_postal': l.get('codigo_postal', ''),
                    'lat': l.get('lat', ''), 'lon': l.get('lng', ''), 'site': l.get('site', ''), 'sites': 'ruadoslivros',
                    'nota': '; '.join(filter(None, [estado, 'tipo: ' + TIPOS.get(l.get('tipo', ''), l.get('tipo', '')),
                                                     '' if conc else 'localidade: ' + l.get('localidade', '')])),
                    'atualizado_em': HOJE, 'fonte': ORIGEM + ':livrarias.csv'})
        for canal in ('telefone', 'email', 'facebook', 'instagram'):
            if l.get(canal):
                cont.append({'entidade': alvo, 'canal': canal, 'valor': l[canal], 'papel': 'geral', 'visto_em': l.get('atualizado_em', ''),
                             'fonte': ORIGEM + ':livrarias.csv'})
    fon.append({'entidade': alvo, 'tipo': 'livraria na Rua dos Livros', 'url': l.get('url', ''),
                'estado': 'vende na Rua' if n else 'só no diretório', 'nota': nota, 'visto_em': HOJE, 'fonte': ORIGEM + ':livrarias.csv'})


# ---------- juntar com o que a base já tem (nada se perde), como no importar_comum.py ----------
def juntar(nome, novas_linhas, chave_linha):
    antigas = ler_tabela(nome)
    fica = [a for a in antigas if not a.get('fonte', '').startswith(ORIGEM + ':')]
    if nome == 'entidades':
        novos_ids = {n['id'] for n in novas_linhas}
        ids_outros = {a['id'] for a in fica}
        novas_linhas = [n for n in novas_linhas if n['id'] not in ids_outros]
        sumiram = [a for a in antigas if a.get('fonte', '').startswith(ORIGEM + ':') and a['id'] not in novos_ids]
        for a in sumiram:
            a['nota'] = (a.get('nota', '') + '; já não vem da Rua dos Livros em ' + HOJE).strip('; ')
            a['fonte'] = 'arquivo:' + a['fonte']
        fica += sumiram
        guardar = {a['id']: a for a in antigas if a.get('fonte', '').startswith(ORIGEM + ':')}
        for n in novas_linhas:  # o NIPC e o «não contactar» postos por outras ferramentas ou à mão ficam
            for k in ('nipc', 'nao_contactar'):
                if not n.get(k) and guardar.get(n['id'], {}).get(k):
                    n[k] = guardar[n['id']][k]
    escrever_tabela(nome, sorted(fica + novas_linhas, key=chave_linha))
    return len(novas_linhas)


n1 = juntar('entidades', ent, lambda x: (x['tipo'], x.get('concelho', ''), x['id']))
n2 = juntar('contactos', cont, lambda x: (x['entidade'], x['canal'], x.get('papel', '')))
n3 = juntar('fontes', fon, lambda x: (x['entidade'], x['tipo']))
print(f'livrarias da Rua dos Livros: {len(livrarias)} ({ligadas} ligadas a entidades já na base, {novas} novas)')
print(f'entidades da Rua: {n1}  contactos: {n2}  fontes: {n3}')
