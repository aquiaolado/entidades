#!/usr/bin/env python3
"""Fase 1: importa câmaras e juntas do ramo fonte do asfeiras para a base comum.

Uso: python3 ferramentas/importar_asfeiras.py <pasta do ramo fonte do asfeiras>

Lê (sem alterar nada no asfeiras): camaras.csv, camaras_emails_alt.csv, camaras_respostas.csv,
camaras_perguntas.csv, camaras_planos_feiras.csv, concelhos_populacao.csv, juntas.csv, juntas_respostas.csv,
recolha/redes_sociais.csv, recolha/sites_juntas.csv, recolha/sites_camaras.csv, recolha/inventario.csv,
recolha/fontes_mestra.csv, recolha/newsletters.csv, recolha/contactar.csv, emails/devolvidos.csv, emails/falhas.csv.

Nada se perde: as linhas que a base já tem e que não vêm do asfeiras (fonte diferente) ficam como estão.
Para as que vêm do asfeiras, os dados novos substituem os antigos; o Git guarda as versões anteriores.
"""
import sys, os, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import ler, ler_tabela, escrever_tabela, slug, chave

if len(sys.argv) != 2:
    sys.exit(__doc__)
F = sys.argv[1]
HOJE = datetime.date.today().isoformat()
ORIGEM = 'asfeiras'


def A(p):
    return ler(os.path.join(F, p))


def id_camara(concelho):
    return 'cm-' + slug(concelho)


ent, cont, hist, fon = [], [], [], []
vistos = set()


def contacto(e, canal, valor, papel='', estado='', nota='', visto='', fonte=''):
    valor = (valor or '').strip()
    if not valor:
        return
    k = (e, canal, valor.lower())
    if k in vistos:
        return
    vistos.add(k)
    cont.append({'entidade': e, 'canal': canal, 'valor': valor, 'papel': papel, 'estado': estado, 'nota': nota,
                 'visto_em': visto, 'fonte': f'{ORIGEM}:{fonte}'})


def fonte_url(e, tipo, url, estado='', nota='', visto='', fonte=''):
    url = (url or '').strip()
    if url:
        fon.append({'entidade': e, 'tipo': tipo, 'url': url, 'estado': estado, 'nota': nota, 'visto_em': visto,
                    'fonte': f'{ORIGEM}:{fonte}'})


def evento(e, data, acao, nota='', fonte=''):
    hist.append({'entidade': e, 'data': data, 'acao': acao, 'nota': nota, 'fonte': f'{ORIGEM}:{fonte}'})


# ---------- estado dos emails ----------
estado_email = {}
for r in A('emails/falhas.csv'):
    em = r['email'].strip().lower()
    if r['resultado']:
        estado_email[em] = ('falhou', f"envio {r['resultado']} em {r['quando'][:10]}")
for r in A('emails/devolvidos.csv'):
    em = r['email'].strip().lower()
    estado_email[em] = ('devolvido' if r['tipo'] == 'definitiva' else 'devolvido_temporario',
                        f"{r['tipo']} {r['codigo']} em {r['quando'][:10]}: {r['motivo'][:120]}")


def est(email):
    return estado_email.get((email or '').strip().lower(), ('', ''))


# índices por (tipo, concelho, nome da junta)
def idx(linhas, tipo_col, conc_col='concelho', nome_col='nome'):
    o = {}
    for r in linhas:
        t = r[tipo_col]
        if t in ('camara', 'junta'):
            o[(t, chave(r[conc_col]), chave(r[nome_col]) if t == 'junta' else '')] = r
    return o


redes = idx(A('recolha/redes_sociais.csv'), 'tipo')
inv = idx(A('recolha/inventario.csv'), 'tipo_fonte')
nl = idx(A('recolha/newsletters.csv'), 'tipo_fonte')
mestra = {}
for r in A('recolha/fontes_mestra.csv'):
    if r['tipo'] in ('camara', 'junta'):
        mestra.setdefault((r['tipo'], chave(r['concelho']), chave(r['nome']) if r['tipo'] == 'junta' else ''), []).append(r)
aprovados = {r['email'].strip().lower(): r for r in A('recolha/contactar.csv')}


def redes_de(e, rd):
    if not rd:
        return
    visto = rd.get('em', '')
    contacto(e, 'facebook', rd['facebook'], 'oficial', visto=visto, fonte='recolha/redes_sociais.csv')
    contacto(e, 'instagram', rd['instagram'], 'oficial', visto=visto, fonte='recolha/redes_sociais.csv')
    for c in ('facebook', 'instagram'):
        for v in (rd.get('outras_' + c) or '').split('|'):
            contacto(e, c, v, 'outra página', visto=visto, fonte='recolha/redes_sociais.csv')


def recolha_de(e, iv, n, ms):
    if iv:
        v = ''
        fonte_url(e, 'agenda', iv['agenda_url'], iv['estado'], fonte='recolha/inventario.csv')
        fonte_url(e, 'rss', iv['rss'], fonte='recolha/inventario.csv')
        fonte_url(e, 'ical', iv['ical'], fonte='recolha/inventario.csv')
        if not n:
            fonte_url(e, 'newsletter', iv['newsletter_url'], fonte='recolha/inventario.csv')
    if n:
        fonte_url(e, 'newsletter', n['url'], n['estado'], n['nota'], n['em'], 'recolha/newsletters.csv')
        if n['estado'] in ('inscrito_mao', 'enviado', 'enviado_sem_confirmacao'):
            evento(e, n['em'], 'newsletter: ' + {'inscrito_mao': 'inscrito à mão'}.get(n['estado'], n['estado'].replace('_', ' ')), n['nota'], 'recolha/newsletters.csv')
    for m in ms or []:
        if m['url'] and m['url'] != (iv or {}).get('agenda_url'):
            fonte_url(e, 'recolha', m['url'], m['estado'], (m['nota'] + (f" ({m['eventos']} eventos)" if m['eventos'] else '')).strip(),
                      fonte='recolha/fontes_mestra.csv')


# ---------- câmaras ----------
alt = {r['concelho']: r for r in A('camaras_emails_alt.csv')}
sites_cm = {r['concelho']: r for r in A('recolha/sites_camaras.csv')}
pop = {r['concelho']: r['populacao_2021'] for r in A('concelhos_populacao.csv')}
resp = {r['concelho']: r for r in A('camaras_respostas.csv')}
for r in A('camaras.csv'):
    c = r['concelho']; e = id_camara(c); k = ('camara', chave(c), '')
    rd = redes.get(k)
    site = (sites_cm.get(c) or {}).get('url') or (rd or {}).get('site') or (alt.get(c) or {}).get('site', '')
    if site and not site.startswith('http'):
        site = 'https://' + site
    rs = resp.get(c, {})
    ent.append({'id': e, 'tipo': 'camara', 'nome': (rd or {}).get('nome') or f'Câmara Municipal de {c}', 'nome_curto': c,
                'mae': '', 'concelho': c, 'distrito': r['distrito'], 'lat': r['lat'], 'lon': r['lon'], 'site': site,
                'sites': 'asfeiras;lagenda', 'nao_contactar': rs.get('nao_contactar', ''),
                'nota': f"população 2021: {pop[c]}" if c in pop else '', 'atualizado_em': HOJE, 'fonte': f'{ORIGEM}:camaras.csv'})
    contacto(e, 'email', r['email'], 'geral', *est(r['email']), fonte='camaras.csv')
    a = alt.get(c, {}).get('email_alternativo', '')
    contacto(e, 'email', a, 'alternativo', *est(a), fonte='camaras_emails_alt.csv')
    contacto(e, 'telefone', r['telefone'], 'geral', fonte='camaras.csv')
    redes_de(e, rd)
    recolha_de(e, inv.get(k), nl.get(k), mestra.get(k))
    if rs.get('respondeu_em'):
        evento(e, rs['respondeu_em'], 'respondeu', rs.get('nota', ''), 'camaras_respostas.csv')
    if rs.get('aplicado_em'):
        evento(e, rs['aplicado_em'], 'resposta aplicada no site', '', 'camaras_respostas.csv')
    if rs.get('nao_contactar'):
        evento(e, rs.get('respondeu_em', ''), 'pediu para não contactar', rs['nao_contactar'], 'camaras_respostas.csv')

for r in A('camaras_planos_feiras.csv'):
    e = id_camara(r['concelho'])
    fonte_url(e, 'plano de feiras', r['plano'], fonte='camaras_planos_feiras.csv')
    fonte_url(e, 'regulamento', r['regulamento'], fonte='camaras_planos_feiras.csv')
for r in A('camaras_perguntas.csv'):
    e = id_camara(r['concelho'])
    evento(e, r['registado_em'], 'pergunta para o 3.º email' + (' (feita)' if r['feita_em'] else ' (por fazer)'), r['pergunta'], 'camaras_perguntas.csv')
    if r['feita_em']:
        evento(e, r['feita_em'], 'pergunta feita', '', 'camaras_perguntas.csv')

# ---------- juntas ----------
jresp = {(chave(r['concelho']), chave(r['junta'])): r for r in A('juntas_respostas.csv')}
jsites = {(chave(r['concelho']), chave(r['junta'])): r for r in A('recolha/sites_juntas.csv')}
ids = set()
for r in A('juntas.csv'):
    c, j = r['concelho'], r['junta']; kk = (chave(c), chave(j)); k = ('junta',) + kk
    dic = r['dicofre_caop2025'].strip()
    e = 'jf-' + dic if dic else 'jf-x-' + slug(c + ' ' + j)
    if e in ids:  # duas linhas da mesma freguesia: fica a segunda com sufixo, nada se perde
        e = e + '-' + slug(j)
    ids.add(e)
    rd = redes.get(k); s = jsites.get(kk, {})
    site = (rd or {}).get('site') or s.get('url', '') or (inv.get(k) or {}).get('url_inicio', '')
    notas = []
    if r['situacao_caop2025'] and r['situacao_caop2025'] != 'igual':
        notas.append('CAOP 2025: ' + r['situacao_caop2025'])
    ent.append({'id': e, 'tipo': 'junta', 'nome': f'Junta de Freguesia de {j}', 'nome_curto': j, 'mae': id_camara(c),
                'concelho': c, 'dicofre': dic, 'morada': r['morada'], 'codigo_postal': r['codigo_postal'], 'site': site,
                'sites': 'asfeiras;lagenda', 'nota': '; '.join(notas), 'atualizado_em': HOJE, 'fonte': f'{ORIGEM}:juntas.csv',
                '_freguesia': r['freguesia_caop2025']})
    contacto(e, 'email', r['email'], 'geral', *est(r['email']), fonte='juntas.csv')
    contacto(e, 'telefone', r['telefone'], 'geral', fonte='juntas.csv')
    redes_de(e, rd)
    recolha_de(e, inv.get(k), nl.get(k), mestra.get(k))
    rs = jresp.get(kk)
    if rs:
        evento(e, rs['respondeu_em'], 'respondeu', rs['nota'], 'juntas_respostas.csv')
    ap = aprovados.get(r['email'].strip().lower())
    if ap:
        evento(e, ap['aprovado_em'], 'contacto aprovado pelo Paulo', ap['nota'], 'recolha/contactar.csv')

# distrito das juntas = o da câmara
dist = {x['id']: x['distrito'] for x in ent if x['tipo'] == 'camara'}
for x in ent:
    if x['tipo'] == 'junta':
        x['distrito'] = dist.get(x['mae'], '')

# ---------- juntar com o que a base já tem (nada se perde) ----------
def juntar(nome, novas, chave_linha):
    antigas = ler_tabela(nome)
    fica = [a for a in antigas if not a.get('fonte', '').startswith(ORIGEM + ':')]
    if nome == 'entidades':
        novos_ids = {n['id'] for n in novas}
        sumiram = [a for a in antigas if a.get('fonte', '').startswith(ORIGEM + ':') and a['id'] not in novos_ids]
        for a in sumiram:  # deixou de vir do asfeiras: fica, marcada
            a['nota'] = (a.get('nota', '') + '; já não vem do asfeiras em ' + HOJE).strip('; ')
            a['fonte'] = 'arquivo:' + a['fonte']
        fica += sumiram
        # o que não vem do asfeiras (ex.: o NIPC, de importar_nipc.py) passa para a linha nova
        nipc = {a['id']: a.get('nipc', '') for a in antigas if a.get('nipc')}
        for n in novas:
            if not n.get('nipc') and n['id'] in nipc:
                n['nipc'] = nipc[n['id']]
    linhas = sorted(fica + novas, key=chave_linha)
    escrever_tabela(nome, linhas)
    return len(novas), len(fica)

r1 = juntar('entidades', ent, lambda x: (x['tipo'], x.get('concelho', ''), x['id']))
r2 = juntar('contactos', cont, lambda x: (x['entidade'], x['canal'], x['papel']))
r3 = juntar('historico', hist, lambda x: (x['entidade'], x['data']))
r4 = juntar('fontes', fon, lambda x: (x['entidade'], x['tipo']))
print(f'entidades: {r1[0]} do asfeiras (+{r1[1]} de outras fontes)')
print(f'contactos: {r2[0]}  histórico: {r3[0]}  fontes: {r4[0]}')
