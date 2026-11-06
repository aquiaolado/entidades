#!/usr/bin/env python3
"""Exporta a base comum para Excel: uma folha por tipo de entidade (vista fácil de ler) e as quatro tabelas completas.

Uso: python3 ferramentas/exportar_excel.py [saida.xlsx]   (por omissão: entidades-AAAA-MM-DD.xlsx na raiz)
"""
import sys, os, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import ler_tabela, COLUNAS, RAIZ
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

HOJE = datetime.date.today().isoformat()
SAIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, f'entidades-{HOJE}.xlsx')
NOMES = {'camara': 'Câmaras', 'junta': 'Juntas'}
CAB = PatternFill('solid', fgColor='DCE8F5')

E = ler_tabela('entidades'); C = ler_tabela('contactos'); H = ler_tabela('historico'); F = ler_tabela('fontes')
cpor = collections.defaultdict(list); hpor = collections.defaultdict(list); fpor = collections.defaultdict(list)
for x in C: cpor[x['entidade']].append(x)
for x in H: hpor[x['entidade']].append(x)
for x in F: fpor[x['entidade']].append(x)

wb = Workbook(); wb.remove(wb.active)


def folha(nome, cols, linhas):
    ws = wb.create_sheet(nome[:31]); ws.append(cols)
    for c in ws[1]:
        c.font = Font(bold=True); c.fill = CAB; c.alignment = Alignment(vertical='top', wrap_text=True)
    for l in linhas:
        ws.append([l.get(c, '') for c in cols])
    ws.freeze_panes = 'B2'; ws.auto_filter.ref = ws.dimensions
    for i, c in enumerate(cols, 1):
        larg = max([len(c)] + [len(str(ws.cell(row=r, column=i).value or '')) for r in range(2, min(ws.max_row, 300) + 1)])
        ws.column_dimensions[get_column_letter(i)].width = min(max(10, larg + 2), 50)
    return len(linhas)


def primeiro(lista, canal, papel=None):
    for x in lista:
        if x['canal'] == canal and (papel is None or x['papel'] == papel):
            return x
    return {}


def vista(e):
    cs = cpor[e['id']]; hs = sorted(hpor[e['id']], key=lambda x: x['data']); fs = fpor[e['id']]
    em = primeiro(cs, 'email', 'geral') or primeiro(cs, 'email')
    outros = [x['valor'] for x in cs if x['canal'] == 'email' and x is not em]
    resp = [x for x in hs if x['acao'] == 'respondeu']
    nl = next((x for x in fs if x['tipo'] == 'newsletter'), {})
    return {'id': e['id'], 'nome': e['nome'], 'concelho': e['concelho'], 'distrito': e['distrito'], 'dicofre': e['dicofre'], 'nipc': e.get('nipc', ''),
            'email': em.get('valor', ''), 'estado do email': em.get('estado', ''), 'outros emails': '; '.join(outros),
            'telefone': primeiro(cs, 'telefone').get('valor', ''), 'site': e['site'],
            'facebook': primeiro(cs, 'facebook', 'oficial').get('valor', ''), 'instagram': primeiro(cs, 'instagram', 'oficial').get('valor', ''),
            'agenda': next((x['url'] for x in fs if x['tipo'] == 'agenda'), ''), 'rss': next((x['url'] for x in fs if x['tipo'] == 'rss'), ''),
            'newsletter': nl.get('url', ''), 'newsletter (estado)': nl.get('estado', ''),
            'respondeu em': resp[-1]['data'] if resp else '', 'nota da resposta': resp[-1]['nota'] if resp else '',
            'último registo': (hs[-1]['data'] + ' ' + hs[-1]['acao']) if hs else '',
            'não contactar': e['nao_contactar'], 'morada': e['morada'], 'código postal': e['codigo_postal'],
            'nota': e['nota'], 'sites': e['sites'].replace(';', ', ')}


por_tipo = collections.defaultdict(list)
for e in E:
    por_tipo[e['tipo']].append(e)
contagem = {}
for t, lst in por_tipo.items():
    linhas = [vista(e) for e in lst]
    cols = list(linhas[0].keys())
    if t != 'junta':
        cols.remove('dicofre')
    contagem[NOMES.get(t, t)] = folha(NOMES.get(t, t), cols, linhas)
for t in ('contactos', 'historico', 'fontes', 'entidades'):
    contagem['Tabela ' + t] = folha('Tabela ' + t, COLUNAS[t], ler_tabela(t))

ws = wb.create_sheet('Resumo', 0)
ws.append(['Base comum de entidades (asfeiras.pt, Lagenda, De Caminho)']); ws['A1'].font = Font(bold=True, size=14)
ws.append([f'Exportada em {HOJE} do repositório aquiaolado/entidades.']); ws.append([])
ws.append(['Folha', 'Linhas'])
for c in ws[4]:
    c.font = Font(bold=True); c.fill = CAB
for k, v in contagem.items():
    ws.append([k, v])
ws.append([]); ws.append(['Números úteis']); ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
for t, lst in por_tipo.items():
    ids = {e['id'] for e in lst}; n = NOMES.get(t, t).lower()
    ws.append([f'{n}: responderam', len({x['entidade'] for x in H if x['entidade'] in ids and x['acao'] == 'respondeu'})])
    ws.append([f'{n}: email com problema', len({x['entidade'] for x in C if x['entidade'] in ids and x['canal'] == 'email' and x['estado']})])
    ws.append([f'{n}: com Facebook', len({x['entidade'] for x in C if x['entidade'] in ids and x['canal'] == 'facebook'})])
ws.column_dimensions['A'].width = 40; ws.column_dimensions['B'].width = 10
wb.save(SAIDA)
print(SAIDA, contagem)
