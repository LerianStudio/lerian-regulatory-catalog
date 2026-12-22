#!/usr/bin/env python3
"""Gerador dos blocos do `manual.md` do Cadoc 6209 e montador do mapeamento do cliente.

Os blocos que o manual carrega (as três formas do canal, o bloco misto do Lender, a cópia do conglomerado, a
variante de tabela e as cadeias de opção) saem todos daqui, de um gerador só: o manual copia o texto de `bloco(nome)`
byte a byte, e `tools/test_bcb6209_blocos.py` confere que não há deriva entre os dois. O gerador devolve texto; não lê
nada fora do repositório e não escreve nada nele.

Uso na linha de comando (para quem copia um bloco):
    python3 tools/bcb6209_blocos.py lista          os nomes registrados, um por linha
    python3 tools/bcb6209_blocos.py bloco <nome>   o texto do bloco; nome desconhecido sai com 2 e o nome em stderr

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


def registrar(nome, funcao, base=None, canal=False, pares=None, derivado=False):
    """Registra o bloco `nome`. `funcao(pares)` devolve o corpo (sem o cabeçalho `# bloco`). `canal=True` marca o
    bloco que liga o canal à cadeia do TRANSOPA e do USUREMOT. `pares` é o exemplo próprio do bloco (a forma por
    rota escreve ids de rota, não valores da transação). `derivado=True` marca o bloco que se escreve sobre o
    mapeamento já montado (a cópia do conglomerado leva o canal e as respostas da líder): `funcao(texto)` recebe
    o texto montado até ali, e `montar` aplica o bloco depois dos outros, na ordem da lista."""
    BLOCOS[nome] = {"funcao": funcao, "base": base, "canal": canal, "pares": pares, "derivado": derivado}


def bloco(nome, pares=None):
    """O texto YAML de um bloco: `# bloco <nome>` e o corpo. `pares` é a lista valor cru -> código do canal. O
    bloco derivado se escreve sobre a referência do repositório (`pares` não conta para ele)."""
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
    return "# bloco %s\n%s" % (nome, corpo)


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


def _caso(nome, coluna, pares, indice=6):
    """O item de `compute` que leva o valor de `coluna` ao código: `otherwise: refuse`."""
    e = " " * indice
    linhas = ["%s- as: %s" % (e, nome), "%s  case:" % e, "%s    column: %s" % (e, coluna), "%s    when:" % e]
    linhas += ["%s      %s: {constant: %s}" % (e, _json(valor), _json(codigo)) for valor, codigo in pares]
    linhas.append("%s    otherwise: refuse" % e)
    return "\n".join(linhas) + "\n"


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
    for i, linha in enumerate(linhas):
        if linha.startswith("  - name: "):
            return linhas[:i], linhas[i:]
    raise ValueError("consulta sem nome")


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
        "  # `transaction_id` = `entity_id` deixa a leitura dentro do trimestre. Esta forma serve até cerca de um milhão\n"
        "  # de transações no trimestre. Esta consulta só devolve o valor cru; o `case` do código fica depois do filtro\n"
        "  # de produto, nas consultas de baixo, para a tarifa e o Pix recebido gerarem sem canal.\n"
        "  - name: canal_da_transacao\n"
        "    description: O valor cru do canal que a instituição gravou na metadata de cada transação lida.\n"
        "    dataSource: midaz_transaction_mongodb\n"
        "    table: transaction\n"
        "    filters:\n"
        "      - {field: entity_id, operator: in, values: [%s]}\n"
        "    compute:\n%s%s"
        "    select: [metadata.%s]" % (CHAVE_DO_CANAL, entradas, _copia("transacaoDoCanal", "entity_id"),
                                       _copia("canalBruto", "metadata." + CHAVE_DO_CANAL), CHAVE_DO_CANAL))


_JUNTA_O_CANAL = ("    join:\n"
                  "      - query: canal_da_transacao\n"
                  "        match: {transaction_id: transacaoDoCanal}\n")


def _leituras_por_transacao(c, saida, liberacoes_so=False):
    """As três consultas por leitura (a leitura por transação, `canal_da_transacao`, a composição que junta).
    A composição ocupa o nome da leitura de antes, e a cadeia de baixo segue como estava."""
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
            "  # Uma linha por transação: a metadata de cada uma é lida por `canal_da_transacao` e juntada em `lancamentos`.\n"
            + leitura)
        saida["lancamentos"] = (
            "\n".join(comentarios) + "\n"
            "  # Junta o valor cru do canal e volta ao grão de antes. O `case` do código não fica aqui.\n"
            "  - name: lancamentos\n"
            "    description: Os lançamentos do trimestre, somados por rota, com o valor cru do canal da metadata.\n"
            "    from: lancamentos_por_transacao\n" + _JUNTA_O_CANAL +
            "    aggregate:\n"
            "      groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]\n"
            "      measures:\n"
            "        - {as: transacoes, fn: sum, of: transacoes}\n"
            "        - {as: linhas, fn: sum, of: linhas}\n"
            "        - {as: valor, fn: sum, of: valor}")
    # liberacoes: a leitura já traz `transaction_id`; a composição só junta (cada perna segue uma linha)
    leitura = _renomear(c["liberacoes_lidas"], "liberacoes_lidas", "liberacoes_por_transacao")
    saida["liberacoes_por_transacao"] = leitura
    saida["liberacoes_lidas"] = (
        "  # Junta o valor cru do canal da metadata à perna da liberação. O `case` do código fica em `liberacoes_trimestre`.\n"
        "  - name: liberacoes_lidas\n"
        "    description: As pernas de crédito das transações de empréstimo do trimestre, com o valor cru do canal.\n"
        "    from: liberacoes_por_transacao\n" + _JUNTA_O_CANAL.rstrip("\n"))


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


def _usos_por_transacao(c, saida):
    comentarios, corpo = _comentarios_e_corpo(c["uso_lido"])
    leitura = _renomear("\n".join(corpo), "uso_lido", "uso_por_transacao")
    leitura = _trocar(leitura, "groupBy: [contaCliente, rotaTransacao, mes]",
                      "groupBy: [contaCliente, rotaTransacao, transaction_id, mes]")
    comentarios = [l for l in comentarios if "A referência não lê o canal" not in l]
    saida["uso_por_transacao"] = (
        "  # Uma linha por transação e conta: `canal_da_transacao` lê o canal de cada transação e `uso_lido` o junta.\n"
        + leitura)
    saida["uso_lido"] = (
        "\n".join(comentarios) + "\n"
        "  # O valor cru do canal entra aqui, como em `lancamentos`; o `case` fica em `uso_por_mes`.\n"
        "  - name: uso_lido\n"
        "    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por rota e mês.\n"
        "    from: uso_por_transacao\n" + _JUNTA_O_CANAL +
        "    aggregate:\n"
        "      groupBy: [contaCliente, rotaTransacao, canalBruto, mes]\n"
        "      measures:\n"
        "        - {as: transacoes, fn: sum, of: transacoes}")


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

    saida["operacoes_trimestre"] = _trocar(c["operacoes_trimestre"], "groupBy: [produto]", "groupBy: [canal, produto]")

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
    saida["uso_por_conta"] = _trocar(c["uso_por_conta"], "groupBy: [contaCliente]", "groupBy: [contaCliente, canal]")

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
            "  usuarios:\n    fields:\n      canalRemoto: {from: query, column: canalRemoto}\n")


def _comentario_do_caso(coluna):
    return (
        "      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só nas linhas que\n"
        "      # o filtro de produto mantém. Valor que ele não lista para a geração e a mensagem nomeia esta consulta\n"
        "      # e a coluna `%s`.\n" % coluna)


def _corpo_canal_coluna(pares):
    c = _consultas_da_referencia()
    pares = [tuple(par) for par in pares]
    caso = _caso("canal", "canalBruto", pares)
    saida = OrderedDict()

    # a leitura do valor cru: `sub_type` (minúscula) ou `scheme` (maiúscula) da transação
    ajuda_da_coluna = (
        "  # O valor cru do canal está em `transaction.sub_type` (minúscula). Se a instituição o grava em\n"
        "  # `transaction.scheme` (maiúscula), troque `sub_type` por `scheme` aqui e escreva os valores em maiúscula\n"
        "  # no `case` de `operacoes_por_mes`, de `liberacoes_trimestre`, de `uso_por_mes` e de `uso_de_liberacoes`.\n")
    for nome in ("lancamentos", "liberacoes_lidas", "uso_lido"):
        t = _trocar(c[nome], "columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}",
                    "columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id, "
                    "canalBruto: sub_type}")
        saida[nome] = t
    saida["lancamentos"] = _cabeca(_trocar(
        saida["lancamentos"], "groupBy: [mes, rotaTransacao, route_id, type, direction]",
        "groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]"),
        ajuda_da_coluna + "  # O razão leva só o valor cru, sem `case`: a tarifa e o Pix recebido não têm canal e precisam gerar.\n")
    saida["liberacoes_lidas"] = _trocar(
        saida["liberacoes_lidas"], "select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]",
        "select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao, canalBruto]")
    saida["uso_lido"] = _trocar(
        _trocar(saida["uso_lido"], "groupBy: [contaCliente, rotaTransacao, mes]",
                "groupBy: [contaCliente, rotaTransacao, canalBruto, mes]"),
        "  # A referência não lê o canal: `usuarios.canalRemoto` é lacuna, e o grão da conta é só a conta.\n",
        "  # O valor cru do canal entra aqui, como em `lancamentos`; o `case` fica em `uso_por_mes`.\n")

    # o `case` do canal, depois do filtro de produto: o valor que ele não lista recusa e a mensagem nomeia a
    # consulta e a coluna `canalBruto`
    _cadeia_do_canal(c, saida, caso, _comentario_do_caso("canalBruto"))
    return _texto_do_canal(saida, (
        "# O canal vem da coluna da transação. A instituição escreve, em cada `case` do canal, cada valor cru dela\n"
        "# e o código do canal; a tarifa e o Pix recebido não precisam de canal.\n"))


registrar("canal-coluna", _corpo_canal_coluna, canal=True)


def _corpo_canal_metadado(pares):
    c = _consultas_da_referencia()
    pares = [tuple(par) for par in pares]
    caso = _caso("canal", "canalBruto", pares)
    saida = OrderedDict()
    _leituras_por_transacao(c, saida)
    _usos_por_transacao(c, saida)
    _leituras_que_filtram_pela_leitura(c, saida, _LEITURAS_DEPOIS)
    saida["canal_da_transacao"] = _consulta_de_canal_da_transacao(
        ["lancamentos_por_transacao", "liberacoes_por_transacao", "uso_por_transacao"])
    _cadeia_do_canal(c, saida, caso, _comentario_do_caso("canalBruto"))
    return _texto_do_canal(saida, (
        "# O canal vem da metadata da transação: `metadata.%s`, na coleção `transaction` de\n"
        "# `midaz_transaction_mongodb`. São três consultas no lugar de uma por leitura: a leitura por transação,\n"
        "# `canal_da_transacao` e a composição que as junta. Marque a coleção `transaction` como compartilhada no\n"
        "# escopo da instituição (ela não tem organização). Serve até cerca de um milhão de transações no trimestre.\n"
        % CHAVE_DO_CANAL))


registrar("canal-metadado", _corpo_canal_metadado, canal=True)


def _corpo_canal_rota(pares):
    c = _consultas_da_referencia()
    pares = [tuple(par) for par in pares]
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
    base = consultas_do_texto(bloco("canal-coluna", pares))
    c = _consultas_da_referencia()
    saida = OrderedDict()
    # a leitura das liberações da base (`liberacoes_lidas`) perde o valor cru da coluna: ele vem da metadata
    lida = base["liberacoes_lidas"]
    lida = _trocar(lida, "rotaTransacao: route_id, canalBruto: sub_type}", "rotaTransacao: route_id}")
    lida = _trocar(lida, "amount, rotaTransacao, canalBruto]", "amount, rotaTransacao]")
    c = dict(c, liberacoes_lidas=lida)
    _leituras_por_transacao(c, saida, liberacoes_so=True)
    _leituras_que_filtram_pela_leitura(c, saida, _LEITURAS_DEPOIS[2:])
    saida["canal_da_transacao"] = _consulta_de_canal_da_transacao(["liberacoes_por_transacao"])
    for nome in ("liberacoes_trimestre", "operacoes_com_liberacoes", "uso_de_liberacoes", "uso_com_liberacoes"):
        saida[nome] = base[nome]
    return _texto_do_canal_so_consultas(saida, (
        "# Bloco misto do Lender: `liberacoes` lê o canal da metadata da transação e `lancamentos` e `uso_por_conta`\n"
        "# ficam na forma do cliente (o bloco `canal-coluna`, que este bloco tem por base: monte os dois, a coluna\n"
        "# primeiro). Toda liberação de empréstimo, do Lender ou não, leva `metadata.%s`, que o cliente grava por\n"
        "# PATCH; o Lender ainda não grava canal. Na cadeia do acesso remoto, a liberação leva o canal da metadata e as\n"
        "# outras transações, o da forma do cliente. Um `case` sobre `rotaTransacao` para o Lender só serve a quem\n"
        "# contrata por um canal só. Escreva em `liberacoes_trimestre` e em `uso_de_liberacoes` os valores da metadata.\n"
        % CHAVE_DO_CANAL))


def _texto_do_canal_so_consultas(saida, cabecalho):
    return cabecalho + "queries:\n" + "".join(t_.rstrip("\n") + "\n" for t_ in saida.values())


registrar("canal-lender", _corpo_canal_lender, base="canal-coluna", canal=True)


# ---------------------------------------------------------------- bloco do conglomerado

# O que o escopo da instituição compartilha não tem organização: a leitura da cópia não leva o filtro dele (FC11).
_COMPARTILHADAS = {("midaz_transaction_mongodb", "transactionroute"), ("midaz_transaction_mongodb", "operationroute"),
                   ("midaz_transaction_mongodb", "transaction"), ("midaz_transaction", "partition_archive_unit"),
                   ("midaz_transaction_mongodb", "partition_archive_unit")}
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


def _fecho(consultas, raizes):
    """Os nomes do fecho das consultas `raizes`, na ordem em que `consultas` (nome -> texto) as traz."""
    achados, pilha = set(), list(raizes)
    while pilha:
        nome = pilha.pop()
        if nome in achados:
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


def conglomerado(referencia, organization_id, sufixo):
    """O corpo do bloco `conglomerado`: a cópia, para OUTRA empresa do conglomerado, de toda consulta do fecho de
    `operacoes_trimestre` e de `usuarios_trimestre` do mapeamento `referencia` (o TRANSOPA com a cadeia do 08 e as
    duas guardas dos empréstimos, a guarda dos lançamentos sem rota, o USUREMOT e o CRM), e o `also` dos conjuntos
    `operacoes` e `usuarios` que a liga à líder. `referencia` é o mapeamento da líder já montado (canal e respostas
    incluídos): a cópia segue o canal e as constantes dela. A única entrada da empresa é a `organization_id`.

    Cada consulta ganha o sufixo no nome e em toda referência a outra consulta (`from`, `join`, filtro por consulta,
    abertura de `running`): a cópia só cita consultas da própria empresa, porque a leitura de uma fonte adicional
    não filtra pelos valores de uma leitura da instituição. Toda leitura de tabela que o escopo não compartilha
    ganha `organization_id`; as rotas, o arquivo de partições e a coleção `transaction` do Mongo do Midaz são
    compartilhados e ficam como estão. Nomes de coluna e mapas de `match` não mudam: a cópia junta as guardas
    como a líder. O OPEINTRA das outras empresas não entra por aqui: a instituição o declara."""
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
    fecho = _fecho(consultas, raizes)
    copias = []
    for nome in fecho:
        texto = _com_sufixo(consultas[nome], fecho, sufixo)
        consulta = _consulta_em_yaml(consultas[nome])
        if "table" in consulta and (consulta["dataSource"], consulta["table"]) not in _COMPARTILHADAS:
            texto = _com_filtro_da_organizacao(texto, organization_id)
        copias.append(texto)
    corpo = ["# A cópia das consultas da organização %s, para uma outra empresa do conglomerado. O `also` de\n"
             "# `operacoes` e de `usuarios` liga a cópia à líder; o OPEINTRA das outras empresas se declara em\n"
             "# `intrabancariasDeclaradas`. Cada leitura de tabela traz o filtro `organization_id` da empresa, menos as\n"
             "# tabelas que o escopo da instituição compartilha. Cada empresa a mais leva uma cópia como esta, com\n"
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


# ---------------------------------------------------------------- bloco da variante de tabela

_LEITURAS_DA_TABELA = OrderedDict([
    # conjunto declarado -> (conjunto lido que a variante esvazia, sufixo da tabela, colunas)
    ("operacoesDeclaradas", ("operacoes", "operacoes", ["canal", "produto", "acessoAtm", "quantidade", "valor"])),
    ("intrabancariasDeclaradas", ("intrabancarias", "intrabancarias", ["operacao", "quantidade", "valor"])),
    # `cotitulares` fica de fora: na variante todo cotitular que usou o canal vai em `quantidade` (o teto é 0)
    ("usuariosDeclarados", ("usuarios", "usuarios", ["canalRemoto", "pessoa", "quantidade"])),
])
MOTIVO_DA_VARIANTE = "o trimestre sai da tabela do cliente: os conjuntos declarados trazem o que o razão mostraria"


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


def _emendar(referencia, nomes, textos, respostas):
    """A emenda de texto: a referência com as consultas e os campos dos blocos `nomes` (texto em `textos`) no
    lugar e as respostas escritas."""
    linhas = referencia.split("\n")

    consultas, campos = OrderedDict(), OrderedDict()   # chave -> (linhas, nome do bloco)
    for k, nome in enumerate(nomes):
        base = BLOCOS[nome]["base"]
        de_consultas, de_campos = _partes_do_texto(textos[nome])
        for chave_de, origem, rotulo in ((de_consultas, consultas, "a consulta"), (de_campos, campos, "o campo")):
            for chave, texto in chave_de.items():
                if chave in origem:
                    anterior = origem[chave][1]
                    if not (base == anterior and anterior in nomes[:k]):
                        mostrar = chave if isinstance(chave, str) else ".".join(p for p in chave if p)
                        raise ValueError("%s '%s' é escrita pelos blocos '%s' e '%s'; o segundo precisa declarar o "
                                         "primeiro como base e vir depois dele" % (rotulo, mostrar, anterior, nome))
                origem[chave] = (texto, nome)

    # consultas
    secao, segmentos = _segmentos(linhas)
    existentes = set(s["nome"] for s in segmentos)
    novas = [n for n in consultas if n not in existentes]
    if consultas and secao is None:
        raise ValueError("a referência não tem `queries:`")
    saida_consultas = None
    if secao is not None:
        inicio, fim = secao
        saida_consultas = list(linhas[:inicio])
        cursor = inicio
        for seg in segmentos:
            saida_consultas += linhas[cursor:seg["cabeca"]]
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
    conjuntos_inteiros = set(c for (c, f) in trocas if f is None)
    cortes = list(acrescimos)
    for chave, texto in trocas.items():
        if chave[1] is not None and chave[0] in conjuntos_inteiros:
            continue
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
    for nome in [n for n in blocos if BLOCOS[n]["derivado"]]:
        corpo = BLOCOS[nome]["funcao"](texto)
        if not corpo.endswith("\n"):
            corpo += "\n"
        texto = _emendar(texto, [nome], {nome: "# bloco %s\n%s" % (nome, corpo)}, None)
    return texto


# ---------------------------------------------------------------- conferências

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
    sys.stderr.write("uso: bcb6209_blocos.py lista | bloco <nome>\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
