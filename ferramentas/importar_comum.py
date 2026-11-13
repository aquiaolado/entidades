#!/usr/bin/env python3
"""Fase 2: lugares e organizadores de todos os sites (asfeiras, Lagenda, Lykeion e, quando existir, De Caminho)
entram na base comum.

Uso: python3 ferramentas/importar_comum.py <pasta do ramo fonte do asfeiras>

Lê (sem alterar nada no asfeiras):
- cultura/diretorio.json: o diretório das salas da Lagenda (OpenStreetMap, Câmara de Lisboa, museus, Rede de Teatros…);
- comum/lugares.json: todos os lugares onde já houve alguma coisa (registo_comum.py do asfeiras): salas dos eventos,
  recintos das feiras…, «a confirmar», com os sites onde aparecem;
- comum/organizadores.json: quem organiza ou publica (câmaras, juntas, associações, faculdades, salas…);
- cultura/universo_academico.csv: as instituições da ciência do país (Lykeion: universidades, politécnicos, faculdades,
  centros de I&D, laboratórios, academias…), com id «ac-<id do universo>» e a casa-mãe em «mae».

As salas ficam com o id «sala-<id da Lagenda>»; os recintos com o id do registo («recinto-<concelho>-<nome>»).
Um organizador que já é uma câmara, uma junta ou uma sala da base não se repete: ganha só a linha em fontes.csv.
Uma faculdade, um centro de I&D ou outra instituição do universo académico liga-se à ficha «ac-…» (pelo campo
«instituicao» que o registo comum lhe dá, ou pelo nome ou sigla), em vez de ganhar uma «org-…» repetida (6/11/2026).
Os outros ficam com o id «org-<nome>».
Corre no fim de cada agenda cultural (workflow «Agenda cultural» do asfeiras, no PC do Paulo) e pode repetir-se
sem duplicar. Como no importar_asfeiras.py, nada se perde: o que deixa de vir fica, marcado «arquivo:».
"""
import sys, os, re, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import ler_tabela, escrever_tabela, slug, chave

if len(sys.argv) != 2:
    sys.exit(__doc__)
F = sys.argv[1]
HOJE = datetime.date.today().isoformat()
ORIGEM = 'comum'
MINHAS = ('comum:', 'lagenda:', 'lykeion:')  # 'lagenda:' = linhas da primeira versão (importar_lagenda.py), substituídas por estas


def J(p, k):
    try:
        return json.load(open(os.path.join(F, p), encoding='utf-8'))[k]
    except (OSError, ValueError, KeyError):
        return []


base = ler_tabela('entidades')
camaras = {x['id']: x for x in base if x['tipo'] == 'camara'}
conc_cm = {chave(x['concelho']): x['id'] for x in camaras.values()}
juntas = {}
for x in base:
    if x['tipo'] == 'junta':
        juntas.setdefault((chave(x['concelho']), chave(x['nome_curto'])), x['id'])
distritos = {chave(x['concelho']): x['distrito'] for x in camaras.values()}

ent, cont, fon = [], [], []

# ---------- instituições da ciência (universo académico do Lykeion) ----------
import csv
try:
    with open(os.path.join(F, 'cultura/universo_academico.csv'), encoding='utf-8-sig') as fh:
        universo = list(csv.DictReader(fh, delimiter=';'))
except OSError:
    universo = []
uni_ids = {u['id'] for u in universo}
por_inst = {}  # nome ou sigla -> id «ac-…», para reconhecer organizadores que são instituições
for u in universo:
    i = 'ac-' + u['id']
    nota = ['tipo: ' + u['tipo']] + (['ROR ' + u['ror']] if u.get('ror') else []) + (['fontes: ' + u['fontes']] if u.get('fontes') else [])
    ent.append({'id': i, 'tipo': 'instituicao', 'nome': u['nome'], 'nome_curto': u.get('sigla') or u['nome'],
                'mae': ('ac-' + u['pai']) if u.get('pai') in uni_ids else '', 'concelho': u.get('concelho', ''),
                'distrito': u.get('distrito') or distritos.get(chave(u.get('concelho', '')), ''), 'site': (u.get('site') or '').strip(),
                'sites': 'lykeion', 'nota': '; '.join(nota), 'atualizado_em': HOJE, 'fonte': 'lykeion:cultura/universo_academico.csv'})
    por_inst.setdefault(chave(u['nome']), i)
for u in universo:  # a sigla só se não for também o nome de outra
    if u.get('sigla') and len(u['sigla']) >= 3:
        por_inst.setdefault(chave(u['sigla']), 'ac-' + u['id'])

# ---------- salas ----------
por_nome = {}  # (concelho, nome) -> id da sala, para reconhecer organizadores que são salas
dire = J('cultura/diretorio.json', 'salas')
regs = J('comum/lugares.json', 'lugares')
vistas = set()
for x, origem in [(s, 'cultura/diretorio.json') for s in dire] + [(s, 'comum/lugares.json') for s in regs]:
    if not x.get('id') or not x.get('nome') or x['id'] in vistas:
        continue
    vistas.add(x['id'])
    i = x['id'] if x.get('tipo') == 'recinto' else 'sala-' + x['id']
    conc = x.get('concelho') or 'Lisboa'
    site = (x.get('site') or '').strip()
    if site and not site.startswith('http'):
        site = 'https://' + site.lstrip('/')
    estado = 'diretório' if origem.endswith('diretorio.json') else (x.get('estado') or 'a confirmar')
    nota = [estado]
    if x.get('tipo_lugar') or (x.get('tipo') and origem.endswith('diretorio.json')):
        nota.append('tipo: ' + (x.get('tipo_lugar') or x['tipo']))
    if x.get('visto_ultimo'):
        ag = ', '.join(f'{k} {v}' for k, v in sorted((x.get('agora') or {}).items()))
        nota.append(f"agora: {ag or '0'}; visto de {x.get('visto_primeiro', '')} a {x['visto_ultimo']}")
    aprox = x.get('aprox') or not x.get('lat')
    sites = ';'.join(x.get('sites') or ['lagenda'])
    ent.append({'id': i, 'tipo': 'recinto' if x.get('tipo') == 'recinto' else 'sala', 'nome': x['nome'], 'nome_curto': x['nome'], 'concelho': conc,
                'distrito': x.get('distrito') or distritos.get(chave(conc), ''), 'morada': x.get('morada', ''),
                'codigo_postal': x.get('codigo_postal', ''), 'lat': '' if aprox else x['lat'], 'lon': '' if aprox else x['lon'],
                'site': site, 'sites': sites, 'nota': '; '.join(nota), 'atualizado_em': HOJE, 'fonte': ORIGEM + ':' + origem})
    if x.get('telefone'):
        cont.append({'entidade': i, 'canal': 'telefone', 'valor': x['telefone'], 'papel': 'geral', 'visto_em': x.get('visto_ultimo', ''),
                     'fonte': ORIGEM + ':' + origem})
    por_nome.setdefault((chave(conc), chave(x['nome'])), i)
    por_nome.setdefault(('', chave(x['nome'])), i)

# ---------- organizadores ----------
RE_CM = re.compile(r'^(?:c[âa]mara municipal|munic[íi]pio)\s+(?:de|da|do|das|dos)\s+(.+)$', re.I)
RE_JF = re.compile(r'^(?:junta de )?freguesia\s+(?:de|da|do|das|dos)\s+(.+)$', re.I)
ligados = novos = 0
for o in J('comum/organizadores.json', 'organizadores'):
    nome, conc = o.get('nome', '').strip(), o.get('concelho', '')
    if not nome:
        continue
    alvo = None
    m = RE_CM.match(nome)
    if m:
        alvo = conc_cm.get(chave(m.group(1)))
    m = None if alvo else RE_JF.match(nome)
    if m:
        alvo = juntas.get((chave(conc), chave(m.group(1))))
    if not alvo:  # «Município Alvito», «Amadora Município», «Alcochete»: o nome do concelho, com ou sem «Município»
        so = re.sub(r'\b(?:c[âa]mara municipal|munic[íi]pio|cm)\b', ' ', nome, flags=re.I)
        so = re.sub(r'^\s*(?:de|da|do|das|dos)\s+', '', so.strip(' -–,'), flags=re.I).strip()
        if chave(so) == chave(conc) or (so != nome.strip() and chave(so) in conc_cm):
            alvo = conc_cm.get(chave(so))
    if not alvo:  # «Amoreira», «Laranjeiro e Feijó»: o nome de uma junta do concelho
        so = re.sub(r'^(?:junta de )?(?:uni[ãa]o das )?freguesias?\s+(?:de|da|do|das|dos)\s+', '', nome, flags=re.I)
        alvo = juntas.get((chave(conc), chave(so)))
    if not alvo and o.get('instituicao') in uni_ids:  # Lykeion: a instituição do universo académico
        alvo = 'ac-' + o['instituicao']
    if not alvo:
        alvo = por_inst.get(chave(nome))
    if not alvo:
        alvo = por_nome.get((chave(conc), chave(nome))) or por_nome.get(('', chave(nome)))
    ag = ', '.join(f'{k} {v}' for k, v in sorted((o.get('agora') or {}).items()))
    nota = f"agora: {ag or '0'}; visto de {o.get('visto_primeiro', '')} a {o.get('visto_ultimo', '')}"
    if alvo:
        ligados += 1
    else:
        novos += 1
        alvo = o['id']
        ent.append({'id': alvo, 'tipo': 'organizador', 'nome': nome, 'nome_curto': nome, 'concelho': conc,
                    'distrito': distritos.get(chave(conc), ''), 'site': o.get('site', ''), 'sites': ';'.join(o.get('sites') or []),
                    'nota': ('tipo na recolha: ' + o['tipo']) if o.get('tipo') else '', 'atualizado_em': HOJE,
                    'fonte': ORIGEM + ':comum/organizadores.json'})
        # contactos que a recolha encontrou (ex.: contacto_organizador do feiras.csv); só para fichas novas:
        # as câmaras e juntas já têm os seus contactos (importar_asfeiras.py)
        for canal, k in (('email', 'emails'), ('telefone', 'telefones'), ('rede', 'redes')):
            for v in o.get(k) or []:
                c = ('instagram' if 'instagram.com' in v else 'facebook') if canal == 'rede' else canal
                cont.append({'entidade': alvo, 'canal': c, 'valor': v, 'papel': 'organizador', 'visto_em': o.get('visto_ultimo', ''),
                             'fonte': ORIGEM + ':comum/organizadores.json'})
    fon.append({'entidade': alvo, 'tipo': 'recolha: ' + ', '.join(o.get('sites') or []), 'url': o.get('site') or o.get('exemplo', ''), 'estado': 'ativo' if any((o.get('agora') or {}).values()) else 'sem nada agora',
                'nota': nota, 'visto_em': o.get('visto_ultimo', ''), 'fonte': ORIGEM + ':comum/organizadores.json'})


# ---------- juntar com o que a base já tem (nada se perde) ----------
def juntar(nome, novas, chave_linha):
    antigas = ler_tabela(nome)
    fica = [a for a in antigas if not a.get('fonte', '').startswith(MINHAS)]
    if nome == 'entidades':
        novos_ids = {n['id'] for n in novas}
        ids_outros = {a['id'] for a in fica}
        novas = [n for n in novas if n['id'] not in ids_outros]  # uma entidade de outra fonte manda
        sumiram = [a for a in antigas if a.get('fonte', '').startswith(MINHAS) and a['id'] not in novos_ids]
        for a in sumiram:
            a['nota'] = (a.get('nota', '') + '; já não vem das recolhas em ' + HOJE).strip('; ')
            a['fonte'] = 'arquivo:' + a['fonte']
        fica += sumiram
        guardar = {a['id']: a for a in antigas if a.get('fonte', '').startswith(MINHAS)}
        for n in novas:  # o NIPC e o «não contactar» postos por outras ferramentas ou à mão ficam
            for k in ('nipc', 'nao_contactar'):
                if not n.get(k) and guardar.get(n['id'], {}).get(k):
                    n[k] = guardar[n['id']][k]
    escrever_tabela(nome, sorted(fica + novas, key=chave_linha))
    return len(novas)


n1 = juntar('entidades', ent, lambda x: (x['tipo'], x.get('concelho', ''), x['id']))
n2 = juntar('contactos', cont, lambda x: (x['entidade'], x['canal'], x.get('papel', '')))
n3 = juntar('fontes', fon, lambda x: (x['entidade'], x['tipo']))
print(f'instituições da ciência (Lykeion): {len(universo)}')
print(f'salas: {sum(1 for x in ent if x["tipo"] == "sala")}, recintos: {sum(1 for x in ent if x["tipo"] == "recinto")} ({len(dire)} do diretório, {len(regs)} do registo comum)')
print(f'organizadores: {ligados} ligados a câmaras, juntas, instituições ou salas já na base; {novos} novos')
print(f'entidades das recolhas: {n1}  contactos: {n2}  fontes: {n3}')
