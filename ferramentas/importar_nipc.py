#!/usr/bin/env python3
"""NIPC das câmaras e juntas a partir da lista de entidades adjudicantes do Portal BASE (contratos públicos).

Uso: python3 ferramentas/importar_nipc.py <adjudicantes_base.csv>

O ficheiro vem do asfeiras (workflow «NIPC», recolha/nipc/adjudicantes_base.csv): NIF, nome e local de execução
mais frequente de cada entidade que fez contratos públicos.

Cruza pelo nome (Município de X, União das Freguesias de A e B, Freguesia de X…) e, quando há juntas com o mesmo
nome, pelo concelho do local de execução. Só escreve o NIPC quando o cruzamento é único e o número tem o dígito de
controlo certo. Os casos duvidosos ficam em dados/nipc_a_rever.csv. Um NIPC que já esteja na base não é mudado
(se a lista trouxer outro, vai para a revisão). Pode repetir-se.
"""
import sys, os, re, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import ler, ler_tabela, escrever_tabela, chave, DADOS

PALAVRAS = {'de', 'da', 'do', 'das', 'dos', 'e', 'a', 'o'}


def nif_valido(n):
    if not re.fullmatch(r'\d{9}', n or ''):
        return False
    s = sum(int(n[i]) * (9 - i) for i in range(8))
    c = 11 - s % 11
    return int(n[8]) == (0 if c >= 10 else c)


def k2(s):
    """Chave sem artigos nem preposições, palavras por ordem: «Alvega e Concavada» = «Concavada e Alvega»."""
    abrev = {'s': 'sao', 'sta': 'santa', 'sto': 'santo', 'n': 'nossa', 'sra': 'senhora'}
    return ' '.join(sorted(abrev.get(w, w) for w in chave(s).split() if w not in PALAVRAS))


PREF_CM = re.compile(r'^(municipio|camara municipal|c m)\s+(de|da|do|das|dos)\s+')
PREF_JF = re.compile(r'^(junta (de |da )?)?(uniao (das|de) freguesias|freguesia|uf)\s+(de|da|do|das|dos)\s+')


def classificar(nome):
    c = chave(nome)
    c = re.sub(r'\s+', ' ', c).strip()
    m = PREF_CM.match(c)
    if m:
        return 'camara', c[m.end():]
    m = PREF_JF.match(c)
    if m:
        return 'junta', c[m.end():]
    return None, None


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = ler(sys.argv[1])
    ent = ler_tabela('entidades')
    cms = [e for e in ent if e['tipo'] == 'camara']
    jfs = [e for e in ent if e['tipo'] == 'junta']
    conc_por_id = {e['id']: e['concelho'] for e in cms}
    concelhos = {k2(re.sub(r'\s*\(.*\)', '', c)) for c in conc_por_id.values()}
    idx_cm = collections.defaultdict(list)
    for e in cms:
        for n in {e['concelho'], e['nome_curto'], re.sub(r'\s*\(.*\)', '', e['concelho'])}:
            if n:
                idx_cm[k2(n)].append(e)
    idx_jf = collections.defaultdict(list)
    for e in jfs:
        for n in {e['nome_curto'], re.sub(r'^Junta de Freguesia (de|da|do|das|dos) ', '', e['nome']),
                  re.sub(r'^Uni[aã]o (das|de) [Ff]reguesias (de|da|do|das|dos) ', '', e['nome_curto'])}:
            if n:
                idx_jf[k2(n)].append(e)
    for d in (idx_cm, idx_jf):
        for k in d:
            d[k] = list({e['id']: e for e in d[k]}.values())

    candidatos = collections.defaultdict(list)  # id -> [(nif, nome, contratos)]
    rever = []
    for b in base:
        nif = b['nif'].strip()
        b['nome'] = re.sub(r'(?i)\s*-\s*(c[aâ]mara municipal|junta de freguesia)\s*$', '', b['nome'].strip())
        tipo, resto = classificar(b['nome'])
        if not tipo:
            continue
        if not nif_valido(nif):
            rever.append({'entidade': '', 'nipc': nif, 'nome_base': b['nome'], 'local_execucao': b['local_execucao'],
                          'motivo': 'NIF com dígito de controlo errado'})
            continue
        resto = re.sub(r'\s*\b(concelho|municipio) (de|da|do) .*$', '', resto)
        lista = (idx_cm if tipo == 'camara' else idx_jf).get(k2(resto), [])
        if tipo == 'junta' and not lista:
            # «Freguesia de X (Concelho)» ou «Freguesia de X - Concelho»
            sem_par = re.sub(r'\s+\(.*?\)\s*$|\s+-\s+.*$', '', b['nome'])
            if sem_par != b['nome']:
                t, r2 = classificar(sem_par)
                lista = idx_jf.get(k2(r2 or ''), [])
        # concelho e distrito do local de execução mais frequente («Portugal, Faro, Lagoa»)
        partes = [x.strip(" '[]") for x in b['local_execucao'].split(',')]
        l_dist = chave(partes[1]) if len(partes) > 1 else ''
        l_conc = k2(partes[2]) if len(partes) > 2 else ''
        par = re.search(r'\(([^)]+)\)\s*$|\s-\s(.+)$', b['nome'])
        par = k2(par.group(1) or par.group(2)) if par else ''

        def conc_de(e):
            c = conc_por_id.get(e['mae'], e['concelho']) if tipo == 'junta' else e['concelho']
            return k2(re.sub(r'\s*\(.*\)', '', c))

        def dist_ok(e):
            d = chave(e.get('distrito', ''))
            return not l_dist or not d or d in l_dist or l_dist in d

        if par and par not in concelhos:
            par = ''  # «Setúbal (São Sebastião)»: o parêntese faz parte do nome da freguesia
        if par:
            f = [e for e in lista if conc_de(e) == par]
            lista = f
        elif l_conc:
            f = [e for e in lista if conc_de(e) == l_conc and dist_ok(e)]
            if not f and len(lista) == 1 and tipo == 'junta':
                # o único com este nome fica noutro concelho: provavelmente é outra freguesia, que não está na base
                lista = []
            elif f:
                lista = f
        elif l_dist and len(lista) > 1:
            f = [e for e in lista if dist_ok(e)]
            if f:
                lista = f
        if len(lista) > 1:
            rever.append({'entidade': ' | '.join(e['id'] for e in lista), 'nipc': nif, 'nome_base': b['nome'],
                          'local_execucao': b['local_execucao'],
                          'motivo': f'{len(lista)} {tipo}s com este nome; o local de execução não desempata'})
            continue
        if not lista:
            continue
        candidatos[lista[0]['id']].append((nif, b['nome'], int(b.get('contratos') or 0), b['local_execucao']))

    por_id = {e['id']: e for e in ent}
    escritos = mantidos = 0
    for i, cs in candidatos.items():
        e = por_id[i]
        nifs = {}
        for nif, nome, n, loc in cs:
            nifs.setdefault(nif, [nome, 0, loc])[1] += n
        atual = (e.get('nipc') or '').strip()
        if len(nifs) > 1:
            for nif, (nome, n, loc) in nifs.items():
                rever.append({'entidade': i, 'nipc': nif, 'nome_base': nome, 'local_execucao': loc,
                              'motivo': f'{len(nifs)} NIF para a mesma entidade ({n} contratos com este)'})
            continue
        nif = next(iter(nifs))
        if atual and atual != nif:
            rever.append({'entidade': i, 'nipc': nif, 'nome_base': nifs[nif][0], 'local_execucao': nifs[nif][2],
                          'motivo': f'a base já tem o NIPC {atual}; ficou esse'})
            continue
        if atual == nif:
            mantidos += 1
            continue
        e['nipc'] = nif
        escritos += 1

    # o mesmo NIPC em duas entidades: tira dos dois e manda rever
    usados = collections.defaultdict(list)
    for e in ent:
        if e.get('nipc'):
            usados[e['nipc']].append(e)
    for nif, es in usados.items():
        if len(es) > 1:
            for e in es:
                rever.append({'entidade': e['id'], 'nipc': nif, 'nome_base': '', 'local_execucao': '',
                              'motivo': 'o mesmo NIPC ficou em ' + ', '.join(x['id'] for x in es) + '; tirado'})
                e['nipc'] = ''
                escritos -= 1

    escrever_tabela('entidades', ent)
    with open(os.path.join(DADOS, 'nipc_a_rever.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['entidade', 'nipc', 'nome_base', 'local_execucao', 'motivo'], delimiter=';',
                           lineterminator='\n')
        w.writeheader()
        for r in sorted(rever, key=lambda r: (r['entidade'], r['nipc'])):
            w.writerow(r)
    tem = collections.Counter(e['tipo'] for e in ent if e.get('nipc'))
    tot = collections.Counter(e['tipo'] for e in ent)
    print(f'NIPC novos: {escritos}; já estavam: {mantidos}; a rever: {len(rever)}')
    for t in ('camara', 'junta'):
        print(f'  {t}: {tem[t]} de {tot[t]} com NIPC')


if __name__ == '__main__':
    main()
