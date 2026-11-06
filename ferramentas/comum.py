"""Funções comuns: leitura e escrita dos CSV da base (separador ;, UTF-8 com BOM, como os do asfeiras)."""
import csv, re, unicodedata, os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados')

COLUNAS = {
    'entidades': ['id', 'tipo', 'nome', 'nome_curto', 'mae', 'concelho', 'distrito', 'dicofre', 'nipc', 'morada', 'codigo_postal',
                  'lat', 'lon', 'site', 'sites', 'nao_contactar', 'nota', 'atualizado_em', 'fonte'],
    'contactos': ['entidade', 'canal', 'valor', 'papel', 'estado', 'nota', 'visto_em', 'fonte'],
    'historico': ['entidade', 'data', 'acao', 'nota', 'fonte'],
    'fontes': ['entidade', 'tipo', 'url', 'estado', 'nota', 'visto_em', 'fonte'],
}


def slug(s):
    s = unicodedata.normalize('NFKD', (s or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def chave(s):
    return slug(s).replace('-', ' ')


def ler(caminho):
    with open(caminho, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter=';'))


def ler_tabela(nome):
    p = os.path.join(DADOS, nome + '.csv')
    return ler(p) if os.path.exists(p) else []


def escrever_tabela(nome, linhas):
    cols = COLUNAS[nome]
    with open(os.path.join(DADOS, nome + '.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter=';', extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        for l in linhas:
            w.writerow({c: ('' if l.get(c) is None else str(l.get(c))) for c in cols})
