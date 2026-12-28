#!/usr/bin/env python3
"""Gerador dos blocos do `manual.md` do Cadoc 6209 e montador do mapeamento do cliente.

Os blocos que o manual carrega (as três formas do canal, o bloco misto do Lender, a cópia do conglomerado, a
variante de tabela e as cadeias de opção) saem todos daqui, de um gerador só: o manual copia o texto de `bloco(nome)`
byte a byte, e `tools/test_bcb6209_blocos.py` confere que não há deriva entre os dois. O gerador devolve texto; não lê
nada fora do repositório e não escreve nada nele.

Uso na linha de comando (para quem copia um bloco):
    python3 tools/bcb6209_blocos.py lista          os nomes registrados, um por linha
    python3 tools/bcb6209_blocos.py bloco <nome>   o texto do bloco; nome desconhecido sai com 2 e o nome em stderr
    python3 tools/bcb6209_blocos.py conglomerado <mapeamento-da-lider.yaml> <organization_id> <sufixo>
                                                   a cópia de outra empresa, lida do mapeamento montado da líder (o
                                                   canal, a devolução de Pix e o canal do 03 dela inclusive); erro
                                                   sai com 2

O leiaute de um bloco
---------------------
Um bloco é escrito no leiaute do próprio mapeamento de referência (`binding.example.yaml`): `queries:` e, embaixo,
os itens `  - name:` a dois espaços; `datasets:` e, embaixo, a chave do conjunto a dois espaços, `    fields:` a
quatro e a chave de cada campo a seis. Assim `montar` corta o texto do bloco do mesmo jeito que corta o da
referência. A primeira linha de `bloco(nome)` é sempre `# bloco <nome>`; o corpo traz as consultas (e os campos de
conjunto) que a instituição troca, com comentários em português que dizem o que editar. Um bloco pode ter só
`queries:`, só `datasets:` ou os dois.

A montagem
----------
`montar` EMENDA TEXTO. Cada linha da referência fora de uma consulta trocada ou de um campo respondido fica byte a
byte como estava, de modo que `montar(ref, [], None) == ref` e o texto literal que um cenário do razão copia da
referência continua achando o seu lugar numa variante que não troca aquela consulta. A consulta de um bloco ocupa o
lugar da consulta de mesmo nome (com os comentários de linha logo acima dela); nome novo entra no fim de `queries:`,
na ordem do bloco.

Dois blocos de uma mesma chamada que escrevem a mesma consulta (ou o mesmo campo) levantam `ValueError` com o nome e
os dois blocos, salvo se o segundo declara o primeiro como `base` no registro e o primeiro vem antes na lista. Um
bloco com `base` é gerado A PARTIR do texto da base: o gerador dele lê a consulta do bloco da base
(`yaml.safe_load(bloco(base))`), muda só a parte dele e emite o resultado, e a ligação do canal da base fica nele.

O mesmo vale para o conjunto de `datasets:`: um bloco que escreve o conjunto inteiro e outro que escreve um campo
dele, ou um bloco e uma resposta do cliente no mesmo campo ou conjunto, levantam `ValueError` (um dos dois sumiria).

Um bloco pode também RETIRAR consultas da referência (`retira` no registro): a cadeia alternativa que dispensa parte
da cadeia do padrão tira essas consultas, com os comentários que as abrem, e o resto fica byte a byte. Retirar uma
consulta que a referência não tem levanta `ValueError`.

A devolução de Pix (trilho -> forma)
------------------------------------
A devolução de Pix que a instituição envia se reconhece por uma de três formas. Cada trilho de Pix da Lerian grava a
sua de um jeito:

    trilho       forma (2): marca na transação               forma (1): metadados da rota
    Pix BTG      sempre, por `transferType`                  só com as rotas de devolução separadas
    Pix JD       por `flow` e `direction` (documentação)     -
    Pix Lerian   por `refund_id` (documentação); a chave     -
                 de quem enviou a devolução está em aberto
    (3) reversão do Midaz de um Pix recebido: nenhum trilho da Lerian a usa; o bloco serve a quem a use

A forma (1) é metadado de rota: a instituição separa as rotas e classifica pela rota, sem bloco. A forma (2) é o bloco
`devolucao-pix-<trilho>`: lê a marca só nas linhas do produto 09. A forma (3) é a reversão do Midaz de um Pix recebido
(`devolucao-pix-revert-conta`; o valor `fora` é a própria referência): nenhum trilho de Pix da Lerian a usa, e o bloco
existe para um trilho que a use. As formas do Pix JD e do Pix Lerian vêm da
documentação do Midaz e se conferem sobre lançamentos reais antes do uso.

Um conjunto de bloco que só traz `fields:` troca campo a campo; um que só traz `also:` acrescenta fontes adicionais ao
conjunto da referência (uma segunda cópia soma um item à lista); qualquer outro troca o conjunto inteiro. Um bloco
`derivado` (a cópia do conglomerado) se escreve sobre o mapeamento já montado, com o canal e as respostas da líder, e
`montar` o aplica depois dos outros.
"""
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

import yaml

REFERENCIA = Path(__file__).resolve().parent.parent / "br" / "bcb" / "cadoc-6209" / "binding.example.yaml"

# Registro: nome -> {"funcao": gerador do corpo, "base": nome do bloco de que este parte, ou None, "canal": se o
# bloco liga o canal}. O teste das variantes lê `canal` para saber quais montagens têm de guardar o canal.
BLOCOS = OrderedDict()

PARES_DE_EXEMPLO = [("app", "01"), ("internet", "03")]


def registrar(nome, funcao, base=None, canal=False, pares=None, derivado=False, retira=None, ajusta=None):
    """Registra o bloco `nome`. `funcao(pares)` devolve o corpo (sem o cabeçalho `# bloco`). `canal=True` marca o
    bloco que liga o canal à cadeia do TRANSOPA e do USUREMOT. `pares` é o exemplo próprio do bloco (a forma por
    rota escreve ids de rota, não valores da transação). `derivado=True` marca o bloco que se escreve sobre o
    mapeamento já montado (a cópia do conglomerado leva o canal e as respostas da líder): `funcao(texto)` recebe
    o texto montado até ali, e `montar` aplica o bloco depois dos outros, na ordem da lista. `retira` é a lista de
    consultas da referência que o bloco tira (a cadeia alternativa que dispensa parte da cadeia do padrão). `ajusta` é
    um dict consulta -> função de texto: o bloco muda só uma linha de uma consulta que outro bloco irmão (da mesma
    base) também reescreve; com os dois, a função se aplica ao texto do irmão, e o texto do bloco sozinho já a traz."""
    BLOCOS[nome] = {"funcao": funcao, "base": base, "canal": canal, "pares": pares, "derivado": derivado,
                    "retira": list(retira or []), "ajusta": dict(ajusta or {})}


def _bloco_cru(nome, pares=None):
    """O texto de um bloco como os geradores o escrevem, sem o ajuste de largura. É dele que um bloco com base parte:
    a troca de texto procura a linha em fluxo que a referência tem."""
    if nome not in BLOCOS:
        raise KeyError("bloco desconhecido: %s" % nome)
    if BLOCOS[nome]["derivado"]:
        corpo = BLOCOS[nome]["funcao"](REFERENCIA.read_text(encoding="utf-8"))
        if not corpo.endswith("\n"):
            corpo += "\n"
        return "# bloco %s\n%s" % (nome, corpo)
    exemplo = BLOCOS[nome].get("pares") or PARES_DE_EXEMPLO
    corpo = BLOCOS[nome]["funcao"](exemplo if pares is None else pares)
    if not corpo.endswith("\n"):
        corpo += "\n"
    return "# bloco %s\n%s" % (nome, _com_previa_do_lancamento(corpo))


_PREVIA_DO_LANCAMENTO = (
    "# A prévia lê só consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os\n"
    "# lançamentos por mês e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a tabela.\n")


def _com_previa_do_lancamento(corpo):
    """O bloco que escreve `lancamentos` como composição (lê as linhas de outra consulta) diz, no cabeçalho, qual
    leitura de tabela o cliente abre na prévia: o motor recusa a prévia de uma composição (RPT-0143)."""
    consultas = {q["name"]: q for q in (yaml.safe_load(corpo) or {}).get("queries") or []}
    if "from" not in consultas.get("lancamentos", {}):
        return corpo
    linhas = corpo.split("\n")
    linhas[linhas.index("queries:"):linhas.index("queries:")] = _PREVIA_DO_LANCAMENTO.rstrip("\n").split("\n")
    return "\n".join(linhas)


def bloco(nome, pares=None):
    """O texto YAML de um bloco: `# bloco <nome>` e o corpo, com toda linha em até cem bytes (o comentário refeito e o
    mapa em fluxo escrito em estilo de bloco). `pares` é a lista valor cru -> código do canal. O bloco derivado se
    escreve sobre a referência do repositório (`pares` não conta para ele) e também sai dentro dos cem bytes."""
    texto = _bloco_cru(nome, pares)
    cabecalho, corpo = texto.split("\n", 1)
    return cabecalho + "\n" + _na_largura(corpo)


# ---------------------------------------------------------------- corte do texto

_NOME_DE_CONSULTA = re.compile(r"^  - name: (\S+)\s*$")
_COMENTARIO_DE_CONSULTA = re.compile(r"^  #")
_CONJUNTO = re.compile(r"^  ([A-Za-z_]\w*):\s*$")
_CAMPO = re.compile(r"^      ([A-Za-z_]\w*):")


def _secao(linhas, chave):
    """(inicio, fim) das linhas sob a chave de topo `chave:`; None se ela não existe."""
    inicio = None
    for i, linha in enumerate(linhas):
        if linha.rstrip() == chave + ":":
            inicio = i + 1
            break
    if inicio is None:
        return None
    fim = len(linhas)
    for j in range(inicio, len(linhas)):
        linha = linhas[j]
        if linha and linha[0] not in " #\t":
            fim = j
            break
    return inicio, fim


def _vazia(linha):
    return not linha.strip()


def _segmentos(linhas):
    """As consultas de `queries:`: lista de dicts nome, cabeca (1a linha, com os comentários de cima), nucleo (fim
    do texto da consulta, sem as linhas em branco do rabo) e fim (início da próxima)."""
    secao = _secao(linhas, "queries")
    if secao is None:
        return None, []
    inicio, fim = secao
    achados = [(i, _NOME_DE_CONSULTA.match(linhas[i]).group(1)) for i in range(inicio, fim)
               if _NOME_DE_CONSULTA.match(linhas[i])]
    segmentos = []
    for k, (posicao, nome) in enumerate(achados):
        limite = achados[k - 1][0] if k else inicio - 1
        cabeca = posicao
        while cabeca - 1 > limite and _COMENTARIO_DE_CONSULTA.match(linhas[cabeca - 1]):
            cabeca -= 1
        segmentos.append({"nome": nome, "cabeca": cabeca, "posicao": posicao})
    for k, seg in enumerate(segmentos):
        seg["fim"] = segmentos[k + 1]["cabeca"] if k + 1 < len(segmentos) else fim
        nucleo = seg["fim"]
        while nucleo - 1 > seg["posicao"] and _vazia(linhas[nucleo - 1]):
            nucleo -= 1
        seg["nucleo"] = nucleo
    return (inicio, fim), segmentos


def consultas_do_texto(texto):
    """nome da consulta -> o texto dela (comentários de cima incluídos, linhas em branco do rabo fora)."""
    linhas = texto.split("\n")
    _, segmentos = _segmentos(linhas)
    return OrderedDict((s["nome"], "\n".join(linhas[s["cabeca"]:s["nucleo"]])) for s in segmentos)


def _recuo(linha):
    return len(linha) - len(linha.lstrip(" "))


def _conjuntos(linhas):
    """Os conjuntos de `datasets:` e os campos deles, por posição de linha.

    Devolve (secao, dict): a chave é (conjunto, None) para o conjunto inteiro e (conjunto, campo) para cada campo
    de `fields:`; o valor é (inicio, fim) em linhas. O conjunto termina antes das linhas em branco e dos comentários
    de dois espaços que abrem o seguinte; o campo, antes da primeira linha de recuo até 6 que não é dele."""
    secao = _secao(linhas, "datasets")
    if secao is None:
        return None, {}
    inicio, fim = secao
    chaves = [(i, _CONJUNTO.match(linhas[i]).group(1)) for i in range(inicio, fim) if _CONJUNTO.match(linhas[i])]
    achados = OrderedDict()
    for k, (posicao, nome) in enumerate(chaves):
        limite = chaves[k + 1][0] if k + 1 < len(chaves) else fim
        fim_conjunto = limite
        while fim_conjunto - 1 > posicao and (_vazia(linhas[fim_conjunto - 1])
                                               or _COMENTARIO_DE_CONSULTA.match(linhas[fim_conjunto - 1])):
            fim_conjunto -= 1
        achados[(nome, None)] = (posicao, fim_conjunto)
        campos = [j for j in range(posicao + 1, fim_conjunto) if _CAMPO.match(linhas[j])]
        for n, j in enumerate(campos):
            termino = fim_conjunto
            for m in range(j + 1, fim_conjunto):
                if not _vazia(linhas[m]) and _recuo(linhas[m]) <= 6:
                    termino = m
                    break
            while termino - 1 > j and _vazia(linhas[termino - 1]):
                termino -= 1
            achados[(nome, _CAMPO.match(linhas[j]).group(1))] = (j, termino)
    return secao, achados


# ---------------------------------------------------------------- bloco do canal: coluna

# Os códigos do canal (TRANSOPA) e o que cada um vale no USUREMOT: só o 01 (mobile) e o 03 (internet) são acesso remoto.
CODIGOS_DO_CANAL = ["01", "02", "03", "04", "05", "06", "07", "08", "99"]
CANAL_REMOTO = {"01": "mobile", "03": "internet"}


def _consultas_da_referencia():
    """nome da consulta -> o texto dela na referência do repositório (a fonte de todo bloco que a reescreve)."""
    return consultas_do_texto(REFERENCIA.read_text(encoding="utf-8"))


def _trocar(texto, antigo, novo):
    """Troca `antigo` por `novo`, que tem de aparecer uma vez só: a referência mudou se não aparece."""
    if texto.count(antigo) != 1:
        raise ValueError("a referência mudou: esperava uma vez %r e achei %d" % (antigo, texto.count(antigo)))
    return texto.replace(antigo, novo)


def _caso(nome, coluna, pares):
    """O item de `compute` que leva o valor de `coluna` ao código: `otherwise: refuse`."""
    e = " " * 6
    linhas = ["%s- as: %s" % (e, nome), "%s  case:" % e, "%s    column: %s" % (e, coluna), "%s    when:" % e]
    linhas += ["%s      %s: {constant: %s}" % (e, _json(valor), _json(codigo)) for valor, codigo in pares]
    linhas.append("%s    otherwise: refuse" % e)
    return "\n".join(linhas) + "\n"


SEM_CANAL = "semCanal"


def _caso_preenchido(nome, coluna, pares):
    """O item de `compute` que preenche o canal cru: cada valor que a instituição lista leva o próprio valor
    (`{column: <coluna>}`), e a linha sem valor, ou com valor que a lista não traz, leva a constante `semCanal`.
    Não mapeia código nenhum: o `case` do código fica depois do filtro de produto, e é ele que recusa `semCanal`. A
    junção deixa o canal vazio na transação sem documento, o `sub_type` e o `scheme` podem ser nulos, e o
    agrupamento do motor recusa chave de grupo sem valor: por isso o canal cru nunca entra num `groupBy`."""
    e = " " * 6
    linhas = ["%s- as: %s" % (e, nome), "%s  case:" % e, "%s    column: %s" % (e, coluna), "%s    when:" % e]
    linhas += ["%s      %s: {column: %s}" % (e, _json(valor), coluna) for valor, _ in pares]
    linhas.append("%s    otherwise: {constant: %s}" % (e, SEM_CANAL))
    return "\n".join(linhas) + "\n"


# O acesso ATM de cada linha do TRANSOPA (M p.19): o canal 06 dá o código da instituição (01, 02 ou 03) e todo outro
# canal dá 04. O valor de fábrica do 06 não é código nenhum (como `CANAL_A_DECLARAR`): a geração recusa a linha do
# canal 06 até a instituição escrever o código dela, e sem linha no canal 06 ela gera com o valor de fábrica.
ACESSO_ATM_A_DECLARAR = "ESCREVA-O-ACESSO-ATM"

_COMENTARIO_DO_ACESSO_ATM = (
    "    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da instituição, e todo\n"
    "    # outro canal leva 04. Troque `%s` pelo código da instituição (01, 02 ou 03), uma vez só: um código para o\n"
    "    # canal 06 inteiro é leitura nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado\n"
    "    # em `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas vezes. Separar dois\n"
    "    # tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta que lê o canal tira também as\n"
    "    # linhas das intrabancárias e, na leitura por metadata, para a geração. Use um código só e leve a separação ao\n"
    "    # Banco Central. Enquanto o valor é o de fábrica, a geração recusa a linha do canal 06; sem linha no canal 06\n"
    "    # ela gera.\n" % ACESSO_ATM_A_DECLARAR)


def _caso_do_acesso_atm():
    """O item de `compute` do acesso ATM, na consulta de fim do TRANSOPA: lê o `canal` (coluna da consulta de baixo)."""
    e = " " * 6
    return ("%s- as: acessoAtm\n%s  case:\n%s    column: canal\n%s    when:\n%s      %s: {constant: %s}\n"
            "%s    otherwise: {constant: \"04\"}\n"
            % (e, e, e, e, e, _json("06"), ACESSO_ATM_A_DECLARAR, e))


def _caso_do_remoto():
    return _caso("canalRemoto", "canal", [(c, CANAL_REMOTO.get(c, "fora")) for c in CODIGOS_DO_CANAL])


def _com_calculo(texto, item, antes, comentario=""):
    """Põe o item de `compute` antes da linha `antes` (em consulta com `compute:` ele entra no fim da lista)."""
    marca = "\n" + antes
    if texto.count(marca) != 1:
        raise ValueError("a referência mudou: esperava uma vez %r" % antes)
    if "\n    compute:\n" not in texto:
        item = "    compute:\n" + item
    return texto.replace(marca, "\n" + comentario + item.rstrip("\n") + marca)


def _cabeca(texto, comentario):
    """Põe os comentários logo acima do `- name:` da consulta, depois dos comentários que a referência já tem."""
    linhas = texto.split("\n")
    for i, linha in enumerate(linhas):
        if linha.startswith("  - name: "):
            linhas[i:i] = comentario.rstrip("\n").split("\n")
            break
    return "\n".join(linhas)


CHAVE_DO_CANAL = "canal"
# Ids de rota de exemplo da forma por rota (UUIDs inventados: a instituição escreve os das rotas dela).
PARES_DE_ROTA = [("00000000-0000-4000-8000-00000000a001", "01"), ("00000000-0000-4000-8000-00000000a002", "03")]


def _copia(nome, coluna, indice=6):
    """O item de `compute` que copia `coluna` sob outro nome, sem mapear valor nenhum (o `case` de uma entrada só
    devolve a própria coluna: a mesma forma de `rotaOperacao` na referência)."""
    e = " " * indice
    return ("%s- as: %s\n%s  case: {column: %s, when: {\"-\": {column: %s}}, otherwise: {column: %s}}\n"
            % (e, nome, e, coluna, coluna, coluna))


def _comentarios_e_corpo(texto):
    """(linhas de comentário acima de `- name:`, linhas do resto) de uma consulta."""
    linhas = texto.split("\n")
    i = next(i for i, linha in enumerate(linhas) if linha.startswith("  - name: "))
    return linhas[:i], linhas[i:]


def _renomear(texto, antigo, novo):
    return _trocar(texto, "  - name: %s\n" % antigo, "  - name: %s\n" % novo)


def _consulta_de_canal_da_transacao(leituras):
    """O canal que a instituição grava em `metadata.<chave>` da transação (coleção `transaction` do Mongo do Midaz).
    Devolve o valor cru e a chave da transação sob nome próprio: assim a composição que junta não traz `entity_id`,
    que as junções de rota da cadeia já trazem. Sem `case` de código aqui: o documento ausente não recusa nesta
    leitura, e a tarifa e o Pix recebido seguem sem canal."""
    entradas = ", ".join("{query: %s, column: transaction_id}" % n for n in leituras)
    return (
        "  # O canal gravado pela instituição na metadata da transação (troque `metadata.%s` pela chave dela). A coleção\n"
        "  # `transaction` não tem organização: o escopo da instituição a marca como compartilhada, e a junção por\n"
        "  # `transaction_id` = `entity_id` deixa a leitura dentro do trimestre. Ela traz um documento por transação lida, e o\n"
        "  # teto de `midaz_transaction_mongodb` conta esses documentos. Esta consulta só devolve o valor cru (`canalCru`), vazio na transação sem\n"
        "  # documento ou sem a chave; uma composição de baixo o preenche antes de todo agrupamento, e o `case` do código\n"
        "  # fica depois do filtro de produto, para a tarifa e o Pix recebido gerarem sem canal.\n"
        "  - name: canal_da_transacao\n"
        "    description: O valor cru do canal que a instituição gravou na metadata de cada transação lida.\n"
        "    dataSource: midaz_transaction_mongodb\n"
        "    table: transaction\n"
        "    filters:\n"
        "      - {field: entity_id, operator: in, values: [%s]}\n"
        "    compute:\n%s%s"
        "    select: [metadata.%s]" % (CHAVE_DO_CANAL, entradas, _copia("transacaoDoCanal", "entity_id"),
                                       _copia("canalCru", "metadata." + CHAVE_DO_CANAL), CHAVE_DO_CANAL))


_JUNTA_O_CANAL = ("    join:\n"
                  "      - query: canal_da_transacao\n"
                  "        match: {transaction_id: transacaoDoCanal}\n")


def _leituras_por_transacao(c, saida, pares, liberacoes_so=False):
    """As consultas de cada leitura: a leitura por transação, `canal_da_transacao` (uma só, para as três), a
    composição que junta o valor cru (`canalCru`) e a que o preenche (`canalBruto`, com `semCanal` onde falta). O
    agrupamento do motor recusa chave de grupo vazia, e o documento ausente deixa o valor cru vazio: nenhum
    `groupBy` lê `canalCru`. A composição que preenche ocupa o nome da leitura de antes (onde a leitura agrupa, ela
    agrupa na mesma consulta e volta ao grão de antes), e a cadeia de baixo segue como estava. O `case` do código
    não fica aqui: fica depois do filtro de produto."""
    if not liberacoes_so:
        # lancamentos: a leitura ganha `transaction_id` no grão; a composição volta ao grão de antes, com o canal
        comentarios, corpo = _comentarios_e_corpo(c["lancamentos"])
        leitura = "\n".join(corpo)
        leitura = _renomear(leitura, "lancamentos", "lancamentos_por_transacao")
        leitura = _trocar(leitura, "groupBy: [mes, rotaTransacao, route_id, type, direction]",
                          "groupBy: [mes, rotaTransacao, route_id, transaction_id, type, direction]")
        leitura = _trocar(leitura, "description: Os lançamentos do trimestre, somados por rota.",
                          "description: Os lançamentos do trimestre, somados por rota e por transação.")
        saida["lancamentos_por_transacao"] = (
            "  # Uma linha por grupo de perna, no mínimo duas por transação: `canal_da_transacao` lê a metadata de cada\n"
            "  # transação e `lancamentos` a junta. O teto de linhas da fonte conta essas linhas (padrão: cerca de 75.000\n"
            "  # transações de duas pernas).\n"
            + leitura)
        saida["lancamentos_com_canal"] = (
            "\n".join(comentarios) + "\n"
            "  # Junta o valor cru do canal. A junção o deixa vazio na transação sem documento: o preenchimento e o\n"
            "  # agrupamento ficam na consulta de baixo.\n"
            "  - name: lancamentos_com_canal\n"
            "    description: Os lançamentos do trimestre por transação, com o valor cru do canal da metadata.\n"
            "    from: lancamentos_por_transacao\n" + _JUNTA_O_CANAL.rstrip("\n"))
        saida["lancamentos"] = _preenche_e_agrupa(
            "lancamentos", "lancamentos_com_canal", pares,
            "Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.",
            "[mes, rotaTransacao, route_id, canalBruto, type, direction]",
            "        - {as: transacoes, fn: sum, of: transacoes}\n"
            "        - {as: linhas, fn: sum, of: linhas}\n"
            "        - {as: valor, fn: sum, of: valor}")
    # liberacoes: a leitura já traz `transaction_id`; as duas composições só juntam e preenchem (uma linha por perna)
    leitura = _renomear(c["liberacoes_lidas"], "liberacoes_lidas", "liberacoes_por_transacao")
    saida["liberacoes_por_transacao"] = leitura
    saida["liberacoes_com_canal"] = (
        "  # Junta o valor cru do canal da metadata à perna da liberação. O preenchimento e o `case` do código ficam nas\n"
        "  # consultas de baixo (`liberacoes_lidas` e `liberacoes_trimestre`).\n"
        "  - name: liberacoes_com_canal\n"
        "    description: As pernas de crédito das transações de empréstimo do trimestre, com o valor cru do canal.\n"
        "    from: liberacoes_por_transacao\n" + _JUNTA_O_CANAL.rstrip("\n"))
    saida["liberacoes_lidas"] = _preenche_o_canal(
        "liberacoes_lidas", "liberacoes_com_canal", pares,
        "As pernas de crédito das transações de empréstimo do trimestre, com o canal preenchido.")


def _preenche_o_canal(nome, de, pares, descricao):
    """A composição que preenche `canalBruto` a partir de `canalCru` (a de baixo aplica o `case` do código). Um `case`
    por composição: a que junta não calcula, e a que calcula não junta."""
    return (
        "  # Preenche o canal de toda linha: o valor que a instituição lista fica, e o canal vazio ou que ela não lista\n"
        "  # vira `%(s)s`. Troque os valores pelos mesmos do `case` do código (a lista é a mesma). O `case` do código,\n"
        "  # depois do filtro de produto, recusa `%(s)s`; fora dele a tarifa e o Pix recebido seguem sem canal.\n"
        "  - name: %(n)s\n"
        "    description: %(d)s\n"
        "    from: %(de)s\n"
        "    compute:\n%(c)s" % {"s": SEM_CANAL, "n": nome, "d": descricao, "de": de,
                                  "c": _caso_preenchido("canalBruto", "canalCru", pares)})


def _preenche_e_agrupa(nome, de, pares, descricao, agrupa_por, medidas, depois=""):
    """A composição que preenche `canalBruto` e agrupa pelo canal preenchido na mesma consulta: o motor calcula antes
    de agrupar, e o agrupamento nunca vê o canal cru. Ela não junta (a de cima junta)."""
    return (
        "  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição lista fica, e o\n"
        "  # canal vazio ou que ela não lista vira `%(s)s`. Troque os valores pelos mesmos do `case` do código (a lista\n"
        "  # é a mesma). O `case` do código recusa `%(s)s` depois do filtro de produto.%(o)s\n"
        "  - name: %(n)s\n"
        "    description: %(d)s\n"
        "    from: %(de)s\n"
        "    compute:\n%(c)s"
        "    aggregate:\n"
        "      groupBy: %(g)s\n"
        "      measures:\n%(m)s" % {"s": SEM_CANAL, "n": nome, "d": descricao, "de": de, "o": depois, "g": agrupa_por,
                                    "m": medidas, "c": _caso_preenchido("canalBruto", "canalCru", pares)})


_LEITURAS_DEPOIS = (("{query: lancamentos, ", "{query: lancamentos_por_transacao, "),
                    ("{query: uso_lido, ", "{query: uso_por_transacao, "),
                    ("{query: liberacoes_lidas, ", "{query: liberacoes_por_transacao, "))


def _leituras_que_filtram_pela_leitura(c, saida, trocas):
    """Uma leitura de tabela só se filtra pelos valores de outra leitura de tabela: com a composição no lugar de
    `lancamentos`, `liberacoes_lidas` e `uso_lido`, as consultas de rota e de conta que liam essas três passam a ler
    a leitura por transação (as mesmas colunas, no mesmo texto)."""
    for nome, texto in c.items():
        novo = texto
        for antigo, depois in trocas:
            novo = novo.replace(antigo, depois)
        if novo != texto:
            saida[nome] = novo


def _usos_por_transacao(c, saida, pares):
    comentarios, corpo = _comentarios_e_corpo(c["uso_lido"])
    leitura = _renomear("\n".join(corpo), "uso_lido", "uso_por_transacao")
    leitura = _trocar(leitura, "groupBy: [contaCliente, rotaTransacao, mes]",
                      "groupBy: [contaCliente, rotaTransacao, transaction_id, mes]")
    comentarios = [l for l in comentarios if "A referência não lê o canal" not in l]
    saida["uso_por_transacao"] = (
        "  # Uma linha por transação e conta: `canal_da_transacao` lê o canal de cada transação e `uso_lido` o junta.\n"
        + leitura)
    saida["uso_com_canal"] = (
        "\n".join(comentarios) + "\n"
        "  # O valor cru do canal entra aqui, como em `lancamentos_com_canal`; o preenchimento e o agrupamento ficam\n"
        "  # na consulta de baixo.\n"
        "  - name: uso_com_canal\n"
        "    description: Os créditos do trimestre por transação, com o valor cru do canal da metadata.\n"
        "    from: uso_por_transacao\n" + _JUNTA_O_CANAL.rstrip("\n"))
    saida["uso_lido"] = _preenche_e_agrupa(
        "uso_lido", "uso_com_canal", pares,
        "Os créditos do trimestre com a conta da perna de origem da mesma transação, por rota e mês.",
        "[contaCliente, rotaTransacao, canalBruto, mes]", "        - {as: transacoes, fn: sum, of: transacoes}",
        " O `case` do código fica em `uso_por_mes`.")


def _cadeia_do_canal(c, saida, caso, comentario_do_caso):
    """O que as três formas escrevem igual: o `case` do código depois do filtro de produto e o canal no `groupBy`
    e na abertura das consultas de baixo."""
    texto = _com_calculo(c["operacoes_por_mes"], caso, "    filters:", comentario_do_caso)
    saida["operacoes_por_mes"] = _trocar(texto, "groupBy: [produto, mes]", "groupBy: [canal, produto, mes]")

    saida["liberacoes_trimestre"] = _trocar(
        _com_calculo(c["liberacoes_trimestre"], caso, "    aggregate:"),
        "groupBy: [produto]", "groupBy: [canal, produto]")

    t = c["operacoes_com_liberacoes"]
    t = _trocar(t, "groupBy: [produto, mes]", "groupBy: [canal, produto, mes]")
    t = _trocar(t, "match: {produto: produto}, column: quantidade", "match: {canal: canal, produto: produto}, column: quantidade")
    t = _trocar(t, "match: {produto: produto}, column: valor", "match: {canal: canal, produto: produto}, column: valor")
    saida["operacoes_com_liberacoes"] = _cabeca(t, (
        "  # O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo mês) e no `match` da abertura.\n"
        "  # O console mostra uma consulta com `running` só para leitura: grave este bloco pela API do mapeamento,\n"
        "  # nunca pelo editor.\n"))

    saida["operacoes_trimestre"] = _trocar(
        _com_calculo(c["operacoes_trimestre"], _caso_do_acesso_atm(), "    filters:", _COMENTARIO_DO_ACESSO_ATM),
        "groupBy: [produto]", "groupBy: [canal, acessoAtm, produto]")

    # USUREMOT
    saida["uso_por_mes"] = _trocar(
        _com_calculo(c["uso_por_mes"], caso, "    filters:"),
        "groupBy: [contaCliente, mes]", "groupBy: [contaCliente, canal, mes]")
    saida["uso_de_liberacoes"] = _trocar(
        _com_calculo(c["uso_de_liberacoes"], caso, "    filters:"),
        "groupBy: [account_id]", "groupBy: [account_id, canal]")
    t = c["uso_com_liberacoes"]
    t = _trocar(t, "groupBy: [contaCliente, mes]", "groupBy: [contaCliente, canal, mes]")
    saida["uso_com_liberacoes"] = _trocar(
        t, "match: {contaCliente: account_id}", "match: {contaCliente: account_id, canal: canal}")
    t = _trocar(c["uso_por_conta"], "groupBy: [contaCliente]", "groupBy: [contaCliente, canal]")
    saida["uso_por_conta"] = _trocar(t, "description: As contas que operaram no trimestre, uma linha por conta.",
                                     "description: As contas que operaram no trimestre, uma linha por conta e canal.")

    t = _com_calculo(c["usuarios_titulares"], _caso_do_remoto(), "    filters:")
    t = _trocar(t, "      - {field: tipoConta, operator: eq, values: [cliente]}\n",
                "      - {field: tipoConta, operator: eq, values: [cliente]}\n"
                "      - {field: canalRemoto, operator: nin, values: [fora]}\n")
    saida["usuarios_titulares"] = _trocar(t, "groupBy: [pessoa]", "groupBy: [canalRemoto, pessoa]")

    # o cotitular: por canal, depois o canal em acesso remoto
    t = _trocar(c["cotitulares_por_canal"], "groupBy: [pessoaConjunta]", "groupBy: [canal, pessoaConjunta]")
    saida["cotitulares_por_canal"] = _trocar(
        t, "  # Sem canal, o cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`.\n",
        "  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem da conta.\n")
    saida["cotitulares_por_uso"] = (
        "  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.\n"
        "  - name: cotitulares_por_uso\n"
        "    from: cotitulares_por_canal\n"
        "    compute:\n" + _caso("canalConjunto", "canal", [(c_, CANAL_REMOTO.get(c_, "fora")) for c_ in CODIGOS_DO_CANAL]) +
        "    aggregate:\n"
        "      groupBy: [canalConjunto, pessoaConjunta]\n"
        "      measures:\n"
        "        - {as: cotitulares, fn: sum, of: cotitulares}")
    saida["usuarios_trimestre"] = _trocar(_trocar(
        c["usuarios_trimestre"], "match: {pessoa: pessoaConjunta}",
        "match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}"),
        "- query: cotitulares_por_canal", "- query: cotitulares_por_uso")


def _texto_do_canal(saida, cabecalho):
    texto = "".join(t_.rstrip("\n") + "\n" for t_ in saida.values())
    return (cabecalho + "queries:\n" + texto +
            "\ndatasets:\n"
            "  operacoes:\n    fields:\n      canal: {from: query, column: canal}\n"
            "      acessoAtm: {from: query, column: acessoAtm}\n"
            "  usuarios:\n    fields:\n      canalRemoto: {from: query, column: canalRemoto}\n")


def _comentario_do_caso(coluna):
    return (
        "      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só nas linhas que\n"
        "      # o filtro de produto mantém. Valor que ele não lista para a geração e a mensagem nomeia esta consulta\n"
        "      # e a coluna `%s`.\n" % coluna)


# A instrução de `scheme` do bloco `canal-coluna`, e as duas que a trocam onde a forma lê o canal de outro jeito: nos
# blocos de devolução de Pix a leitura da coluna é `lancamentos_por_transacao` (`liberacoes_lidas` fica no bloco
# `canal-coluna`), e na forma do Lender `liberacoes_lidas` lê a metadata.
_AJUDA_DA_COLUNA = (
    "  # O valor cru do canal está em `transaction.sub_type` (minúscula). Se a instituição o grava em\n"
    "  # `transaction.scheme` (maiúscula), troque `sub_type` por `scheme` aqui, em `liberacoes_lidas` e em `uso_lido` (as\n"
    "  # três leituras leem a coluna) e escreva os valores em maiúscula no `case` de `lancamentos`, de `uso_lido`, de\n"
    "  # `operacoes_por_mes`, de `liberacoes_trimestre`, de `uso_por_mes` e de `uso_de_liberacoes`.\n")
_AJUDA_DA_COLUNA_NO_PIX = (
    "  # O valor cru do canal está em `transaction.sub_type` (minúscula). Se a instituição o grava em\n"
    "  # `transaction.scheme` (maiúscula), troque `sub_type` por `scheme` aqui, em\n"
    "  # `uso_lido`, e no bloco `canal-coluna`, em `liberacoes_lidas` (as três leituras leem a coluna). Escreva os\n"
    "  # valores em maiúscula no `case` de `lancamentos_por_transacao`, de `uso_lido` e de `uso_por_mes`, e, no bloco\n"
    "  # `canal-coluna`, no de `operacoes_por_mes`, de `liberacoes_trimestre` e de `uso_de_liberacoes`.\n")
_AJUDA_DA_COLUNA_NO_LENDER = (
    "  # O valor cru do canal está em `transaction.sub_type` (minúscula). Se a instituição o grava em\n"
    "  # `transaction.scheme` (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido` (as duas\n"
    "  # leituras da coluna; `liberacoes_lidas` lê a metadata) e escreva os valores em maiúscula no `case` de\n"
    "  # `lancamentos`, de `uso_lido`, de `operacoes_por_mes` e de `uso_por_mes`. No de `liberacoes_lidas`, de\n"
    "  # `liberacoes_trimestre` e de `uso_de_liberacoes` valem os valores da metadata.\n")

_AJUDA_DA_COLUNA_NO_PIX_E_LENDER = (
    "  # O valor cru do canal está em `transaction.sub_type` (minúscula). Se a instituição o grava em\n"
    "  # `transaction.scheme` (maiúscula), troque `sub_type` por `scheme` aqui, em\n"
    "  # `uso_lido` (as duas leituras da coluna; `liberacoes_lidas` lê a metadata). Escreva os valores em maiúscula no\n"
    "  # `case` de `lancamentos_por_transacao`, de `uso_lido`, de `uso_por_mes` e, no bloco `canal-coluna`, no de\n"
    "  # `operacoes_por_mes`. No de `liberacoes_lidas`, de `liberacoes_trimestre` e de `uso_de_liberacoes` valem os\n"
    "  # valores da metadata.\n")


def _instrucao_da_montagem(texto, blocos):
    lender = "canal-lender" in blocos
    do_03 = "canal-do-03" in blocos
    if not (lender or do_03):
        return texto
    for velha, nova in ((_AJUDA_DA_COLUNA_NO_PIX, _AJUDA_DA_COLUNA_NO_PIX_E_LENDER if lender else _AJUDA_DA_COLUNA_NO_PIX),
                        (_AJUDA_DA_COLUNA, _AJUDA_DA_COLUNA_NO_LENDER if lender else _AJUDA_DA_COLUNA)):
        palavras = re.sub(r"(?m)^\s*#\s?", "", velha).split()
        padrao = r"\s+(?:#\s+)?".join(re.escape(p) for p in palavras)
        if len(re.findall(padrao, texto)) == 1:
            plana = re.sub(r"(?m)^\s*#\s?", "", nova).replace("\n", " ").strip()
            if do_03:
                plana = plana.replace("`operacoes_por_mes`", "`operacoes_com_canal`")
            return re.sub(padrao, lambda _: plana, texto)
    return texto


def _corpo_canal_coluna(pares):
    c = _consultas_da_referencia()
    caso = _caso("canal", "canalBruto", pares)
    saida = OrderedDict()

    # a leitura do valor cru: `sub_type` (minúscula) ou `scheme` (maiúscula) da transação
    ajuda_da_coluna = _AJUDA_DA_COLUNA
    for nome in ("lancamentos", "liberacoes_lidas", "uso_lido"):
        # as leituras que agrupam trazem o valor cru como `canalCru` e o preenchem em `canalBruto` antes do agrupamento
        crua = "canalBruto" if nome == "liberacoes_lidas" else "canalCru"
        t = _trocar(c[nome], "columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}",
                    "columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id, "
                    "%s: sub_type}" % crua)
        saida[nome] = t
    comentario_do_preenchimento = (
        "      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o agrupamento do motor\n"
        "      # recusa chave de grupo vazia. O valor que a instituição lista fica, e o vazio ou o não listado vira\n"
        "      # `semCanal`. Escreva aqui os mesmos valores do `case` do código: ele recusa `semCanal`, só nas linhas de\n"
        "      # produto; a tarifa e o Pix recebido geram sem canal. Esta leitura não mapeia código nenhum.\n")
    saida["lancamentos"] = _cabeca(_com_calculo(_trocar(
        saida["lancamentos"], "groupBy: [mes, rotaTransacao, route_id, type, direction]",
        "groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]"),
        _caso_preenchido("canalBruto", "canalCru", pares), "    filters:", comentario_do_preenchimento),
        ajuda_da_coluna + "  # O razão leva o canal preenchido, sem código: a tarifa e o Pix recebido não têm canal e precisam gerar.\n")
    saida["liberacoes_lidas"] = _trocar(
        saida["liberacoes_lidas"], "select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]",
        "select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao, canalBruto]")
    saida["uso_lido"] = _com_calculo(_trocar(
        _trocar(saida["uso_lido"], "groupBy: [contaCliente, rotaTransacao, mes]",
                "groupBy: [contaCliente, rotaTransacao, canalBruto, mes]"),
        "  # A referência não lê o canal: `usuarios.canalRemoto` é lacuna, e o grão da conta é só a conta.\n",
        "  # O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em `uso_por_mes`.\n"),
        _caso_preenchido("canalBruto", "canalCru", pares), "    filters:", comentario_do_preenchimento)

    # o `case` do canal, depois do filtro de produto: o valor que ele não lista recusa e a mensagem nomeia a
    # consulta e a coluna `canalBruto`
    _cadeia_do_canal(c, saida, caso, _comentario_do_caso("canalBruto"))
    return _texto_do_canal(saida, (
        "# O canal vem da coluna da transação. A instituição escreve, em cada `case` do canal, cada valor cru dela\n"
        "# e o código do canal; a tarifa e o Pix recebido não precisam de canal.\n"))


registrar("canal-coluna", _corpo_canal_coluna, canal=True)


def _corpo_canal_metadado(pares):
    c = _consultas_da_referencia()
    caso = _caso("canal", "canalBruto", pares)
    saida = OrderedDict()
    _leituras_por_transacao(c, saida, pares)
    _usos_por_transacao(c, saida, pares)
    _leituras_que_filtram_pela_leitura(c, saida, _LEITURAS_DEPOIS)
    # as transações das liberações e dos usos são subconjunto das de `lancamentos_por_transacao` (os mesmos filtros
    # e mais alguns): uma fonte basta
    saida["canal_da_transacao"] = _consulta_de_canal_da_transacao(["lancamentos_por_transacao"])
    _cadeia_do_canal(c, saida, caso, _comentario_do_caso("canalBruto"))
    return _texto_do_canal(saida, (
        "# O canal vem da metadata da transação: `metadata.%s`, na coleção `transaction` de\n"
        "# `midaz_transaction_mongodb`. Cada leitura vira três consultas: a leitura por transação, a composição que\n"
        "# junta o valor de `canal_da_transacao` e a que preenche o canal (`semCanal` onde falta) e, onde a\n"
        "# leitura agrupa, agrupa. Marque a coleção `transaction` como compartilhada no\n"
        "# escopo da instituição (ela não tem organização). A leitura traz uma linha por grupo\n"
        "# de perna, no mínimo duas por transação, e o teto de linhas da fonte conta essas linhas: no padrão, cerca de\n"
        "# 75.000 transações de duas pernas. Dimensione o teto por esse número.\n"
        % CHAVE_DO_CANAL))


registrar("canal-metadado", _corpo_canal_metadado, canal=True)


def _corpo_canal_rota(pares):
    c = _consultas_da_referencia()
    caso = _caso("canal", "rotaTransacao", pares)
    saida = OrderedDict()
    _cadeia_do_canal(c, saida, caso, _comentario_do_caso("rotaTransacao"))
    return _texto_do_canal(saida, (
        "# O canal vem da rota da transação: cada id de rota de transação leva a um código do canal (01 a 08, 99).\n"
        "# Atenção: esta forma serve só a instituição com rotas por canal. Com rotas por fluxo (as rotas dos trilhos\n"
        "# da Lerian), todo Pix cai num canal só, sem recusa, e o manual do Banco Central proíbe isso. Nesse caso,\n"
        "# use a forma por coluna ou por metadata. Os ids abaixo são de exemplo: escreva os das rotas da instituição.\n"))


registrar("canal-rota", _corpo_canal_rota, canal=True, pares=PARES_DE_ROTA)


def _corpo_canal_lender(pares):
    """As liberações leem o canal da metadata da transação; o resto fica na forma do cliente (o bloco da base)."""
    base = consultas_do_texto(_bloco_cru("canal-coluna", pares))
    c = _consultas_da_referencia()
    saida = OrderedDict()
    # a leitura das liberações da base (`liberacoes_lidas`) perde o valor cru da coluna: ele vem da metadata
    lida = base["liberacoes_lidas"]
    lida = _trocar(lida, "rotaTransacao: route_id, canalBruto: sub_type}", "rotaTransacao: route_id}")
    lida = _trocar(lida, "amount, rotaTransacao, canalBruto]", "amount, rotaTransacao]")
    c = dict(c, liberacoes_lidas=lida)
    _leituras_por_transacao(c, saida, pares, liberacoes_so=True)
    _leituras_que_filtram_pela_leitura(c, saida, _LEITURAS_DEPOIS[2:])
    saida["canal_da_transacao"] = _consulta_de_canal_da_transacao(["liberacoes_por_transacao"])
    return _texto_do_canal_so_consultas(saida, (
        "# Bloco misto do Lender: `liberacoes` lê o canal da metadata da transação e `lancamentos` e `uso_por_conta`\n"
        "# ficam na forma do cliente (o bloco `canal-coluna`, que este bloco tem por base: monte os dois, a coluna\n"
        "# primeiro). Toda liberação de empréstimo, do Lender ou não, leva `metadata.%s`, que o cliente grava por\n"
        "# PATCH; o Lender ainda não grava canal. Na cadeia do acesso remoto, a liberação leva o canal da metadata e as\n"
        "# outras transações, o da forma do cliente. Um `case` sobre `rotaTransacao` para o Lender só serve a quem\n"
        "# contrata por um canal só. Escreva em `liberacoes_lidas` (o preenchimento do canal), em `liberacoes_trimestre` e em\n"
        "# `uso_de_liberacoes` os valores da metadata.\n"
        % CHAVE_DO_CANAL))


def _texto_do_canal_so_consultas(saida, cabecalho):
    return cabecalho + "queries:\n" + "".join(t_.rstrip("\n") + "\n" for t_ in saida.values())


registrar("canal-lender", _corpo_canal_lender, base="canal-coluna", canal=True)


# ---------------------------------------------------------------- bloco do conglomerado

# O que o escopo da instituição compartilha não tem organização: a leitura da cópia não leva o filtro dele (FC11).
_COMPARTILHADAS = {("midaz_transaction_mongodb", "transactionroute"), ("midaz_transaction_mongodb", "operationroute"),
                   ("midaz_transaction_mongodb", "transaction")}
# A guarda que lê uma tabela compartilhada (sem organização) devolve à cópia as mesmas linhas que devolve à líder: a
# guarda da líder já vale para a cópia, e a cópia não a leva nem a junta.
_GUARDAS_DA_LIDER = ("trimestre_arquivado",)
# Os dois conjuntos que as outras empresas alimentam por `also`: o OPEINTRA delas é declarado.
_CONJUNTOS_COM_ALSO = ("operacoes", "usuarios")
ORGANIZACAO_DE_EXEMPLO = "00000000-0000-4000-8000-0000000000b0"
SUFIXO_DE_EXEMPLO = "_b"
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_SUFIXO = re.compile(r"^_[a-z0-9_]+$")


def _consulta_em_yaml(texto):
    return yaml.safe_load("queries:\n" + texto)["queries"][0]


def _consultas_citadas(consulta):
    """Os nomes de consulta que uma consulta cita: `from`, `join`, filtro por consulta e abertura de `running`."""
    citadas = []
    if "from" in consulta:
        citadas.append(consulta["from"])
    citadas += [j["query"] for j in consulta.get("join") or [] if "query" in j]
    for filtro in consulta.get("filters") or []:
        citadas += [v["query"] for v in filtro.get("values") or [] if isinstance(v, dict) and "query" in v]
    for correndo in (consulta.get("aggregate") or {}).get("running") or []:
        if "opening" in correndo:
            citadas.append(correndo["opening"]["query"])
    return citadas


def _fecho(consultas, raizes, sem=()):
    """Os nomes do fecho das consultas `raizes`, na ordem em que `consultas` (nome -> texto) as traz. As consultas
    de `sem` não entram no fecho."""
    achados, pilha = set(), list(raizes)
    while pilha:
        nome = pilha.pop()
        if nome in achados or nome in sem:
            continue
        if nome not in consultas:
            raise ValueError("a consulta '%s' não está no mapeamento" % nome)
        achados.add(nome)
        pilha += _consultas_citadas(_consulta_em_yaml(consultas[nome]))
    return [n for n in consultas if n in achados]


def _com_sufixo(texto, nomes, sufixo):
    """O texto de uma consulta com cada nome de `nomes` trocado pelo nome com sufixo: o `name`, o `from`, o
    `join.query`, o filtro por consulta e a abertura do `running`; e, nos comentários, o nome entre crases."""
    alternativas = "|".join(re.escape(n) for n in sorted(nomes, key=len, reverse=True))
    citacao = re.compile(r"\b((?:query|from|name): )(%s)(?![\w-])" % alternativas)
    crases = re.compile(r"`(%s)`" % alternativas)
    saida = []
    for linha in texto.split("\n"):
        if linha.lstrip().startswith("#"):
            saida.append(crases.sub(lambda m: "`%s%s`" % (m.group(1), sufixo), linha))
        else:
            saida.append(citacao.sub(lambda m: m.group(1) + m.group(2) + sufixo, linha))
    return "\n".join(saida)


def _sem_juncao(texto, nomes):
    """O texto de uma consulta sem os itens de `join` que juntam uma consulta de `nomes` (o item e as chaves dele)."""
    linhas, saida, i = texto.split("\n"), [], 0
    itens = ["      - query: %s" % n for n in nomes]
    while i < len(linhas):
        if linhas[i].rstrip() in itens:
            i += 1
            while i < len(linhas) and not _vazia(linhas[i]) and _recuo(linhas[i]) >= 8:
                i += 1
            continue
        saida.append(linhas[i])
        i += 1
    return "\n".join(saida)


def _com_filtro_da_organizacao(texto, organization_id):
    """O texto de uma consulta de tabela com o filtro `organization_id` no fim da lista `filters:` (que ela ganha,
    se não tem)."""
    filtro = "      - {field: organization_id, operator: eq, values: [%s]}" % _json(organization_id)
    linhas = texto.split("\n")
    for i, linha in enumerate(linhas):
        if linha.rstrip() == "    filters:":
            fim = i + 1
            while fim < len(linhas) and not _vazia(linhas[fim]) and _recuo(linhas[fim]) >= 6:
                fim += 1
            linhas.insert(fim, filtro)
            return "\n".join(linhas)
    for i, linha in enumerate(linhas):
        if linha.startswith("    table: "):
            linhas[i + 1:i + 1] = ["    filters:", filtro]
            return "\n".join(linhas)
    raise ValueError("consulta de tabela sem `table:`")


def _chave_plana(valor):
    texto = _json(valor)
    return valor if isinstance(valor, str) and re.match(r"^[A-Za-z_][\w.]*$", valor) else texto


def _fonte_do_conjunto(campos, consulta, recuo):
    e = " " * recuo
    linhas = ["%s- from: {query: %s}" % (e, consulta), "%s  fields:" % e]
    for campo, definicao in campos.items():
        itens = ", ".join("%s: %s" % (k, _chave_plana(v)) for k, v in definicao.items())
        linhas.append("%s    %s: {%s}" % (e, campo, itens))
    return linhas


class _CarregadorSemChaveRepetida(yaml.SafeLoader):
    """O carregador que recusa a chave repetida de um mapa: o Reporter guarda a última, e o texto da cópia não
    pode depender disso."""

    def construct_mapping(self, no, profundo=False):
        vistas = set()
        for chave_no, _ in no.value:
            chave = self.construct_object(chave_no, deep=True)
            if chave in vistas:
                raise ValueError("a chave %r se repete" % (chave,))
            vistas.add(chave)
        return super().construct_mapping(no, profundo)


def _confere_a_copia(copias, nomes, sufixo, organization_id):
    """Recusa a cópia que o texto da líder, escrito à mão em outro layout, deixou errada sem erro de YAML: uma
    chave repetida, uma citação que o sufixo não alcançou (o nome entre aspas já não chega aqui: `_fecho` o
    recusa antes), ou uma leitura de tabela sem o filtro da organização da empresa (exatamente um)."""
    esperados = {n + sufixo for n in nomes}
    filtro = {"field": "organization_id", "operator": "eq", "values": [organization_id]}
    for original, texto in zip(nomes, copias):
        try:
            consulta = yaml.load("queries:\n" + texto, Loader=_CarregadorSemChaveRepetida)["queries"][0]
        except ValueError as erro:
            raise ValueError("a cópia de '%s' não vale: %s (o texto da líder foge do layout que a cópia espera)"
                             % (original, erro))
        for citada in _consultas_citadas(consulta):
            if citada not in esperados:
                raise ValueError("a cópia de '%s' cita '%s', que não é uma consulta da cópia (citação entre aspas?)"
                                 % (original, citada))
        if "table" in consulta and (consulta["dataSource"], consulta["table"]) not in _COMPARTILHADAS:
            propria = [f for f in consulta.get("filters") or [] if isinstance(f, dict)
                       and f.get("field") == "organization_id"]
            if propria != [filtro]:
                raise ValueError("a cópia de '%s' não tem exatamente o filtro organization_id da empresa" % original)


def conglomerado(referencia, organization_id, sufixo):
    """O corpo do bloco `conglomerado`: a cópia, para OUTRA empresa do conglomerado, de toda consulta do fecho de
    `operacoes_trimestre` e de `usuarios_trimestre` do mapeamento `referencia` (o TRANSOPA com a cadeia do 08 e as
    duas guardas dos empréstimos, as guardas das pernas sem rota e da perna externa sem rota, o USUREMOT e o CRM), e
    o `also` dos conjuntos
    `operacoes` e `usuarios` que a liga à líder. `referencia` é o mapeamento da líder já montado (canal e respostas
    incluídos): a cópia segue o canal e as constantes dela. A única entrada da empresa é a `organization_id`.

    Cada consulta ganha o sufixo no nome e em toda referência a outra consulta (`from`, `join`, filtro por consulta,
    abertura de `running`): a cópia só cita consultas da própria empresa, porque a leitura de uma fonte adicional
    não filtra pelos valores de uma leitura da instituição. Toda leitura de tabela que o escopo não compartilha
    ganha `organization_id`; as rotas, o arquivo de partições e a coleção `transaction` do Mongo do Midaz são
    compartilhados e ficam como estão. Nomes de coluna e mapas de `match` não mudam: a cópia junta as guardas
    como a líder, menos a do arquivo de partições (`trimestre_arquivado`): ela lê uma tabela sem organização, as
    mesmas linhas que a da líder, e a da líder já recusa. O OPEINTRA das outras empresas não entra por aqui: a
    instituição o declara. Uma cópia que repete o sufixo de outra do mesmo mapeamento recusa."""
    if not _UUID.match(organization_id or ""):
        raise ValueError("organization_id tem de ser um UUID em minúsculas: %r" % (organization_id,))
    if not _SUFIXO.match(sufixo or ""):
        raise ValueError("o sufixo começa com _ e leva letras minúsculas, números ou _: %r" % (sufixo,))
    dados = yaml.safe_load(referencia) or {}
    conjuntos = dados.get("datasets") or {}
    raizes = []
    for nome in _CONJUNTOS_COM_ALSO:
        origem = ((conjuntos.get(nome) or {}).get("from") or {}).get("query")
        if not origem:
            raise ValueError("o conjunto %s não lê consulta nenhuma neste mapeamento" % nome)
        raizes.append(origem)
    consultas = consultas_do_texto(referencia)
    fecho = _fecho(consultas, raizes, _GUARDAS_DA_LIDER)
    repetidas = [n + sufixo for n in fecho if n + sufixo in consultas]
    if repetidas:
        raise ValueError("o sufixo %r já é de uma cópia deste mapeamento (%s): use outro sufixo para esta empresa"
                         % (sufixo, repetidas[0]))
    copias = []
    for nome in fecho:
        texto = _com_sufixo(_sem_juncao(consultas[nome], _GUARDAS_DA_LIDER), fecho, sufixo)
        consulta = _consulta_em_yaml(consultas[nome])
        if "table" in consulta and (consulta["dataSource"], consulta["table"]) not in _COMPARTILHADAS:
            texto = _com_filtro_da_organizacao(texto, organization_id)
        copias.append(texto)
    _confere_a_copia(copias, fecho, sufixo, organization_id)
    corpo = ["# A cópia das consultas da organização %s, para outra instituição autorizada do conglomerado, listada\n"
             "# em `participantes`. O `also` de `operacoes` e de `usuarios` liga a cópia à líder; o OPEINTRA das\n"
             "# outras instituições se declara em `intrabancariasDeclaradas`. Cada leitura de tabela traz o filtro\n"
             "# `organization_id` da empresa, menos as tabelas que o escopo da instituição compartilha. Cada empresa\n"
             "# a mais leva uma cópia como esta, com\n"
             "# a organização dela e outro sufixo: são %d consultas por empresa.\n"
             % (organization_id, len(copias))]
    corpo.append("queries:\n")
    corpo.append("".join(c.rstrip("\n") + "\n" for c in copias))
    corpo.append("\ndatasets:\n")
    for nome, raiz in zip(_CONJUNTOS_COM_ALSO, raizes):
        campos = OrderedDict((c, d) for c, d in (conjuntos[nome].get("fields") or {}).items()
                             if isinstance(d, dict) and d.get("from") != "manual")
        corpo.append("  %s:\n    also:\n" % nome)
        corpo.append("\n".join(_fonte_do_conjunto(campos, raiz + sufixo, 6)) + "\n")
    return "".join(corpo)


def quantas_consultas(copia):
    """Quantas consultas tem o texto de uma cópia (o corpo de `conglomerado`, com ou sem o cabeçalho do bloco)."""
    return len(yaml.safe_load(copia)["queries"])


registrar("conglomerado",
          lambda texto: conglomerado(texto, ORGANIZACAO_DE_EXEMPLO, SUFIXO_DE_EXEMPLO), derivado=True)


# A cópia que segue a forma do canal da líder: o bloco se escreve sobre a referência já montada com a forma, e leva o
# canal das cópias e, no `also`, as colunas `canal`, `acessoAtm` e `canalRemoto` (campos de preenchimento obrigatório).
# `acessoAtm` sai da consulta da cópia, linha a linha, como o da líder: o canal 06 leva o código da instituição.
_FORMAS_DA_COPIA = OrderedDict([
    ("coluna", ["canal-coluna"]),
    ("metadado", ["canal-metadado"]),
    ("rota", ["canal-rota"]),
    ("lender", ["canal-coluna", "canal-lender"]),
])


def _conglomerado_na_forma(blocos_do_canal):
    lider = montar(REFERENCIA.read_text(encoding="utf-8"), blocos_do_canal, None)
    return (
        "# Esta cópia segue a forma do canal da líder (%s): as consultas do canal da cópia e o `also` com `canal`,\n"
        "# `acessoAtm` e `canalRemoto`. O `acessoAtm` sai da consulta da cópia, como o da líder: no canal 06 a cópia leva\n"
        "# o código de acesso da instituição (o valor de fábrica, que a geração recusa, e que você troca), e fora dele 04.\n"
        "# Os valores crus do canal, e os códigos que eles levam, são os do exemplo da forma: escreva os da empresa.\n"
        % " + ".join(blocos_do_canal)) + conglomerado(lider, ORGANIZACAO_DE_EXEMPLO, SUFIXO_DE_EXEMPLO)


for _forma, _blocos_do_canal in _FORMAS_DA_COPIA.items():
    registrar("conglomerado-canal-" + _forma, lambda pares, b=_blocos_do_canal: _conglomerado_na_forma(b))


# ---------------------------------------------------------------- bloco da variante de tabela

_LEITURAS_DA_TABELA = OrderedDict([
    # conjunto declarado -> (conjunto lido que a variante esvazia, sufixo da tabela, colunas)
    ("operacoesDeclaradas", ("operacoes", "operacoes", ["canal", "produto", "acessoAtm", "quantidade", "valor"])),
    ("intrabancariasDeclaradas", ("intrabancarias", "intrabancarias", ["operacao", "quantidade", "valor"])),
    # `cotitulares` fica de fora: na variante todo cotitular que usou o canal vai em `quantidade` (o teto é 0)
    ("usuariosDeclarados", ("usuarios", "usuarios", ["canalRemoto", "pessoa", "quantidade"])),
])
MOTIVO_DA_VARIANTE = "o trimestre sai da tabela do cliente, nos três conjuntos declarados"


def variante_tabela(referencia, fonte, tabela, motivo=MOTIVO_DA_VARIANTE):
    """O corpo do bloco `variante-tabela` (D21): `operacoes`, `intrabancarias` e `usuarios` ficam vazios, com
    `emptyReason`, e `operacoesDeclaradas`, `intrabancariasDeclaradas` e `usuariosDeclarados` leem, cada um, uma
    tabela do cliente filtrada por `trimestre` (texto `AAAA-MM`) igual a `dataBase`, com `origem`. `fonte` é o nome da
    fonte de dados do cliente e `tabela` o prefixo das três tabelas (`<tabela>_operacoes`, `<tabela>_intrabancarias`
    e `<tabela>_usuarios`). `referencia` é o mapeamento onde o bloco entra: ele tem de trazer os seis conjuntos. Os
    outros conjuntos declarados e `institution` ficam como o mapeamento os tem."""
    conjuntos = (yaml.safe_load(referencia) or {}).get("datasets") or {}
    for declarado, (lido, _, _) in _LEITURAS_DA_TABELA.items():
        for nome in (declarado, lido):
            if nome not in conjuntos:
                raise ValueError("o mapeamento não tem o conjunto %s" % nome)
    if not (motivo or "").strip():
        raise ValueError("o motivo do conjunto vazio não tem texto")
    consultas, secoes = [], []
    for declarado, (lido, sufixo_da_tabela, colunas) in _LEITURAS_DA_TABELA.items():
        nome = "%s_da_tabela" % re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), declarado)
        consultas.append(
            "  - name: %s\n"
            "    description: O que a tabela do cliente declara em %s para o trimestre da geração.\n"
            "    dataSource: %s\n"
            "    table: %s_%s\n"
            "    filters:\n"
            "      - {field: trimestre, operator: eq, values: [{parameter: dataBase}]}\n"
            "    select: [%s, origem]" % (nome, declarado, fonte, tabela, sufixo_da_tabela, ", ".join(colunas)))
        secoes.append("  %s:\n    emptyReason: %s\n" % (lido, _json(motivo)))
        campos = "".join("      %s: {from: query, column: %s}\n" % (c, c) for c in colunas + ["origem"])
        secoes.append("  %s:\n    from: {query: %s}\n    fields:\n%s" % (declarado, nome, campos))
    return (
        "# O trimestre sai da tabela do cliente, não do razão. `trimestre` é texto `AAAA-MM`, o último mês do\n"
        "# trimestre (`2027-03`); outro formato lê zero linhas e a geração recusa. A tabela tem uma linha por chave\n"
        "# do grão e por trimestre, e `origem` nomeia as partes que a linha soma. Em `usuariosDeclarados` a coluna\n"
        "# `cotitulares` fica vazia: todo cotitular que usou o canal vai em `quantidade`. Marque as três tabelas\n"
        "# como compartilhadas no escopo da instituição.\n"
        "queries:\n" + "\n".join(consultas) + "\n\ndatasets:\n" + "".join(secoes))


registrar("variante-tabela", lambda pares: variante_tabela(REFERENCIA.read_text(encoding="utf-8"),
                                                          "base_do_cliente", "cadoc6209"))


# ---------------------------------------------------------------- blocos da mesma titularidade

# As consultas da cadeia do padrão (`mesmoConjunto`) que as duas cadeias alternativas não usam. As duas guardam
# `rotas_de_transferencia`, `transferencias`, o pagador do grupo, `cotitulares`, `membros`, `membros_da_origem`,
# `membros_do_destino` e a OPEINTRA que lê o resultado (`intrabancarias_com_mesma`).
_RETIRADAS_DA_MESMA = ["conjuntas", "titular_do_destino", "conjunta_da_origem", "conjunta_do_destino",
                       "pares_conjuntos", "principais_procurados", "principais_de_fora", "membros_dos_pares",
                       "membros_procurados", "membros_de_fora", "pares_conferidos", "pares_iguais",
                       "creditos_marcados", "creditos_com_marcas", "creditos_pelo_destino"]

_CABECALHO_DA_MESMA = (
    "# Critério desta cadeia: %s\n"
    "# Quem é titular de uma conta, de um jeito ou de outro, é uma PESSOA, e a pessoa é o documento do CRM: o titular\n"
    "# do `holder_id` da conta (o cadastro `holders`, lido pela conta) e os cotitulares das contas conjuntas\n"
    "# (`aliases.related_parties` com `PRIMARY_HOLDER` e vínculo vigente no fim do trimestre). Uma conta pagadora sem\n"
    "# titular nenhum (sem `holder_id` e sem cotitular no CRM) nunca é de mesma titularidade. Entre ledgers, a\n"
    "# pagadora vem da transação irmã do grupo, como na cadeia do padrão. A conta de cada pessoa se conta numa\n"
    "# composição (`contas_por_pessoa`) e o filtro está na coluna que ela calculou, porque `having` só roda numa\n"
    "# leitura de tabela e a pessoa (o documento) não é coluna de tabela do razão. Esta é a nossa leitura: as fontes\n"
    "# não definem o termo para conta conjunta.\n"
    "# Para usar este bloco, apague do mapeamento as consultas que ele dispensa: %s;\n"
    "# o resto da cadeia do padrão, a OPEINTRA e a abertura dela ficam como estão.\n"
    "# O custo é o das contas todas: a leitura de contas não tem mais o corte dos titulares com mais de uma conta,\n"
    "# que só uma leitura de tabela faz, e a pessoa não é coluna dela. Meça no volume da instituição.\n")

_PESSOAS = r"""  - name: contas_do_titular
    description: As contas com titular cadastrado, para contar as contas de cada pessoa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - {field: holder_id, operator: notNull}
    select: [id, holder_id]
  - name: titulares_cadastrados
    description: O documento de cada titular das contas lidas, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_do_titular, column: holder_id}]}
    select: [_id, document]
  - name: documentos_dos_titulares
    from: titulares_cadastrados
    compute:
      - as: titularDoCadastro
        case: {column: _id, when: {"-": {column: _id}}, otherwise: {column: _id}}
      - as: pessoa
        case: {column: document, when: {"-": {column: document}}, otherwise: {column: document}}
    filters:
      - {field: document, operator: notNull}
    aggregate:
      groupBy: [titularDoCadastro, pessoa]
      measures:
        - {as: cadastros, fn: count, of: pessoa}
  # O titular sem cadastro no CRM, ou sem documento, não é pessoa nenhuma: a conta sai aqui.
  - name: contas_com_documento
    from: contas_do_titular
    join:
      - query: documentos_dos_titulares
        match: {holder_id: titularDoCadastro}
        type: inner
  - name: contas_por_pessoa
    from: contas_com_documento
    aggregate:
      groupBy: [pessoa]
      measures:
        - {as: contas, fn: count, of: id}
  # Critério desta cadeia: %(criterio)s
  # A pessoa é o documento do CRM (o titular do `holder_id` e os cotitulares das contas conjuntas). Esta é a nossa
  # leitura: as fontes não definem o termo para conta conjunta. Com todo titular cadastrado no CRM e com documento,
  # a OPEINTRA 03 sai igual ou menor que a do padrão; um titular sem cadastro ou sem documento não é pessoa e pode
  # fazê-la sair maior. A TRANSOPA 03 continua com toda transferência.
  # ---------------------------------------------------------------- mesma titularidade (sai da OPEINTRA 03)
  - name: %(primeira)s
    description: As pessoas com mais de uma conta; o filtro está na coluna `contas`, que a composição calculou.
    from: contas_por_pessoa
    filters:
      - {field: contas, operator: gt, values: ["1"]}
    aggregate:
      groupBy: [pessoa]
      measures:
        - {as: variasContas, fn: count, of: pessoa}
  - name: pessoas_cotitulares
    description: As pessoas que são cotitulares de alguma conta conjunta.
    from: membros
    compute:
      - as: eCotitular
        case: {column: membro, when: {"-": {constant: "1"}}, otherwise: {constant: "1"}}
    aggregate:
      groupBy: [membro, eCotitular]
      measures:
        - {as: contasConjuntas, fn: count, of: contaConjunta}
  - name: contas_com_marcas_da_pessoa
    from: contas_com_documento
    join:
      - query: %(primeira)s
        match: {pessoa: pessoa}
      - query: pessoas_cotitulares
        match: {pessoa: membro}
  # Só interessa a pessoa que pode ser comum a duas contas: a que tem mais de uma conta, ou a que é cotitular.
  - name: contas_da_pessoa
    from: contas_com_marcas_da_pessoa
    compute:
      - as: relevante
        case: {column: variasContas, when: {"1": {constant: "1"}}, otherwise: {column: eCotitular}}
  - name: titular_da_conta
    description: A pessoa de cada conta que pode ser comum a duas contas.
    from: contas_da_pessoa
    filters:
      - {field: relevante, operator: notNull}
    aggregate:
      groupBy: [id, pessoa]
      measures:
        - {as: marcas, fn: count, of: relevante}
"""

_CREDITOS = r"""  # A pessoa da conta pagadora, de toda conta com documento: a pagadora precisa ser vista inteira.
  - name: titular_da_origem
    from: contas_com_documento
    compute:
      - as: contaOrigem
        case: {column: id, when: {"-": {column: id}}, otherwise: {column: id}}
      - as: pessoaOrigem
        case: {column: pessoa, when: {"-": {column: pessoa}}, otherwise: {column: pessoa}}
    aggregate:
      groupBy: [contaOrigem, pessoaOrigem]
      measures:
        - {as: contasOrigem, fn: count, of: contaOrigem}
  # A pessoa de uma conta que recebe, para saber se uma pessoa da pagadora é titular da que recebe.
  - name: titular_origem_no_destino
    from: titular_da_conta
    compute:
      - as: contaNoDestino
        case: {column: id, when: {"-": {column: id}}, otherwise: {column: id}}
      - as: pessoaNoDestino
        case: {column: pessoa, when: {"-": {column: pessoa}}, otherwise: {column: pessoa}}
    aggregate:
      groupBy: [contaNoDestino, pessoaNoDestino]
      measures:
        - {as: igualAoDestino, fn: count, of: contaNoDestino}
  - name: creditos_com_titular
    from: creditos_com_origem
    join:
      - query: titular_da_origem
        match: {origem: contaOrigem}
  # O titular da pagadora entre as pessoas da conta que recebe: é o titular dela ou um cotitular.
  - name: titular_no_destino
    from: creditos_com_titular
    join:
      - query: titular_origem_no_destino
        match: {account_id: contaNoDestino, pessoaOrigem: pessoaNoDestino}
      - query: membros_do_destino
        match: {account_id: contaComMembro, pessoaOrigem: membroDestino}
  - name: titular_achado_no_destino
    from: titular_no_destino
    compute:
      - as: achouTitular
        case: {column: igualAoDestino, when: {"1": {constant: "1"}}, otherwise: {column: achado}}
  # Os cotitulares da pagadora, um por linha, cada um entre as pessoas da conta que recebe.
  - name: creditos_com_membros_da_origem
    from: creditos_com_origem
    join:
      - query: membros_da_origem
        match: {origem: contaDoMembro}
  - name: membros_da_origem_no_destino
    from: creditos_com_membros_da_origem
    join:
      - query: titular_origem_no_destino
        match: {account_id: contaNoDestino, membroOrigem: pessoaNoDestino}
      - query: membros_do_destino
        match: {account_id: contaComMembro, membroOrigem: membroDestino}
  - name: membros_achados_no_destino
    from: membros_da_origem_no_destino
    compute:
      - as: achouMembro
        case: {column: igualAoDestino, when: {"1": {constant: "1"}}, otherwise: {column: achado}}
  # Por crédito: quantos cotitulares a pagadora tem e quantos deles estão entre as pessoas da conta que recebe.
  - name: membros_por_credito
    from: membros_achados_no_destino
    aggregate:
      groupBy: [id, account_id]
      measures:
        - {as: tamanho, fn: count, of: membroOrigem}
        - {as: achados, fn: count, of: achouMembro}
"""

_VEREDITO_DO_PADRAO = r"""      - as: operacaoDaMesma
        case: {column: type, when: {CREDIT: {constant: "03"}, OVERDRAFT: {constant: "03"}}, otherwise: refuse}
      - as: quantidadeDaMesma
        case: {column: type, when: {CREDIT: {constant: "-1"}, OVERDRAFT: {constant: "0"}}, otherwise: refuse}
      - as: valorDaMesma
        case: {column: type, when: {CREDIT: {negate: valorDoCredito}, OVERDRAFT: {negate: valorDoCredito}}, otherwise: refuse}
"""

_COMUM = r"""  # Titular comum: basta uma pessoa nas duas contas. Ou o titular da pagadora está entre as pessoas da conta que
  # recebe, ou algum cotitular da pagadora está.
  - name: credito_com_membro_comum
    from: membros_por_credito
    compute:
      - as: membroComum
        case: {column: id, when: {"-": {constant: sim}}, otherwise: {constant: sim}}
    filters:
      - {field: achados, operator: gt, values: ["0"]}
    aggregate:
      groupBy: [id, account_id, membroComum]
      measures:
        - {as: membrosComuns, fn: only, of: achados}
  - name: creditos_com_cruzamento
    from: titular_achado_no_destino
    join:
      - query: credito_com_membro_comum
        match: {id: id, account_id: account_id}
  - name: creditos_com_veredito
    from: creditos_com_cruzamento
    compute:
      - as: mesmaTitularidade
        case: {column: achouTitular, when: {"1": {constant: sim}}, otherwise: {column: membroComum}}
""" + _VEREDITO_DO_PADRAO

_POR_SENTIDO = r"""  # Por sentido: toda pessoa da conta pagadora está entre as pessoas da conta que recebe (a conta individual de A
  # para a conjunta de A e B, sim; a conjunta de A e B para a individual de A, não). Cada cotitular da pagadora
  # tem de ser achado (`achados` igual a `tamanho`, duas contagens da mesma composição), e o titular dela também.
  # A pagadora sem pessoa nenhuma não passa: zero achados de zero não é subconjunto.
  - name: credito_com_membros
    from: membros_por_credito
    compute:
      - as: comMembros
        case: {column: id, when: {"-": {constant: sim}}, otherwise: {constant: sim}}
    filters:
      - {field: tamanho, operator: gt, values: ["0"]}
    aggregate:
      groupBy: [id, account_id, comMembros]
      measures:
        - {as: membrosDaOrigem, fn: only, of: tamanho}
  - name: credito_com_membros_achados
    from: membros_por_credito
    compute:
      - as: todosOsMembros
        case: {column: id, when: {"-": {constant: sim}}, otherwise: {constant: sim}}
    filters:
      - {field: achados, operator: eq, values: [{column: tamanho}]}
    aggregate:
      groupBy: [id, account_id, todosOsMembros]
      measures:
        - {as: membrosConferidos, fn: only, of: achados}
  # Um parceiro por composição que devolve `id` e `account_id`: as duas marcas entram uma por vez.
  - name: creditos_com_membros_lidos
    from: titular_achado_no_destino
    join:
      - query: credito_com_membros
        match: {id: id, account_id: account_id}
  - name: creditos_com_cruzamento
    from: creditos_com_membros_lidos
    join:
      - query: credito_com_membros_achados
        match: {id: id, account_id: account_id}
  - name: creditos_com_veredito
    from: creditos_com_cruzamento
    compute:
      - as: seTitular
        case: {column: contasOrigem, when: {"1": {column: achouTitular}}, otherwise: {constant: "1"}}
      - as: sePessoa
        case: {column: comMembros, when: {sim: {constant: "1"}}, otherwise: {column: contasOrigem}}
""" + _VEREDITO_DO_PADRAO + r"""  - name: mesma_titularidade_trimestre
    from: creditos_com_veredito
    filters:
      - {field: seTitular, operator: eq, values: ["1"]}
      - {field: sePessoa, operator: eq, values: ["1"]}
      - {field: todosOsMembros, operator: eq, values: [sim]}
    aggregate:
      groupBy: [operacaoDaMesma]
      measures:
        - {as: quantidadeMesma, fn: sum, of: quantidadeDaMesma}
        - {as: valorMesma, fn: sum, of: valorDaMesma}
"""


_LARGURA = 100
_FLUXO = re.compile(r"^(?P<recuo> *)(?P<traco>- )?(?:(?P<chave>[A-Za-z_]\w*): )?(?P<fluxo>[\[{].*[\]}])$")
_COMENTARIO = re.compile(r"^(?P<recuo> *)# ?(?P<texto>.*)$")


def _em_bloco(linha):
    """Escreve em estilo de bloco (uma chave por linha) a linha de YAML em fluxo que passa da largura; a linha que
    cabe volta como veio. A linha longa que sobra tem de ser um mapa ou uma lista em fluxo, com chave ou com traço
    (é o que os geradores escrevem): outra forma levanta `ValueError` em vez de passar da largura em silêncio."""
    if _bytes(linha) <= _LARGURA:
        return [linha]
    fim_de_linha = re.match(r"^(?P<codigo>.*?\S) {2,}# (?P<texto>.*)$", linha)
    if fim_de_linha and not linha.lstrip().startswith("#"):
        codigo, texto = fim_de_linha.group("codigo"), fim_de_linha.group("texto")
        if _bytes(codigo + "  # " + texto) <= _LARGURA:
            return [codigo + "  # " + texto]
    regua = re.match(r"^( *# )(-{10,})( .*)$", linha)
    if regua:
        return [regua.group(1) + "-" * (len(regua.group(2)) - (_bytes(linha) - _LARGURA)) + regua.group(3)]
    descricao = re.match(r"^( *)description: (.*)$", linha)
    if descricao and ": " not in descricao.group(2) and " #" not in descricao.group(2):
        recuo = descricao.group(1)
        return _quebrar(descricao.group(2), recuo + "description: ", recuo + "  ")
    achado = _FLUXO.match(linha)
    if not achado:
        raise ValueError("a linha passa de cem bytes e o gerador não sabe quebrá-la (um valor do canal longo demais?): %r"
                         % linha.strip())
    recuo, traco, chave = achado.group("recuo"), achado.group("traco"), achado.group("chave")
    valor = yaml.safe_load(achado.group("fluxo"))
    corpo = yaml.safe_dump(valor, default_flow_style=False, sort_keys=False, allow_unicode=True,
                           width=10000).splitlines()
    if chave:
        return [recuo + (traco or "") + chave + ":"] + [recuo + "  " + (("  " if traco else "") + c) for c in corpo]
    return [recuo + traco + corpo[0]] + [recuo + "  " + c for c in corpo[1:]]


def _bytes(texto):
    return len(texto.encode("utf-8"))


def _quebrar(texto, primeiro, seguinte, largura=_LARGURA):
    """Quebra o texto em linhas de até cem bytes (a conta do `awk` que confere o manual), só entre palavras."""
    linhas, atual, vazia = [], primeiro, True
    for palavra in texto.split():
        candidata = atual + palavra if vazia else atual + " " + palavra
        if _bytes(candidata) > largura and not vazia:
            linhas.append(atual)
            atual = seguinte + palavra
        else:
            atual = candidata
        vazia = False
    linhas.append(atual)
    return linhas


def _quebrar_sem_marca(texto, prefixo):
    """Quebra o comentário em linhas de cem bytes, sem deixar que uma linha comece em `# bloco`: o manual e o teste
    de deriva tomam essa abertura por cabeçalho de bloco. Se a quebra cai ali, estreita a largura e quebra de novo."""
    for largura in range(_LARGURA, _LARGURA - 20, -1):
        linhas = _quebrar(texto, prefixo, prefixo, largura)
        if not any(l.startswith("# bloco") for l in linhas):
            return linhas
    raise ValueError("não achei uma quebra do comentário sem a abertura `# bloco`: %r" % texto[:60])


def _comentarios_na_largura(linhas):
    """Refaz o parágrafo de comentário (linhas seguidas, no mesmo recuo) que tem uma linha acima da largura."""
    saida, i = [], 0
    while i < len(linhas):
        achado = _COMENTARIO.match(linhas[i])
        if not achado:
            saida.append(linhas[i])
            i += 1
            continue
        j = i
        while j < len(linhas):
            outro = _COMENTARIO.match(linhas[j])
            if not outro or outro.group("recuo") != achado.group("recuo") or outro.group("texto").startswith("--"):
                break
            j += 1
        if j == i:
            saida.append(linhas[i])
            i += 1
            continue
        grupo = linhas[i:j]
        if any(_bytes(g) > _LARGURA for g in grupo):
            prefixo = achado.group("recuo") + "# "
            texto = " ".join(_COMENTARIO.match(g).group("texto") for g in grupo)
            saida.extend(_quebrar_sem_marca(texto, prefixo))
        else:
            saida.extend(grupo)
        i = j
    return saida


def _na_largura(texto):
    """O texto do bloco com cada linha dentro de cem caracteres: o comentário refeito e o fluxo em bloco."""
    linhas = _comentarios_na_largura(texto.splitlines())
    saida = []
    for linha in linhas:
        saida.extend(_em_bloco(linha))
    return "\n".join(saida) + "\n"


def _corpo_da_mesma(criterio, especifico):
    cabecalho = _CABECALHO_DA_MESMA % (criterio, ", ".join(_RETIRADAS_DA_MESMA))
    pessoas = _PESSOAS % {"primeira": "titulares_com_varias_contas", "criterio": criterio}
    return _na_largura(cabecalho + "queries:\n" + pessoas + _CREDITOS + especifico)


def _corpo_titular_comum(pares):
    return _corpo_da_mesma("o titular comum: as duas contas têm ao menos uma pessoa em comum.", _COMUM)


def _corpo_por_sentido(pares):
    return _corpo_da_mesma("o sentido da transferência: toda pessoa da conta pagadora é pessoa da conta que recebe.",
                           _POR_SENTIDO)


registrar("mesma-titular-comum", _corpo_titular_comum, retira=_RETIRADAS_DA_MESMA)
registrar("mesma-por-sentido", _corpo_por_sentido, retira=_RETIRADAS_DA_MESMA)


# ---------------------------------------------------------------- devolução de Pix (a marca que o trilho grava)

MARCA_BRUTA = "marcaBruta"


def _produtos_antes_da_marca():
    """Os valores que `produto` pode ter em `partes_por_produto`, sem o 09: a lista do `case` de `produtoDaRota` na
    referência. O 08 não está nela (vem de `liberacoes`)."""
    texto = _consultas_da_referencia()["partes_da_rota"]
    caso = [c for c in yaml.safe_load("queries:\n" + texto)["queries"][0]["compute"] if c["as"] == "produtoDaRota"][0]
    return [str(v) for v in caso["case"]["when"] if str(v) != "09"]


SEM_MARCA = "semMarca"


def _marca_por_transacao(base, saida, marcas, trilho, so_devolucoes=False, forma="coluna", so_valor=None):
    """A leitura da marca que o trilho grava na metadata da transação, escrita uma vez para todo bloco de devolução de
    Pix, para o 09 e para o USUREMOT. `marcas` é a lista de ternas (coluna, chave da metadata, valores que a marca
    pode ter): o trilho que grava duas marcas lê as duas. Parte do texto de `lancamentos` do bloco da base (a forma
    por coluna do canal): a leitura de tabela passa a ter o grão da transação (`transaction_id` no `groupBy`),
    `marca_da_transacao` lê o valor cru de `metadata.<chave>` na coleção `transaction` (sem `case`: o documento sem a
    marca não recusa nesta leitura) e a composição `lancamentos` junta os dois e volta ao grão de antes, com as
    colunas das marcas. `_uso_da_marca` faz o mesmo com `uso_lido`. Com `so_devolucoes` o par único é (coluna da
    etiqueta, chave): a leitura guarda só as transações que têm a chave e dá a cada uma a etiqueta `devolucao`. É uma
    etiqueta, não uma classificação, e só existe porque um `case` não testa presença. Com `so_valor` a leitura guarda
    só as transações em que a chave tem esse valor (o `eq` no lugar do `notNull`). O nome da chave da transação
    na leitura da marca não é `entity_id`: as junções de rota da cadeia já trazem esse nome. As consultas de rota
    que filtravam pelos valores de `lancamentos` passam a filtrar pela leitura por transação.
    A junção deixa a marca vazia na transação sem documento ou sem a chave, e o agrupamento do motor recusa chave de
    grupo sem valor. Por isso a marca crua (`<coluna>Crua`) não entra em nenhum `groupBy`: uma composição entre a
    junção e o agrupamento preenche `<coluna>` com um `case` cujo `otherwise` é a constante `semMarca` (que nenhuma
    marca real tem), e o agrupamento usa `<coluna>`. Sem `so_devolucoes`, o produto 09 com marca que a cadeia não lista,
    ou sem marca, continua recusando mais abaixo, em `<trilho>_do_09`. Com `so_devolucoes` (o Pix Lerian) nada recusa
    ali: a linha do 09 sem etiqueta é o Pix enviado comum e passa, e só a etiqueta `devolucao` tira a linha do 09.
    O filtro por `entity_id` só aceita os valores de uma leitura de tabela (o motor recusa o de uma composição): na
    forma da coluna é `uso_lido`, e na do metadado, onde `uso_lido` é uma composição, é `uso_por_transacao`.
    Na forma `metadado` do canal a leitura por transação já existe (`lancamentos_por_transacao`, `uso_por_transacao`):
    a marca se junta em `lancamentos_com_canal` e se preenche, com o canal, em `lancamentos`, e o `uso_lido` ganha a
    transação no grão (ver `_marca_na_forma_do_metadado`)."""
    if forma == "coluna":
        comentarios, corpo = _comentarios_e_corpo(
            _trocar(base["lancamentos"], _AJUDA_DA_COLUNA, _AJUDA_DA_COLUNA_NO_PIX))
        leitura = _renomear("\n".join(corpo), "lancamentos", "lancamentos_por_transacao")
        leitura = _trocar(leitura, "groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]",
                          "groupBy: [mes, rotaTransacao, route_id, canalBruto, transaction_id, type, direction]")
        leitura = _trocar(leitura, "description: Os lançamentos do trimestre, somados por rota.",
                          "description: Os lançamentos do trimestre, somados por rota e por transação.")
        saida["lancamentos_por_transacao"] = (
            "\n".join(comentarios) + "\n"
            "  # Uma linha por transação: `marca_da_transacao` lê a marca de cada uma e `lancamentos` a junta.\n" + leitura)
    chaves = " e ".join("`metadata.%s`" % chave for _, chave, _ in marcas)
    filtro = ""
    if so_devolucoes:
        coluna, chave, _ = marcas[0]
        filtro = "      - {field: metadata.%s, operator: notNull}\n" % chave
        if so_valor is not None:
            filtro = "      - {field: metadata.%s, operator: eq, values: [%s]}\n" % (chave, so_valor)
        calculos = (_copia("transacaoDaMarca", "entity_id") +
                    "      - as: %s\n"
                    "        case: {column: metadata.%s, when: {\"-\": {constant: devolucao}}, "
                    "otherwise: {constant: devolucao}}\n" % (coluna + "Crua", chave))
    else:
        calculos = _copia("transacaoDaMarca", "entity_id") + "".join(
            _copia(coluna + "Crua", "metadata." + chave) for coluna, chave, _ in marcas)
    saida["marca_da_transacao"] = (
        "  # A marca que o trilho grava na transação (%(c)s, coleção `transaction` de\n"
        "  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a marca como\n"
        "  # compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro do trimestre. Esta\n"
        "  # consulta só devolve o valor cru%(etiqueta)s; o `case` que o lê fica em `%(t)s_do_09`, e só nas linhas do 09.\n"
        "  - name: marca_da_transacao\n"
        "    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.\n"
        "    dataSource: midaz_transaction_mongodb\n"
        "    table: transaction\n"
        "    filters:\n"
        "      - {field: entity_id, operator: in, values: [{query: lancamentos_por_transacao, column: transaction_id}, "
        "{query: %(u)s, column: transaction_id}]}\n"
        "%(filtro)s"
        "    compute:\n%(copias)s"
        "    select: [%(sel)s]" % {
            "c": chaves, "t": trilho, "copias": calculos, "filtro": filtro,
            "u": "uso_lido" if forma == "coluna" else "uso_por_transacao",
            "sel": ", ".join("metadata." + chave for _, chave, _ in marcas),
            "etiqueta": " e só das transações que têm a chave, com a etiqueta `devolucao`" if so_devolucoes else ""})
    if forma == "metadado":
        _marca_na_forma_do_metadado(base, saida, marcas)
        return
    saida["lancamentos_com_marca"] = (
        "  # Junta a marca crua à linha de cada transação. A junção deixa a marca vazia na transação que não tem\n"
        "  # documento ou não tem a chave: o agrupamento do motor recusa chave de grupo vazia, e por isso o\n"
        "  # agrupamento fica duas consultas abaixo, depois de `lancamentos_marcados` preencher a marca.\n"
        "  - name: lancamentos_com_marca\n"
        "    description: Os lançamentos do trimestre por transação, com o valor cru da marca da metadata.\n"
        "    from: lancamentos_por_transacao\n"
        "    join:\n"
        "      - query: marca_da_transacao\n"
        "        match: {transaction_id: transacaoDaMarca}\n")
    calculos = _preenche_a_marca(marcas)
    saida["lancamentos_marcados"] = (
        "  # Preenche a marca de toda linha: o valor que o bloco conhece fica, e a marca vazia ou que o bloco não\n"
        "  # conhece vira `%(s)s`. O produto 09 com `%(s)s` recusa mais abaixo; fora do 09 a marca não se lê.\n"
        "  - name: lancamentos_marcados\n"
        "    description: Os lançamentos por transação com a marca preenchida em toda linha.\n"
        "    from: lancamentos_com_marca\n"
        "    compute:\n%(c)s" % {"s": SEM_MARCA, "c": calculos})
    saida["lancamentos"] = (
        "  # Volta ao grão de antes, agrupando pela marca preenchida, nunca pela crua.\n"
        "  - name: lancamentos\n"
        "    description: Os lançamentos do trimestre, somados por rota, com a marca da metadata.\n"
        "    from: lancamentos_marcados\n"
        "    aggregate:\n"
        "      groupBy: [mes, rotaTransacao, route_id, canalBruto, %s, type, direction]\n"
        "      measures:\n"
        "        - {as: transacoes, fn: sum, of: transacoes}\n"
        "        - {as: linhas, fn: sum, of: linhas}\n"
        "        - {as: valor, fn: sum, of: valor}" % ", ".join(coluna for coluna, _, _ in marcas))
    c = _consultas_da_referencia()
    saida["pernas_classificadas"] = c["pernas_classificadas"].replace(
        "{query: lancamentos, ", "{query: lancamentos_por_transacao, ")
    _uso_da_marca(base, saida, marcas)


def _marca_na_forma_do_metadado(base, saida, marcas):
    """A marca na forma `metadado` do canal. A leitura por transação já existe nessa forma: `lancamentos_com_canal` junta
    a marca crua ao lado do canal cru, e `lancamentos` preenche as duas (a marca vazia ou que o bloco não conhece vira
    `semMarca`) e agrupa pelas preenchidas, nunca pelas cruas. A cadeia de baixo e a do USUREMOT são as da forma da
    coluna (`_uso_da_marca` dá ao `uso_lido` a transação no grão)."""
    junta = _trocar(
        base["lancamentos_com_canal"], "        match: {transaction_id: transacaoDoCanal}",
        "        match: {transaction_id: transacaoDoCanal}\n"
        "      - query: marca_da_transacao\n"
        "        match: {transaction_id: transacaoDaMarca}")
    junta = _trocar(junta, "  - name: lancamentos_com_canal\n",
                    "  # A marca que o trilho gravou entra junto com o canal, pela mesma chave da transação: a junção a\n"
                    "  # deixa vazia na transação sem documento ou sem a chave, e `lancamentos` a preenche.\n"
                    "  - name: lancamentos_com_canal\n")
    junta = _trocar(junta, "description: Os lançamentos do trimestre por transação, com o valor cru do canal da metadata.",
                    "description: Os lançamentos do trimestre por transação, com o valor cru do canal e da marca.")
    saida["lancamentos_com_canal"] = junta
    lidos = _trocar(base["lancamentos"], "    aggregate:\n", _preenche_a_marca(marcas) + "    aggregate:\n")
    lidos = _trocar(lidos, "groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]",
                    "groupBy: [mes, rotaTransacao, route_id, canalBruto, %s, type, direction]"
                    % ", ".join(coluna for coluna, _, _ in marcas))
    lidos = _trocar(lidos, "  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru:",
                    "  # Preenche a marca de toda linha, como o canal: o valor que o bloco conhece fica, e a marca vazia\n"
                    "  # ou que ele não conhece vira `%s`; o produto 09 com `%s` recusa mais abaixo.\n"
                    "  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru:" % (SEM_MARCA, SEM_MARCA))
    saida["lancamentos"] = lidos
    _uso_da_marca(base, saida, marcas)


def _preenche_a_marca(marcas):
    """Os itens de `compute` que preenchem cada marca a partir da crua: o valor que o bloco conhece fica, e o vazio ou
    o que ele não conhece vira `semMarca`."""
    calculos = ""
    for coluna, _, valores in marcas:
        quando = "".join("            %s: {constant: %s}\n" % (v, v) for v in valores)
        calculos += ("      - as: %s\n        case:\n          column: %sCrua\n          when:\n%s"
                     "          otherwise: {constant: %s}\n" % (coluna, coluna, quando, SEM_MARCA))
    return calculos


def _uso_da_marca(base, saida, marcas):
    """A leitura da marca no USUREMOT, para que ele siga a marca que o bloco dá ao 09. `uso_lido` ganha a transação
    no grão; `uso_com_rota` junta a rota e a marca crua; `uso_marcado` preenche a marca e calcula o produto da rota
    (o mesmo `case` de `uso_por_mes` na referência, que sai de lá). A cadeia do trilho vem depois (`_cadeia_de_uso`)
    e `uso_por_mes` lê o fim dela."""
    comentarios, corpo = _comentarios_e_corpo(base["uso_lido"])
    leitura = "\n".join(corpo)
    leitura = _trocar(leitura, "groupBy: [contaCliente, rotaTransacao, canalBruto, mes]",
                      "groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]")
    if "da mesma transação, por rota e mês." in leitura:
        leitura = _trocar(leitura, "da mesma transação, por rota e mês.", "da mesma transação, por rota, transação e mês.")
    else:
        leitura = _trocar(leitura, "da mesma transação, por\n      rota e mês.",
                          "da mesma transação, por\n      rota, transação e mês.")
    saida["uso_lido"] = (
        "\n".join(comentarios) + "\n"
        "  # Uma linha por transação: `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.\n" + leitura)
    saida["uso_com_rota"] = (
        "  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa a marca vazia\n"
        "  # na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum agrupamento a lê.\n"
        "  - name: uso_com_rota\n"
        "    from: uso_lido\n"
        "    join:\n"
        "      - query: rotas_classificadas\n"
        "        match: {rotaTransacao: entity_id}\n"
        "      - query: marca_da_transacao\n"
        "        match: {transaction_id: transacaoDaMarca}\n")
    produto = re.search(r"      - as: produto\n.*?(?=      - as: canal\n)", base["uso_por_mes"], re.DOTALL).group(0)
    saida["uso_marcado"] = (
        "  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A cadeia de baixo\n"
        "  # lê a marca só nas linhas do produto 09.\n"
        "  - name: uso_marcado\n"
        "    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da rota.\n"
        "    from: uso_com_rota\n"
        "    compute:\n" + _preenche_a_marca(marcas) + produto)


def _cadeia_de_uso(base, saida, cadeia):
    """A cadeia `cadeia` (nomes das composições do 09, em ordem), repetida sobre o USUREMOT com o prefixo `uso_`: a
    mesma leitura da marca, a mesma resposta. A primeira parte de `uso_marcado`, e `uso_por_mes` lê a última e já não
    calcula o produto. Uma perna que o bloco tira do 09 (`fora`) sai do USUREMOT, e uma que ele conta no 09 faz do
    titular debitado um usuário do canal."""
    for nome in cadeia:
        texto = saida[nome].replace("  - name: %s\n" % nome, "  - name: uso_%s\n" % nome)
        texto = texto.replace("    from: partes_por_produto\n", "    from: uso_marcado\n")
        for outro in cadeia:
            texto = texto.replace("    from: %s\n" % outro, "    from: uso_%s\n" % outro)
        saida["uso_" + nome] = (
            "  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui.\n" + texto)
    texto = _trocar(base["uso_por_mes"], "    from: uso_com_rota\n", "    from: uso_%s\n" % cadeia[-1])
    texto = re.sub(r"      - as: produto\n.*?(?=      - as: canal\n)", "", texto, flags=re.DOTALL)
    texto = _trocar(texto, "  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não faz usuário.\n",
                    "  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora` (tarifa, Pix\n"
                    "  # recebido, a devolução que o bloco tira do 09) não faz usuário.\n")
    saida["uso_por_mes"] = texto


def _case_do_09(coluna_saida, coluna_marca):
    """O cálculo de A, escrito uma vez para todo bloco de devolução: `coluna_saida` = `case` em `produto`; `"09"`
    leva a marca preenchida `coluna_marca`; todo outro produto que a coluna pode ter leva `naoPix`; o resto recusa."""
    quando = "".join('            "%s": {constant: naoPix}\n' % p for p in _produtos_antes_da_marca()
                     ).replace('"fora"', "fora")
    return ("      - as: %s\n"
            "        case:\n"
            "          column: produto\n"
            "          when:\n%s"
            "            \"09\": {column: %s}\n"
            "          otherwise: refuse\n" % (coluna_saida, quando, coluna_marca))


_COMENTARIO_DO_09 = (
    "  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a\n"
    "  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o produto que\n"
    "  # não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo calcula `produto` de novo e\n"
    "  # o motor não deixa um cálculo ler a coluna que ele mesmo devolve.\n")


def _cadeia_da_marca(saida, trilho, respostas, comentario_do_trilho):
    """As duas composições de todo bloco de devolução de Pix, entre `partes_por_produto` e `operacoes_por_perna`:
    `<trilho>_do_09` copia a marca só nas linhas do 09 (as outras levam `naoPix`, qualquer que seja a marca) e
    `<trilho>_classificado` troca o produto pelo `case` da marca (`respostas`: lista de marca -> resposta YAML). Uma
    linha do 09 sem marca, ou com marca que o `case` não lista, recusa. Reescreve o `operacoes_por_perna` para ler a
    segunda."""
    saida[trilho + "_do_09"] = (
        _COMENTARIO_DO_09 +
        "  - name: %(t)s_do_09\n"
        "    description: A marca do trilho, lida só nas linhas do produto 09.\n"
        "    from: partes_por_produto\n"
        "    compute:\n" % {"t": trilho}
        + _case_do_09("marcaDo09", MARCA_BRUTA)
        + _copia("produtoDaPerna", "produto", indice=6))
    linhas = "".join("            %s: %s\n" % (marca, resposta) for marca, resposta in respostas)
    saida[trilho + "_classificado"] = (
        comentario_do_trilho +
        "  - name: %(t)s_classificado\n"
        "    description: O produto de cada linha, com a devolução do trilho no valor da opção.\n"
        "    from: %(t)s_do_09\n"
        "    compute:\n"
        "      - as: produto\n"
        "        case:\n"
        "          column: marcaDo09\n"
        "          when:\n"
        "            naoPix: {column: produtoDaPerna}\n%(linhas)s"
        "          otherwise: refuse\n" % {"t": trilho, "linhas": linhas})
    saida["operacoes_por_perna"] = _trocar(_consultas_da_referencia()["operacoes_por_perna"],
                                           "    from: partes_por_produto\n",
                                           "    from: %s_classificado\n" % trilho)


_PARTE_DA_COLUNA = ("Este bloco parte do bloco `canal-coluna` (monte os dois, o canal primeiro): ele troca `lancamentos` "
                    "pela leitura por transação e deixa o canal da coluna como está. Quem usa outra forma de canal faz "
                    "a mesma mudança nas consultas dessa forma.")
_PARTE_DO_METADADO = ("Este bloco parte do bloco `canal-metadado` (monte os dois, o canal primeiro): ele junta a marca à "
                      "leitura por transação que esse bloco já faz e deixa o canal da metadata como está. Quem usa "
                      "outra forma de canal faz a mesma mudança nas consultas dessa forma.")
_PARTE_CURTA_DA_COLUNA = "Este bloco parte do bloco `canal-coluna` (monte os dois, o canal primeiro)."
_PARTE_CURTA_DO_METADADO = "Este bloco parte do bloco `canal-metadado` (monte os dois, o canal primeiro)."


def _canal_da_forma(forma):
    return {"coluna": "canal-coluna", "metadado": "canal-metadado"}[forma]


def _cabecalho_na_forma(cabecalho, forma):
    """O cabeçalho de um bloco de devolução de Pix escrito para a forma da coluna, dito para a forma `forma`: a frase que
    diz de que bloco o dele parte muda, o resto fica."""
    if forma == "coluna":
        return cabecalho
    plano = re.sub(r"\n# ?", " ", cabecalho)
    if _PARTE_DA_COLUNA in plano:
        plano = plano.replace(_PARTE_DA_COLUNA, _PARTE_DO_METADADO)
    else:
        plano = _trocar(plano, _PARTE_CURTA_DA_COLUNA, _PARTE_CURTA_DO_METADADO)
    return plano.rstrip("\n") + "\n"


def _devolucao_pix_btg(valor, forma="coluna"):
    base = consultas_do_texto(_bloco_cru(_canal_da_forma(forma)))
    saida = OrderedDict()
    _marca_por_transacao(base, saida, [(MARCA_BRUTA, "transferType", [
        "CASHOUT", "REFUND_CASHOUT", "CASHIN_CAUTELAR_HOLD", "CASHIN_RELEASE_DEBIT"])], "pix_btg", forma=forma)
    conta = valor == "conta"
    respostas = [("CASHOUT", "{column: produtoDaPerna}"),
                 ("REFUND_CASHOUT", "{column: produtoDaPerna}" if conta else "{constant: fora}"),
                 ("CASHIN_CAUTELAR_HOLD", "{column: produtoDaPerna}" if conta else "{constant: fora}"),
                 ("CASHIN_RELEASE_DEBIT", "{constant: fora}")]
    comentario = (
        "  # Pix BTG, valor `%s`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de dentro do\n"
        "  # mesmo PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a devolução de um Pix\n"
        "  # recebido, e %s; `CASHIN_RELEASE_DEBIT` é a liberação de um Pix bloqueado e fica fora do 09. Marca que\n"
        "  # o bloco não lista, ou linha do 09 sem marca, recusa a geração: um Pix enviado que o trilho não marcou é\n"
        "  # um fato que a instituição precisa ver.\n" % (
            valor, "conta no 09" if conta else "fica fora do 09"))
    _cadeia_da_marca(saida, "pix_btg", respostas, comentario)
    _cadeia_de_uso(base, saida, ["pix_btg_do_09", "pix_btg_classificado"])
    return _texto_do_canal_so_consultas(saida, _cabecalho_na_forma(
        "# Devolução de Pix enviada pela instituição, no trilho Pix BTG, valor `%s`: %s. A marca é\n"
        "# `metadata.transferType` da transação. O bloco lê a marca só nas linhas do produto 09; as outras linhas\n"
        "# passam sem mudança. A devolução se conta no canal da transação (outro canal é mudança do mapeamento); a\n"
        "# opção cobre a devolução voluntária e a do MED. O TED não é Pix: as devoluções dele não entram nesta opção.\n"
        "# Este bloco parte do bloco `canal-coluna` (monte os dois, o canal primeiro): ele troca `lancamentos` pela\n"
        "# leitura por transação e deixa o canal da coluna como está. Quem usa outra forma de canal faz a mesma mudança\n"
        "# nas consultas dessa forma.\n"
        "# Quando usar: com as rotas de fábrica, o trilho grava a devolução e a liberação na rota do Pix enviado, e só\n"
        "# a rota contaria tudo isso como Pix enviado. A instituição que separa as rotas de devolução e de liberação\n"
        "# (`MIDAZ_CASHOUT_REFUND_*` e `MIDAZ_CASHIN_RELEASE_*`) pode classificá-las pela rota e dispensar este bloco.\n"
        "# O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do 09 também deixa o titular debitado\n"
        "# fora dos usuários do canal, e a que ele conta no 09 o faz usuário. Antes do uso, confira o bloco sobre os\n"
        "# lançamentos da instituição: o motor só carrega e planeja o bloco, e nenhum cenário de homologação o executa.\n"
        % (valor, "a devolução conta no 09" if conta else "a devolução fica fora do 09"), forma))


def _corpo_devolucao_pix_btg_fora(pares):
    return _devolucao_pix_btg("fora")


def _corpo_devolucao_pix_btg_conta(pares):
    return _devolucao_pix_btg("conta")


registrar("devolucao-pix-btg-fora", _corpo_devolucao_pix_btg_fora, base="canal-coluna")
registrar("devolucao-pix-btg-conta", _corpo_devolucao_pix_btg_conta, base="canal-coluna")
registrar("devolucao-pix-btg-fora-metadado", lambda pares: _devolucao_pix_btg("fora", "metadado"),
          base="canal-metadado")
registrar("devolucao-pix-btg-conta-metadado", lambda pares: _devolucao_pix_btg("conta", "metadado"),
          base="canal-metadado")


def _comentario_da_documentacao(trilho):
    return (
        "# Atenção: a forma deste bloco vem da documentação do Midaz (o guia do agente), não do código do trilho %s.\n"
        "# Ela precisa ser conferida sobre lançamentos reais antes do uso: o motor carrega e planeja o bloco, e nenhum\n"
        "# cenário de homologação o executa sobre lançamentos. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que\n"
        "# o bloco tira do 09 também deixa o titular debitado fora dos usuários do canal.\n" % trilho)


def _acrescenta_a_ted_jd(saida):
    """O 03 da devolução da TED, sobre a leitura das marcas do Pix JD: `marcaFluxo` já guarda `REFUND` na transação
    com essa marca, e é ela que a cadeia do 03 lê. `produtoDoPix` guarda o produto que a cadeia do 09 devolveu: o
    motor não deixa um cálculo ler a coluna que ele mesmo devolve."""
    saida["pix_ted_jd_do_03"] = (
        "  # A etiqueta da devolução da TED, lida só nas linhas do produto 03, a partir do fluxo que o bloco já leu. A linha\n"
        "  # do 03 de uma transação sem a marca é a TED comum e passa; nenhuma linha recusa aqui.\n"
        "  - name: pix_ted_jd_do_03\n"
        "    description: A etiqueta da devolução da TED, lida só nas linhas do produto 03.\n"
        "    from: pix_jd_classificado\n"
        "    compute:\n"
        "      - as: marcaDo03\n"
        "        case:\n"
        "          column: produto\n"
        "          when:\n"
        "            \"03\": {column: marcaFluxo}\n"
        "          otherwise: {constant: naoTed}\n" + _copia("produtoDoPix", "produto", indice=6))
    saida["pix_ted_jd_classificado"] = (
        "  # Tira a devolução do 03: a linha com `REFUND` leva `fora`, e toda outra linha fica com o produto de antes.\n"
        "  - name: pix_ted_jd_classificado\n"
        "    description: O produto de cada linha, com a devolução da TED fora do 03.\n"
        "    from: pix_ted_jd_do_03\n"
        "    compute:\n"
        "      - as: produto\n"
        "        case:\n"
        "          column: marcaDo03\n"
        "          when:\n"
        "            REFUND: {constant: fora}\n"
        "          otherwise: {column: produtoDoPix}\n")


def _devolucao_pix_jd(forma="coluna", com_ted=False):
    base = consultas_do_texto(_bloco_cru(_canal_da_forma(forma)))
    saida = OrderedDict()
    _marca_por_transacao(base, saida, [
        ("marcaFluxo", "flow", ["CASH_OUT", "P2P", "REFUND", "MED"]), ("marcaDirecao", "direction", ["IN", "OUT"])],
        "pix_jd", forma=forma)
    saida["pix_jd_do_09"] = (
        _COMENTARIO_DO_09 +
        "  - name: pix_jd_do_09\n"
        "    description: As duas marcas do trilho, lidas só nas linhas do produto 09.\n"
        "    from: partes_por_produto\n"
        "    compute:\n" +
        _case_do_09("fluxoDo09", "marcaFluxo") + _case_do_09("direcaoDo09", "marcaDirecao") +
        _copia("produtoDaPerna", "produto", indice=6))
    saida["pix_jd_marca"] = (
        "  # Junta as duas marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são devolução, e a\n"
        "  # direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o bloco não lista recusa.\n"
        "  - name: pix_jd_marca\n"
        "    description: A marca única do Pix JD, a partir do fluxo e da direção.\n"
        "    from: pix_jd_do_09\n"
        "    compute:\n"
        "      - as: marcaJd\n"
        "        case:\n"
        "          column: fluxoDo09\n"
        "          when:\n"
        "            naoPix: {constant: naoPix}\n"
        "            CASH_OUT: {constant: envio}\n"
        "            P2P: {constant: envio}\n"
        "            REFUND: {column: direcaoDo09}\n"
        "            MED: {column: direcaoDo09}\n"
        "          otherwise: refuse\n")
    saida["pix_jd_classificado"] = (
        "  # Pix JD, valor `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P` conta como\n"
        "  # Pix enviado: é a leitura que fazemos da documentação. Devolução com direção `IN` no 09 recusa a geração:\n"
        "  # a documentação a dá como recebida, e uma linha assim no 09 é um fato que a instituição precisa ver.\n"
        "  - name: pix_jd_classificado\n"
        "    description: O produto de cada linha, com a devolução do trilho fora do 09.\n"
        "    from: pix_jd_marca\n"
        "    compute:\n"
        "      - as: produto\n"
        "        case:\n"
        "          column: marcaJd\n"
        "          when:\n"
        "            naoPix: {column: produtoDaPerna}\n"
        "            envio: {column: produtoDaPerna}\n"
        "            OUT: {constant: fora}\n"
        "          otherwise: refuse\n")
    cadeia = ["pix_jd_do_09", "pix_jd_marca", "pix_jd_classificado"]
    if com_ted:
        _acrescenta_a_ted_jd(saida)
        cadeia += ["pix_ted_jd_do_03", "pix_ted_jd_classificado"]
    saida["operacoes_por_perna"] = _trocar(_consultas_da_referencia()["operacoes_por_perna"],
                                           "    from: partes_por_produto\n", "    from: %s\n" % cadeia[-1])
    _cadeia_de_uso(base, saida, cadeia)
    if com_ted:
        return _texto_do_canal_so_consultas(saida, _cabecalho_na_forma(
            "# Devolução de Pix e de TED enviadas pela instituição, no trilho JD (Pix JD e TED JD juntos): a devolução\n"
            "# do Pix fica fora do 09, como no bloco `devolucao-pix-jd`, e a devolução da TED, a transação com\n"
            "# `metadata.flow` igual a `REFUND`, fica fora do 03, como no bloco `devolucao-ted-jd`. As marcas são\n"
            "# `metadata.flow` e `metadata.direction` da transação, lidas uma vez: o produto 09 com valor que o bloco não\n"
            "# lista recusa, e a transação do 03 sem a marca conta no 03 como antes e não recusa. A cadeia do 03 vem\n"
            "# depois da do 09 e lê o produto que ela devolve. Este bloco parte do bloco `canal-coluna` (monte os\n"
            "# dois, o canal primeiro). Ele troca `lancamentos`, `operacoes_por_perna` e a cadeia do USUREMOT: não se\n"
            "# monta junto com outro bloco de devolução. A perna de tarifa da devolução fica como está.\n", forma) +
            _comentario_da_documentacao("Pix JD e TED JD"))
    return _texto_do_canal_so_consultas(saida, _cabecalho_na_forma(
        "# Devolução de Pix enviada pela instituição, no trilho Pix JD, valor `fora`: a devolução fica fora do 09.\n"
        "# As marcas são `metadata.flow` e `metadata.direction` da transação. O bloco lê as marcas só nas linhas do\n"
        "# produto 09; as outras linhas passam sem mudança. Uma opção cobre a devolução voluntária e a do MED. O TED\n"
        "# não é Pix: as devoluções dele não entram nesta opção. Este bloco parte do bloco `canal-coluna` (monte os\n"
        "# dois, o canal primeiro): ele troca `lancamentos` pela leitura por transação e deixa o canal da coluna como\n"
        "# está. Quem usa outra forma de canal faz a mesma mudança nas consultas dessa forma. O único valor que o bloco\n"
        "# grava é `fora`.\n", forma) + _comentario_da_documentacao("Pix JD"))


def _devolucao_pix_lerian(forma="coluna"):
    base = consultas_do_texto(_bloco_cru(_canal_da_forma(forma)))
    saida = OrderedDict()
    _marca_por_transacao(base, saida, [("marcaDevolucao", "refund_id", ["devolucao"])], "pix_lerian",
                         so_devolucoes=True, forma=forma)
    saida["pix_lerian_do_09"] = (
        "  # Copia a etiqueta da devolução só nas linhas do produto 09. As outras linhas levam `naoPix`, qualquer que\n"
        "  # seja a etiqueta. Uma linha do 09 de uma transação que não é devolução não tem etiqueta e passa.\n"
        "  - name: pix_lerian_do_09\n"
        "    description: A etiqueta da devolução, lida só nas linhas do produto 09.\n"
        "    from: partes_por_produto\n"
        "    compute:\n" + _case_do_09("marcaDo09", "marcaDevolucao"))
    saida["pix_lerian_classificado"] = (
        "  # Tira da cadeia as linhas do 09 que são devolução. O filtro `nin` mantém a linha sem valor: as linhas\n"
        "  # `naoPix` e o Pix enviado comum ficam, e só a devolução sai.\n"
        "  - name: pix_lerian_classificado\n"
        "    description: As linhas sem a devolução do trilho no 09.\n"
        "    from: pix_lerian_do_09\n"
        "    filters:\n"
        "      - {field: marcaDo09, operator: nin, values: [devolucao]}\n")
    saida["operacoes_por_perna"] = _trocar(_consultas_da_referencia()["operacoes_por_perna"],
                                           "    from: partes_por_produto\n", "    from: pix_lerian_classificado\n")
    _cadeia_de_uso(base, saida, ["pix_lerian_do_09", "pix_lerian_classificado"])
    return _texto_do_canal_so_consultas(saida, _cabecalho_na_forma(
        "# Devolução de Pix enviada pela instituição, no trilho Pix Lerian, valor `fora`: a devolução fica fora do 09.\n"
        "# A marca é `metadata.refund_id` da transação: o trilho a grava nas duas devoluções, a recebida e a enviada, e\n"
        "# a documentação não traz chave que as separe. Por isso este bloco tira do 09 toda transação com `refund_id`.\n"
        "# Uma instituição que recebe devolução no 09 do Pix Lerian precisa de outra chave. O bloco lê a marca só nas\n"
        "# linhas do produto 09; as outras linhas passam sem mudança. Este bloco parte do bloco `canal-coluna` (monte\n"
        "# os dois, o canal primeiro). O TED não é Pix: as devoluções dele não entram nesta opção. A leitura da marca\n"
        "# guarda só as transações com `refund_id` e dá a elas a etiqueta `devolucao`: um `case` não testa presença.\n",
        forma) + _comentario_da_documentacao("Pix Lerian"))


registrar("devolucao-pix-jd", lambda pares: _devolucao_pix_jd(), base="canal-coluna")
registrar("devolucao-pix-lerian", lambda pares: _devolucao_pix_lerian(), base="canal-coluna")
registrar("devolucao-pix-jd-metadado", lambda pares: _devolucao_pix_jd("metadado"), base="canal-metadado")
registrar("devolucao-pix-ted-jd", lambda pares: _devolucao_pix_jd(com_ted=True), base="canal-coluna")
registrar("devolucao-pix-ted-jd-metadado", lambda pares: _devolucao_pix_jd("metadado", com_ted=True),
          base="canal-metadado")
registrar("devolucao-pix-lerian-metadado", lambda pares: _devolucao_pix_lerian("metadado"), base="canal-metadado")


def _devolucao_ted_jd(forma="coluna"):
    """A devolução da TED do TED JD fora do 03. Mesma montagem do Pix Lerian: a leitura da marca guarda só as
    transações com `metadata.flow` igual a `REFUND` e dá a elas a etiqueta `devolucao`; a transação sem documento de
    metadata, ou sem a chave, não tem linha na leitura, a junção deixa a etiqueta vazia e o `case` a preenche com
    `semMarca`. Nada recusa: o produto 03 sem etiqueta é a TED comum e passa. Só a etiqueta `devolucao` leva o produto
    03 a `fora`, e a tarifa da transação não muda (D11: a perna de tarifa tem a regra dela)."""
    base = consultas_do_texto(_bloco_cru(_canal_da_forma(forma)))
    saida = OrderedDict()
    _marca_por_transacao(base, saida, [("marcaDevolucao", "flow", ["devolucao"])], "ted_jd",
                         so_devolucoes=True, forma=forma, so_valor="REFUND")
    saida["ted_jd_do_03"] = (
        "  # Copia a etiqueta da devolução só nas linhas do produto 03. As outras linhas levam `naoTed`, qualquer que\n"
        "  # seja a etiqueta. A linha do 03 de uma transação sem etiqueta é a TED comum, e a sem documento de metadata\n"
        "  # também: nenhuma recusa. `produtoDaPerna` guarda o produto de antes: a composição de baixo calcula\n"
        "  # `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.\n"
        "  - name: ted_jd_do_03\n"
        "    description: A etiqueta da devolução, lida só nas linhas do produto 03.\n"
        "    from: partes_por_produto\n"
        "    compute:\n"
        "      - as: marcaDo03\n"
        "        case:\n"
        "          column: produto\n"
        "          when:\n"
        "            \"03\": {column: marcaDevolucao}\n"
        "          otherwise: {constant: naoTed}\n" + _copia("produtoDaPerna", "produto", indice=6))
    saida["ted_jd_classificado"] = (
        "  # Tira a devolução do 03: a linha com a etiqueta leva `fora`, e toda outra linha fica com o produto de\n"
        "  # antes. A etiqueta vazia (`semMarca`) e a de uma linha que não é do 03 caem no `otherwise`.\n"
        "  - name: ted_jd_classificado\n"
        "    description: O produto de cada linha, com a devolução da TED fora do 03.\n"
        "    from: ted_jd_do_03\n"
        "    compute:\n"
        "      - as: produto\n"
        "        case:\n"
        "          column: marcaDo03\n"
        "          when:\n"
        "            devolucao: {constant: fora}\n"
        "          otherwise: {column: produtoDaPerna}\n")
    saida["operacoes_por_perna"] = _trocar(_consultas_da_referencia()["operacoes_por_perna"],
                                           "    from: partes_por_produto\n", "    from: ted_jd_classificado\n")
    _cadeia_de_uso(base, saida, ["ted_jd_do_03", "ted_jd_classificado"])
    for nome in saida:
        for antigo, novo in (("linhas do produto 09", "linhas do produto 03"), ("só nas linhas do 09", "só nas linhas do 03"),
                             ("ted_jd_do_09", "ted_jd_do_03"), ("como o 09 a lê", "como o 03 a lê"),
                             ("tira do 09)", "tira do 03)")):
            saida[nome] = saida[nome].replace(antigo, novo)
    return _texto_do_canal_so_consultas(saida, _cabecalho_na_forma(
        "# Devolução de TED enviada pela instituição, no trilho TED JD: a devolução fica fora do 03. A marca é\n"
        "# `metadata.flow` da transação, e o valor que o bloco lê é `REFUND`, o do chargeback de uma TED recebida e o\n"
        "# do reembolso de uma TED enviada que volta (leitura nossa, do código do trilho). A leitura guarda só as\n"
        "# transações com `flow` igual a `REFUND`: a transação sem documento de metadata, ou sem a chave, não tem\n"
        "# etiqueta, conta no 03 como antes e não recusa a geração. O bloco lê a etiqueta só nas linhas do produto 03; as\n"
        "# outras linhas passam sem mudança, e a perna de tarifa da devolução fica como está. Este bloco parte do bloco\n"
        "# `canal-coluna` (monte os dois, o canal primeiro). Ele troca `operacoes_por_perna`, como os blocos de\n"
        "# devolução de Pix: não se monta junto com um deles.\n", forma))


registrar("devolucao-ted-jd", lambda pares: _devolucao_ted_jd(), base="canal-coluna")
registrar("devolucao-ted-jd-metadado", lambda pares: _devolucao_ted_jd("metadado"), base="canal-metadado")


# ---------------------------------------------------------------- devolução de Pix pela reversão do Midaz (forma (3))

# Ids de rota de TRANSAÇÃO do Pix recebido (UUIDs inventados: a instituição escreve os das rotas dela).
ROTAS_DE_PIX_RECEBIDO_DE_EXEMPLO = ["00000000-0000-4000-8000-00000000c001", "00000000-0000-4000-8000-00000000c002"]


# O canal da devolução por reversão não sai da transação: o Midaz copia o `sub_type` do Pix recebido para a reversão. A
# instituição declara o código no bloco. O valor de fábrica fica fora do domínio do campo `canal` do contrato: a
# geração o recusa ao ler uma reversão, e só então. O `case` de um `compute` responde coluna, `negate` ou constante, e
# não leva `pendingReason` (ele é do campo manual e do conjunto): a lista de lacunas não mostra o valor, e
# `a_declarar` o mostra.
CANAL_A_DECLARAR = "ESCREVA-O-CANAL"


def _canal_declarado(coluna):
    """O item de `compute` que dá a toda linha o canal declarado (o `case` de uma entrada só devolve a constante)."""
    e = " " * 6
    return ("%s- as: canal\n%s  case: {column: %s, when: {\"-\": {constant: %s}}, otherwise: {constant: %s}}\n"
            % (e, e, coluna, CANAL_A_DECLARAR, CANAL_A_DECLARAR))


_ANTIJUNCAO = ("      - table: transaction                                  # anti-junção: esta transação foi desfeita?\n"
               "        match: {transaction_id: parent_transaction_id}\n"
               "        columns: {estornadaPor: parent_transaction_id}      # nunca {estornadaPor: id}: 38 s contra 6 s\n")
_ANTIJUNCAO_DO_USO = ("      - table: transaction                                  # anti-junção: esta transação foi desfeita?\n"
                      "        match: {transaction_id: parent_transaction_id}\n"
                      "        columns: {estornadaPor: parent_transaction_id}\n")


def _devolucao_pix_revert_conta(pares, rotas):
    """A forma (3), valor `conta`: a devolução de um Pix recebido é uma reversão do Midaz (`estornaDe` preenchido).
    A referência já deixa a reversão e a transação desfeita fora (é o valor `fora`); esta cadeia lê as reversões das
    rotas de transação do Pix recebido e as soma ao 09 pela abertura de um `running` (a única união do motor: ele não
    une linhas de duas consultas). A leitura parte do texto de `lancamentos` da referência e muda só o que é dela.
    O valor é o da perna de crédito cuja rota de operação tem o papel `principal` (a reversão inverte toda perna do
    Pix recebido, a de tarifa inclusive). O canal é declarado, e o titular debitado pela reversão é usuário do canal.
    Uma reversão não é desfeita por outra: a leitura não leva a anti-junção."""
    c = _consultas_da_referencia()
    base = consultas_do_texto(_bloco_cru("canal-coluna", pares))
    saida = OrderedDict()
    filtro_das_rotas = ("      - {field: estornaDe, operator: notNull}\n"
                        "      - {field: rotaTransacao, operator: in, values: [%s]}\n" % ", ".join(rotas))
    _, corpo = _comentarios_e_corpo(c["lancamentos"])
    leitura = _renomear("\n".join(corpo), "lancamentos", "devolucoes_pix_revertidas")
    leitura = _trocar(leitura, "description: Os lançamentos do trimestre, somados por rota.",
                      "description: As pernas de crédito das reversões do Midaz das transações de Pix recebido, por mês e rota.")
    leitura = _trocar(leitura, _ANTIJUNCAO, "")
    leitura = _trocar(leitura, "      - {field: estornaDe, operator: isNull}\n", filtro_das_rotas +
                      "      - {field: direction, operator: eq, values: [credit]}\n")
    leitura = _trocar(leitura, "      - {field: estornadaPor, operator: isNull}\n", "")
    leitura = _trocar(leitura, "    aggregate:\n"
                               "      groupBy: [mes, rotaTransacao, route_id, type, direction]\n"
                               "      measures:\n"
                               "        - {as: transacoes, fn: countDistinct, of: transaction_id}\n"
                               "        - {as: linhas, fn: count, of: id}\n"
                               "        - {as: valor, fn: sum, of: amount}",
                      "    aggregate:\n"
                      "      groupBy: [mes, route_id]\n"
                      "      measures:\n"
                      "        - {as: transacoes, fn: countDistinct, of: transaction_id}\n"
                      "        - {as: valor, fn: sum, of: amount}")
    saida["pernas_classificadas"] = _trocar(
        c["pernas_classificadas"], "{query: lancamentos_de_tarifa, column: route_id}]",
        "{query: lancamentos_de_tarifa, column: route_id}, {query: devolucoes_pix_revertidas, column: route_id}]")
    saida["devolucoes_pix_revertidas"] = (
        "  # A devolução de Pix pela reversão do Midaz. Troque os ids de `rotaTransacao` pelos das rotas de TRANSAÇÃO\n"
        "  # do Pix recebido da instituição (a coluna que a junção da transação traz, nunca o `route_id` da operação).\n"
        "  # O filtro supõe que a reversão leva a rota da transação que ela desfaz. Lê as pernas de crédito de cada\n"
        "  # reversão por rota de operação: a reversão inverte toda perna do Pix recebido, a de tarifa inclusive, e a\n"
        "  # consulta de baixo fica só com a perna `principal`. Sem a anti-junção: uma reversão não é desfeita por\n"
        "  # outra. O canal não se lê aqui: o `sub_type` da reversão é o do Pix recebido.\n" + leitura)
    saida["devolucoes_pix_com_papel"] = (
        "  # Junta o papel da rota de operação de cada perna. Uma rota sem a chave `cadoc6209Papel` recusa em\n"
        "  # `papel_da_perna`, como em toda perna do trimestre.\n"
        "  - name: devolucoes_pix_com_papel\n"
        "    description: As pernas de crédito das reversões lidas, com o papel da rota de operação.\n"
        "    from: devolucoes_pix_revertidas\n"
        "    join:\n"
        "      - query: papel_da_perna\n"
        "        match: {route_id: rotaOperacao}\n")
    quando = "".join("            %s: {constant: %s}\n" % (papel, produto) for papel, produto in (
        ("principal", '"09"'), ("retencao", "fora"), ("tarifa", "fora"), ("fora", "fora")))
    saida["devolucoes_pix_por_mes"] = (
        "  # Só a perna `principal` conta no 09: a de retenção, a de tarifa e a de papel `fora` saem no filtro. O canal é\n"
        "  # o que a instituição declara: troque `%(c)s` pelo código do canal (01 a 08, 99), nos dois lugares em que ele\n"
        "  # aparece neste bloco. A lista de lacunas não o mostra. Enquanto o valor é `%(c)s`, a geração recusa\n"
        "  # só no trimestre que tem uma reversão, porque ele não é um código do canal; sem reversão ela gera com o\n"
        "  # valor de fábrica. O total corrente abre com o 08 do trimestre (a abertura é a única união do motor), e o\n"
        "  # mês fica por último no `groupBy`.\n"
        "  - name: devolucoes_pix_por_mes\n"
        "    description: As reversões por mês, só da perna principal, com o 08 do trimestre na abertura.\n"
        "    from: devolucoes_pix_com_papel\n"
        "    compute:\n"
        "      - as: produto\n"
        "        case:\n"
        "          column: papel\n"
        "          when:\n%(q)s"
        "          otherwise: refuse\n"
        "%(k)s"
        "    filters:\n"
        "      - {field: produto, operator: nin, values: [fora]}\n"
        "    aggregate:\n"
        "      groupBy: [canal, produto, mes]\n"
        "      measures:\n"
        "        - {as: quantidadeDoMes, fn: sum, of: transacoes}\n"
        "        - {as: valorDoMes, fn: sum, of: valor}\n"
        "      running:\n"
        "        - {as: quantidadeAcumulada, of: quantidadeDoMes, along: mes, span: {parameter: dataBase, of: semester}, "
        "opening: {query: liberacoes_trimestre, match: {canal: canal, produto: produto}, column: quantidade}}\n"
        "        - {as: valorAcumulado, of: valorDoMes, along: mes, span: {parameter: dataBase, of: semester}, "
        "opening: {query: liberacoes_trimestre, match: {canal: canal, produto: produto}, column: valor}}\n"
        % {"c": CANAL_A_DECLARAR, "q": quando, "k": _canal_declarado("papel")})
    saida["aberturas_do_trimestre"] = (
        "  # O 08 e o 09 das reversões do trimestre, numa consulta só: é ela que abre `operacoes_com_liberacoes`.\n"
        "  - name: aberturas_do_trimestre\n"
        "    description: A abertura do total corrente, com o 08 das liberações e o 09 das reversões do trimestre.\n"
        "    from: devolucoes_pix_por_mes\n"
        "    filters:\n"
        "      - {field: mes, operator: eq, values: [{parameter: dataBase}]}\n"
        "    aggregate:\n"
        "      groupBy: [canal, produto]\n"
        "      measures:\n"
        "        - {as: quantidade, fn: sum, of: quantidadeAcumulada}\n"
        "        - {as: valor, fn: sum, of: valorAcumulado}\n")
    texto = base["operacoes_com_liberacoes"]
    if texto.count("opening: {query: liberacoes_trimestre, ") != 2:
        raise ValueError("a referência mudou: esperava duas aberturas de `liberacoes_trimestre`")
    texto = texto.replace("opening: {query: liberacoes_trimestre, ", "opening: {query: aberturas_do_trimestre, ")
    saida["operacoes_com_liberacoes"] = _cabeca(texto, (
        "  # A abertura vem de `aberturas_do_trimestre`: o 08 das liberações e o 09 das reversões do Midaz.\n"))

    # USUREMOT: o titular debitado pela reversão é usuário do canal, como o pagador de um Pix enviado
    _, corpo = _comentarios_e_corpo(c["uso_lido"])
    uso = _renomear("\n".join(corpo), "uso_lido", "uso_revertidas")
    uso = _trocar(uso, "description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por rota e mês.",
                  "description: Os créditos das reversões do trimestre com a conta da perna de origem, por mês.")
    uso = _trocar(uso, _ANTIJUNCAO_DO_USO, "")
    uso = _trocar(uso, "      - {field: estornaDe, operator: isNull}\n", filtro_das_rotas)
    uso = _trocar(uso, "      - {field: estornadaPor, operator: isNull}\n", "")
    uso = _trocar(uso, "groupBy: [contaCliente, rotaTransacao, mes]", "groupBy: [contaCliente, mes]")
    saida["uso_revertidas"] = (
        "  # O titular que a reversão debita (a perna de origem da reversão) é usuário do canal, porque a devolução conta\n"
        "  # no 09. Mesma leitura de `uso_lido`, só das reversões das mesmas rotas, sem a anti-junção e sem o canal da\n"
        "  # transação (é o do Pix recebido).\n" + uso)
    saida["uso_revertidas_por_mes"] = (
        "  # As contas por mês, com o canal declarado e as liberações do trimestre na abertura, como `uso_com_liberacoes`.\n"
        "  - name: uso_revertidas_por_mes\n"
        "    description: As contas debitadas por reversão, por mês, com as liberações do trimestre na abertura.\n"
        "    from: uso_revertidas\n"
        "    compute:\n" + _canal_declarado("contaCliente") +
        "    aggregate:\n"
        "      groupBy: [contaCliente, canal, mes]\n"
        "      measures:\n"
        "        - {as: transacoesNoMes, fn: sum, of: transacoes}\n"
        "      running:\n"
        "        - {as: transacoesAcumuladas, of: transacoesNoMes, along: mes, span: {parameter: dataBase, of: semester}, "
        "opening: {query: uso_de_liberacoes, match: {contaCliente: account_id, canal: canal}, column: transacoes}}\n")
    saida["aberturas_de_uso"] = (
        "  # As contas das reversões e das liberações do trimestre numa consulta só: é ela que abre `uso_com_liberacoes`.\n"
        "  - name: aberturas_de_uso\n"
        "    description: A abertura do uso por conta, com as liberações e as reversões do trimestre.\n"
        "    from: uso_revertidas_por_mes\n"
        "    filters:\n"
        "      - {field: mes, operator: eq, values: [{parameter: dataBase}]}\n"
        "    aggregate:\n"
        "      groupBy: [contaCliente, canal]\n"
        "      measures:\n"
        "        - {as: transacoes, fn: sum, of: transacoesAcumuladas}\n")
    saida["uso_com_liberacoes"] = _trocar(
        base["uso_com_liberacoes"], "opening: {query: uso_de_liberacoes, match: {contaCliente: account_id, canal: canal}",
        "opening: {query: aberturas_de_uso, match: {contaCliente: contaCliente, canal: canal}")
    saida["contas_ativas"] = _contas_ativas_com_reversao(c["contas_ativas"])
    return _texto_do_canal_so_consultas(saida, (
        "# Devolução de Pix enviada pela instituição, valor `conta`, na forma (3): a devolução é uma reversão do Midaz\n"
        "# de um Pix recebido, e conta no 09. O valor `fora` é a própria referência: a reversão e a transação desfeita\n"
        "# saem do 09, e este bloco não é preciso. Este bloco lê as reversões das rotas de transação do Pix recebido (a\n"
        "# lista de ids que a instituição escreve) e as soma ao 09 pela abertura do total corrente. O valor é o da perna\n"
        "# de crédito de papel `principal`: a reversão devolve também a tarifa do Pix recebido, e essa perna fica fora.\n"
        "# O canal da devolução é declarado: a reversão leva o `sub_type` do Pix recebido, e o canal do Pix recebido não\n"
        "# é o da devolução. Troque `%s` pelo código do canal (01 a 08, 99) em `devolucoes_pix_por_mes` e em\n"
        "# `uso_revertidas_por_mes`. A lista de lacunas não mostra o valor, e a geração o recusa só no trimestre que\n"
        "# tem uma reversão. O titular que a reversão debita é usuário do canal. Nenhum trilho de Pix da Lerian\n"
        "# grava a devolução desse jeito: o bloco serve a um trilho que a grava. O TED não é Pix: as devoluções dele não\n"
        "# entram nesta opção. Este bloco parte do bloco `canal-coluna` (monte os dois, o canal primeiro). O motor\n"
        "# carrega e planeja este bloco; nenhum cenário de homologação o executa sobre lançamentos.\n" % CANAL_A_DECLARAR))


def _contas_ativas_com_reversao(texto):
    """O `in` de `contas_ativas` ganha as contas debitadas pelas reversões, na forma em fluxo da referência ou na de
    bloco que o texto de um bloco irmão já leva."""
    fluxo = "{query: uso_lido, column: contaCliente}, "
    if fluxo in texto:
        return _trocar(texto, fluxo, fluxo + "{query: uso_revertidas, column: contaCliente}, ")
    bloco_ = "        - query: uso_lido\n          column: contaCliente\n"
    return _trocar(texto, bloco_, bloco_ + "        - query: uso_revertidas\n          column: contaCliente\n")


registrar("devolucao-pix-revert-conta",
          lambda pares: _devolucao_pix_revert_conta(pares, ROTAS_DE_PIX_RECEBIDO_DE_EXEMPLO), base="canal-coluna",
          ajusta={"contas_ativas": _contas_ativas_com_reversao})


# ---------------------------------------------------------------- canal declarado do 03 de um TED de empréstimo

CODIGO_DECLARADO_DO_03 = "99"


def _canal_do_03(pares, codigo):
    """O canal do 03 da TED que libera empréstimo: o padrão é o canal do contrato; a opção é um canal declarado. O
    `case` do canal da base fica como está, sob outro nome (`canalDoContrato`), e uma composição depois dele responde
    o código declarado só nas linhas do 03 de uma rota `bruto` ou `liquido`. O `case` que lê a chave do empréstimo
    fica atrás de um `case` em `produto`: só o 03 a lê, e todo outro produto leva `naoTed`."""
    base = consultas_do_texto(_bloco_cru("canal-coluna", pares))
    texto = base["operacoes_por_mes"]
    cabeca, aggregate = texto.split("    aggregate:\n", 1)
    saida = OrderedDict()
    leitura = _renomear(cabeca, "operacoes_por_mes", "operacoes_com_canal")
    leitura = _trocar(leitura, "      - as: canal\n", "      - as: canalDoContrato\n")
    quando = "".join('            "%s": {constant: naoTed}\n' % p for p in _produtos_antes_da_marca() + ["09"]
                     ).replace('"fora"', "fora").replace('"03": {constant: naoTed}', '"03": {column: emprestimoDaRota}')
    leitura = _com_calculo(
        leitura,
        "      - as: emprestimoDo03\n"
        "        case:\n"
        "          column: produto\n"
        "          when:\n%s"
        "          otherwise: refuse\n" % quando,
        "    filters:",
        "      # A chave do empréstimo da rota só se lê no produto 03. Todo outro produto leva `naoTed`: o 09 de um\n"
        "      # empréstimo liberado por Pix fica no canal do contrato, e o produto que a lista não traz recusa.\n")
    saida["operacoes_com_canal"] = (
        "  # O canal do contrato, como em `canal-coluna`, e a chave do empréstimo limitada ao produto 03. O filtro de\n"
        "  # produto vem antes do `case` do canal: o `case` só age nas linhas que o filtro mantém.\n" + leitura)
    saida["operacoes_com_canal_do_03"] = (
        "  # O canal declarado do 03 de um TED que libera empréstimo. Troque `%(c)s` pelo código que a instituição\n"
        "  # declara. As linhas do 03 de uma rota `bruto` ou `liquido` levam o código declarado; toda outra linha leva\n"
        "  # o canal do contrato. A chave que o `case` não lista recusa a geração.\n"
        "  - name: operacoes_com_canal_do_03\n"
        "    description: O canal de cada linha, com o código declarado no 03 de um TED que libera empréstimo.\n"
        "    from: operacoes_com_canal\n"
        "    compute:\n"
        "      - as: canal\n"
        "        case:\n"
        "          column: emprestimoDo03\n"
        "          when:\n"
        "            bruto: {constant: \"%(c)s\"}\n"
        "            liquido: {constant: \"%(c)s\"}\n"
        "            fora: {column: canalDoContrato}\n"
        "            naoTed: {column: canalDoContrato}\n"
        "          otherwise: refuse\n" % {"c": codigo})
    saida["operacoes_por_mes"] = (
        "  - name: operacoes_por_mes\n"
        "    from: operacoes_com_canal_do_03\n"
        "    aggregate:\n" + aggregate)
    return _texto_do_canal_so_consultas(saida, (
        "# Canal do 03 da TED que libera empréstimo: o padrão é o canal do contrato, o mesmo do 08; esta opção declara\n"
        "# um canal (por exemplo `%s`) só para o 03 de uma rota de empréstimo `bruto` ou `liquido`. O canal de toda outra\n"
        "# linha segue o contrato, e o 08 também. É a nossa leitura da regra. Este bloco parte do bloco `canal-coluna`\n"
        "# (monte os dois, o canal primeiro): o `case` do canal passa a `canalDoContrato` e o canal final sai da\n"
        "# composição de baixo. Se a instituição grava o canal em `transaction.scheme`, o `case` a escrever em\n"
        "# maiúscula é o de `operacoes_com_canal`: `operacoes_por_mes` não tem `case` aqui, ainda que a instrução do\n"
        "# bloco `canal-coluna` o nomeie.\n"
        "# O motor carrega e planeja este bloco; nenhum cenário de homologação o executa sobre lançamentos.\n"
        % codigo))


registrar("canal-do-03", lambda pares: _canal_do_03(pares, CODIGO_DECLARADO_DO_03), base="canal-coluna")


# ---------------------------------------------------------------- respostas

# Campos que a resposta preenche com valor fixo (`from: constant`), por chave da resposta.
_CAMPOS_RESPONDIDOS = {
    "conferidoEm": ("institution", "conferidoEm"),
    "ispb": ("institution", "ispb"),
    "acessoAtm": ("operacoes", "acessoAtm"),
}
# Conjuntos declarados: texto = emptyReason; lista = linhas (`rows`).
_CONJUNTOS_DECLARADOS = ("operacoesDeclaradas", "intrabancariasDeclaradas", "usuariosDeclarados", "cartoes",
                         "caixasEletronicos", "participantes", "contatos")


def _json(valor):
    return json.dumps(valor, ensure_ascii=False)


def _linhas_do_campo(chave, valor):
    return ["      %s:" % chave, "        from: constant", "        value: %s" % _json(valor)]


def _linhas_do_conjunto(cabeca, resposta):
    if isinstance(resposta, str):
        if not resposta.strip():
            raise ValueError("a resposta de '%s' não tem texto" % cabeca.strip().rstrip(":"))
        return [cabeca, "    emptyReason: %s" % _json(resposta)]
    if isinstance(resposta, list) and resposta:
        return [cabeca, "    rows:"] + ["      - %s" % _json(linha) for linha in resposta]
    raise ValueError("a resposta de '%s' é um texto (emptyReason) ou uma lista de linhas (rows)"
                     % cabeca.strip().rstrip(":"))


def _substituicoes_das_respostas(linhas, achados, respostas):
    """(conjunto, campo) -> linhas novas, para as respostas que não são do canal."""
    if not respostas:
        return {}
    conhecidas = set(_CAMPOS_RESPONDIDOS) | set(_CONJUNTOS_DECLARADOS)
    for chave in respostas:
        if chave not in conhecidas:
            raise ValueError("resposta desconhecida: '%s' (o canal só entra por um bloco de canal)" % chave)
    trocas = {}
    for chave, (conjunto, campo) in _CAMPOS_RESPONDIDOS.items():
        if chave not in respostas:
            continue
        if (conjunto, campo) not in achados:
            raise ValueError("o campo %s.%s não existe na referência" % (conjunto, campo))
        valor = respostas[chave]
        trocas[(conjunto, campo)] = [] if valor is None else _linhas_do_campo(campo, valor)
        if valor is None and chave != "ispb":
            raise ValueError("só 'ispb' pode ser tirado (None)")
    for conjunto in _CONJUNTOS_DECLARADOS:
        if conjunto not in respostas:
            continue
        if (conjunto, None) not in achados:
            raise ValueError("o conjunto %s não existe na referência" % conjunto)
        inicio, _ = achados[(conjunto, None)]
        trocas[(conjunto, None)] = _linhas_do_conjunto(linhas[inicio], respostas[conjunto])
    return trocas


# ---------------------------------------------------------------- montagem

_CHAVE_DO_CONJUNTO = re.compile(r"^    ([A-Za-z_]\w*):")


def _partes_do_texto(texto):
    """(consultas, trocas de conjunto) do texto de um bloco: nome -> linhas, e (conjunto, campo) -> linhas.

    Um conjunto que só traz `fields:` troca campo a campo; um que só traz `also:` acrescenta fontes adicionais ao
    conjunto da referência (a chave é (conjunto, "also")); qualquer outro leva o conjunto inteiro."""
    linhas = texto.split("\n")
    _, segmentos = _segmentos(linhas)
    consultas = OrderedDict((s["nome"], linhas[s["cabeca"]:s["nucleo"]]) for s in segmentos)
    _, achados = _conjuntos(linhas)
    conjuntos = OrderedDict()
    por_campo = set()
    for (conjunto, campo), (inicio, fim) in achados.items():
        if campo is None:
            chaves = set(m.group(1) for m in (_CHAVE_DO_CONJUNTO.match(l) for l in linhas[inicio + 1:fim]) if m)
            if chaves == {"fields"}:
                por_campo.add(conjunto)
            elif chaves == {"also"}:
                conjuntos[(conjunto, "also")] = linhas[inicio + 1:fim]
            else:
                conjuntos[(conjunto, None)] = linhas[inicio:fim]
        elif conjunto in por_campo:
            conjuntos[(conjunto, campo)] = linhas[inicio:fim]
    return consultas, conjuntos


def _acrescentar_also(linhas, inicio, fim, novas, conjunto):
    """As linhas que entram ao fim do conjunto `conjunto` (linhas[inicio:fim]) para ele ganhar as fontes de `novas`
    (`    also:` e os itens). Se o conjunto já tem `also:`, só os itens entram, e `also` tem de ser a última chave."""
    atuais = linhas[inicio:fim]
    if not any(l.rstrip() == "    also:" for l in atuais):
        return list(novas)
    chaves = [m.group(1) for m in (_CHAVE_DO_CONJUNTO.match(l) for l in atuais) if m]
    if chaves[-1] != "also":
        raise ValueError("o conjunto %s tem `also:` e ele não é a última chave: acrescente a fonte à mão" % conjunto)
    return list(novas[1:])


def _recusar_escritas_cruzadas(campos, respondidos):
    """Levanta `ValueError` quando dois escritores mexem no mesmo lugar dos conjuntos e um dos dois sumiria em
    silêncio: o mesmo campo (ou o mesmo conjunto), ou o conjunto inteiro de um e um campo dele do outro. `campos` é o
    que os blocos escrevem (chave -> (linhas, bloco)); `respondidos` é o que as respostas do cliente escrevem (chave
    -> linhas). A fonte `also` conta como parte do conjunto: o conjunto inteiro (o `emptyReason` que o Reporter não
    deixa ao lado de uma fonte adicional) e uma fonte `also` do mesmo conjunto se recusam como o campo solto."""
    escritores = OrderedDict()
    for chave, (_, nome) in campos.items():
        escritores[chave] = "pelo bloco '%s'" % nome
    for chave in respondidos:
        escritor = "pela resposta do cliente"
        if chave in escritores:
            raise ValueError("%s é escrito %s e %s: um dos dois sumiria; tire a resposta ou o bloco"
                             % (_mostrar(chave), escritores[chave], escritor))
        escritores[chave] = escritor
    for (conjunto, campo), escritor in escritores.items():
        if campo is not None:
            continue
        for (outro, parte), do_outro in escritores.items():
            if outro == conjunto and parte is not None:
                raise ValueError("o conjunto '%s' é escrito inteiro %s e o campo '%s' %s: um dos dois "
                                 "sumiria; tire a resposta ou o bloco" % (conjunto, escritor, _mostrar((outro, parte)),
                                                                          do_outro))


def _mostrar(chave):
    return ".".join(p for p in chave if p)


def _emendar(referencia, nomes, textos, respostas):
    """A emenda de texto: a referência com as consultas e os campos dos blocos `nomes` (texto em `textos`) no
    lugar e as respostas escritas."""
    linhas = referencia.split("\n")

    consultas, campos = OrderedDict(), OrderedDict()   # chave -> (linhas, nome do bloco)
    for nome in nomes:
        base = BLOCOS[nome]["base"]
        de_consultas, de_campos = _partes_do_texto(textos[nome])
        for chave_de, origem, rotulo in ((de_consultas, consultas, "a consulta"), (de_campos, campos, "o campo")):
            for chave, texto in chave_de.items():
                if chave in origem and chave in BLOCOS[nome]["ajusta"]:
                    ajustado = BLOCOS[nome]["ajusta"][chave]("\n".join(origem[chave][0]))
                    origem[chave] = (ajustado.split("\n"), nome)
                    continue
                if chave in origem:
                    anterior = origem[chave][1]
                    if base != anterior:
                        mostrar = chave if isinstance(chave, str) else _mostrar(chave)
                        raise ValueError("%s '%s' é escrita pelos blocos '%s' e '%s'; o segundo precisa declarar o "
                                         "primeiro como base e vir depois dele" % (rotulo, mostrar, anterior, nome))
                origem[chave] = (texto, nome)

    # consultas
    secao, segmentos = _segmentos(linhas)
    existentes = set(s["nome"] for s in segmentos)
    retiradas = OrderedDict()
    for nome in nomes:
        for retirada in BLOCOS[nome]["retira"]:
            if retirada not in existentes:
                raise ValueError("a referência mudou: o bloco '%s' retira a consulta '%s', que ela não tem"
                                 % (nome, retirada))
            retiradas[retirada] = nome
    novas = [n for n in consultas if n not in existentes]
    inicio, fim = secao
    saida_consultas = list(linhas[:inicio])
    cursor = inicio
    for seg in segmentos:
        saida_consultas += linhas[cursor:seg["cabeca"]]
        if seg["nome"] in retiradas:
            cursor = seg["fim"]
            continue
        if seg["nome"] in consultas:
            saida_consultas += consultas[seg["nome"]][0]
        else:
            saida_consultas += linhas[seg["cabeca"]:seg["nucleo"]]
        saida_consultas += linhas[seg["nucleo"]:seg["fim"]]
        cursor = seg["fim"]
    saida_consultas += linhas[cursor:fim]
    if novas:
        rabo = 0
        while saida_consultas and _vazia(saida_consultas[-1 - rabo]) and len(saida_consultas) - rabo > inicio:
            rabo += 1
        miolo = saida_consultas[:len(saida_consultas) - rabo]
        for nova in novas:
            miolo += consultas[nova][0]
        saida_consultas = miolo + saida_consultas[len(saida_consultas) - rabo:]
    linhas = saida_consultas + linhas[fim:]

    # conjuntos (as consultas já mudaram o texto: lê as posições de novo)
    _, achados = _conjuntos(linhas)
    trocas = _substituicoes_das_respostas(linhas, achados, respostas)
    _recusar_escritas_cruzadas(campos, trocas)
    acrescimos = []
    for chave, (texto, _) in campos.items():
        if chave[1] == "also":
            if (chave[0], None) not in achados:
                raise ValueError("o conjunto %s não existe na referência" % chave[0])
            inicio, fim = achados[(chave[0], None)]
            acrescimos.append((fim, fim, _acrescentar_also(linhas, inicio, fim, texto, chave[0])))
            continue
        if chave not in achados:
            raise ValueError("o campo %s não existe na referência" % ".".join(p for p in chave if p))
        trocas[chave] = texto
    cortes = list(acrescimos)
    for chave, texto in trocas.items():
        inicio, fim = achados[chave]
        cortes.append((inicio, fim, texto))
    saida = []
    cursor = 0
    for inicio, fim, texto in sorted(cortes, key=lambda c: (c[0], c[1])):
        saida += linhas[cursor:inicio] + texto
        cursor = fim
    saida += linhas[cursor:]
    return "\n".join(saida)


def montar(referencia, blocos, respostas=None):
    """O mapeamento montado: a referência com as consultas e os campos dos blocos no lugar (emenda de texto).

    `blocos` é a lista de nomes, na ordem. `respostas` (dict) preenche as lacunas que não são do canal; `None` não
    responde nada. Um bloco derivado (a cópia do conglomerado) vem depois dos outros e se escreve sobre o texto já
    montado, respostas incluídas. Ver o docstring do módulo para as regras de sobreposição e de `base`."""
    for nome in blocos:
        if nome not in BLOCOS:
            raise KeyError("bloco desconhecido: %s" % nome)
    comuns = [n for n in blocos if not BLOCOS[n]["derivado"]]
    texto = _emendar(referencia, comuns, {n: bloco(n) for n in comuns}, respostas)
    texto = _instrucao_da_montagem(texto, comuns)
    for nome in [n for n in blocos if BLOCOS[n]["derivado"]]:
        corpo = BLOCOS[nome]["funcao"](texto)
        if not corpo.endswith("\n"):
            corpo += "\n"
        texto = _emendar(texto, [nome], {nome: "# bloco %s\n%s" % (nome, corpo)}, None)
    return texto


# ---------------------------------------------------------------- conferências

def a_declarar(texto):
    """Os nomes das consultas de um mapeamento em que o valor de fábrica do canal declarado (`CANAL_A_DECLARAR`) ainda
    está num `compute`: o cliente o troca, e a lista de `lacunas` não o mostra. Ordenados."""
    achados = set()
    for consulta in (yaml.safe_load(texto).get("queries") or []):
        for calculo in consulta.get("compute") or []:
            caso = calculo.get("case") or {}
            respostas = list((caso.get("when") or {}).values()) + [caso.get("otherwise")]
            if any(isinstance(r, dict) and r.get("constant") == CANAL_A_DECLARAR for r in respostas):
                achados.add(consulta["name"])
    return sorted(achados)


def lacunas(texto):
    """Os caminhos das lacunas de um mapeamento: `<conjunto>.<campo>` para campo `from: manual` com
    `pendingReason`, `<conjunto>` para conjunto com `pendingReason`; ordenados."""
    dados = yaml.safe_load(texto)
    achados = []
    for nome, conjunto in (dados.get("datasets") or {}).items():
        if not isinstance(conjunto, dict):
            continue
        if "pendingReason" in conjunto:
            achados.append(nome)
        for campo, definicao in (conjunto.get("fields") or {}).items():
            if isinstance(definicao, dict) and definicao.get("from") == "manual" and "pendingReason" in definicao:
                achados.append("%s.%s" % (nome, campo))
    return sorted(achados)


# O mesmo padrão da conferência de rótulos do plano (FC<n>, D<n>, K3x, C<n>, R<n>, U-<n>, CL.<n>, "risco <n>").
_ROTULO_DO_PLANO = re.compile(
    r"\b(?:FC[0-9]+|D[0-9]+|K[0-9][a-z]?|C[0-9]+[a-z]?|R[0-9](?:\.[0-9])?|U-[0-9]+|CL(?:\.[0-9][a-z]?)?)\b"
    r"|\b(?:risco|pergunta|lane|onda) [0-9]")


def rotulos_do_plano(texto):
    """Os rótulos do plano que o texto traz (o pacote não pode ter nenhum)."""
    return [m.group(0) for m in _ROTULO_DO_PLANO.finditer(texto)]


# ---------------------------------------------------------------- linha de comando

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["lista"]:
        for nome in sorted(BLOCOS):
            print(nome)
        return 0
    if len(argv) == 2 and argv[0] == "bloco":
        try:
            sys.stdout.write(bloco(argv[1]))
        except KeyError:
            sys.stderr.write("bloco desconhecido: %s\n" % argv[1])
            return 2
        return 0
    if len(argv) == 4 and argv[0] == "conglomerado":
        try:
            lider = Path(argv[1]).read_text(encoding="utf-8")
            sys.stdout.write(conglomerado(lider, argv[2], argv[3]))
        except (OSError, ValueError, yaml.YAMLError) as erro:
            sys.stderr.write("%s\n" % erro)
            return 2
        return 0
    sys.stderr.write("uso: bcb6209_blocos.py lista | bloco <nome> | conglomerado <mapeamento-da-lider.yaml> "
                     "<organization_id> <sufixo>\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
