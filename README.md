# Entidades

Base comum das entidades do asfeiras.pt, da Lagenda e do De Caminho: câmaras, juntas, associações, organizadores,
salas e espaços, instituições, artistas, artesãos e (como lugares) o património.

Plano: https://claude.ai/artifact/HsCqoMbzNRXHsb7c7ZRn86

## Os dados (`dados/`)

Quatro ficheiros CSV (separador `;`, UTF-8), que se abrem no Excel:

| Ficheiro | Uma linha por… |
|---|---|
| `entidades.csv` | entidade, com um `id` que nunca muda (`cm-<concelho>`, `jf-<dicofre CAOP 2025>`; `mae` liga a junta à câmara) |
| `contactos.csv` | email, telefone, Facebook ou Instagram de uma entidade, com o papel e o estado (devolvido, falhou, nao_enviar = pediu para não receber emails…) |
| `historico.csv` | coisa que aconteceu com uma entidade (respondeu, resposta aplicada, newsletter, pergunta pendente…) |
| `fontes.csv` | página de onde se recolhem eventos (agenda, RSS, iCal, newsletter, plano de feiras, regulamento) |

A coluna `fonte` diz de onde veio cada linha (`asfeiras:juntas.csv`, …). Nada se apaga: uma entidade que deixe de vir
de uma fonte fica, marcada `arquivo:`; o Git guarda todas as versões.

## Ferramentas (`ferramentas/`)

- `importar_asfeiras.py <pasta do ramo fonte do asfeiras>`: fase 1, câmaras e juntas (contactos, redes, respostas,
  newsletters, agendas, emails devolvidos). Pode repetir-se sem duplicar.
- `importar_nipc.py <adjudicantes_base.csv>`: põe o NIPC (coluna `nipc`) nas câmaras e juntas, cruzando pelo nome
  com as entidades adjudicantes do Portal BASE dos contratos públicos (dados abertos). O ficheiro vem do asfeiras
  (workflow «NIPC», `recolha/nipc/adjudicantes_base.csv`). Só escreve cruzamentos únicos com o dígito de controlo
  certo; os duvidosos ficam em `dados/nipc_a_rever.csv`. Um NIPC já na base nunca é mudado.
- `importar_comum.py <pasta do ramo fonte do asfeiras>`: fase 2, lugares e organizadores de todos os sites. Lê o
  registo comum do asfeiras (`comum/lugares.json` e `comum/organizadores.json`, feitos pelo `registo_comum.py` a cada
  recolha: salas dos eventos da Lagenda e do Lykeion, recintos das feiras do asfeiras, e o De Caminho quando existir)
  e o diretório das salas (`cultura/diretorio.json`). Salas ficam `sala-<id da Lagenda>`, recintos
  `recinto-<concelho>-<nome>`, «a confirmar»; quem organiza liga-se à câmara, à junta ou à sala que já está na base, ou
  fica `org-<nome>`, com uma linha «recolha: <sites>» em `fontes.csv`. A coluna `sites` diz onde aparece. Corre sozinho
  no fim de cada «Agenda cultural» do asfeiras (no PC do Paulo), que grava aqui o resultado. Pode repetir-se sem duplicar.
  Lykeion (6/11/2026): as 1 253 instituições do universo académico (`cultura/universo_academico.csv`) entram como
  `ac-<id>` (tipo `instituicao`, casa-mãe em `mae`); a faculdade, o centro de I&D ou a universidade que publica eventos
  liga-se a essa ficha (campo `instituicao` do registo, ou nome/sigla) em vez de ganhar uma `org-…` repetida.
- `exportar_excel.py [saida.xlsx]`: livro Excel com uma folha por tipo de entidade, as quatro tabelas e um resumo.
  Corre-se no PC (`pip install openpyxl` uma vez, depois `python ferramentas/exportar_excel.py entidades.xlsx`).
  Não há workflow no GitHub: lá gastava minutos pagos (decisão do Paulo, 6/11/2026: nada no GitHub a custar dinheiro).
  O workflow «Excel» faz o mesmo no GitHub, só à mão (Actions → «Excel» → Run workflow → Artifacts), porque gasta minutos pagos.

## Ordem da migração

1. Câmaras e juntas (feito).
2. Organizadores das feiras ligados às entidades. Lugares e organizadores de todas as recolhas (Lagenda, Lykeion,
   feiras do asfeiras): feito (6/11/2026, `importar_comum.py`, todas as noites).
3. Exportação da base MySQL da gestão (envios, pessoas das câmaras, vendedores).
4. Lagenda: associações, salas, instituições, artistas.
5. De Caminho: património como lugares.
6. Artesãos CEARTE (não contactar sem o sim do Paulo).
