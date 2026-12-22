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
"""
import json
import re
import sys
from collections import OrderedDict

import yaml

# Registro: nome -> {"funcao": gerador do corpo, "base": nome do bloco de que este parte, ou None}.
BLOCOS = OrderedDict()

PARES_DE_EXEMPLO = [("app", "01"), ("internet", "03")]


def registrar(nome, funcao, base=None):
    """Registra o bloco `nome`. `funcao(pares)` devolve o corpo (sem o cabeçalho `# bloco`)."""
    BLOCOS[nome] = {"funcao": funcao, "base": base}


def bloco(nome, pares=None):
    """O texto YAML de um bloco: `# bloco <nome>` e o corpo. `pares` é a lista valor cru -> código do canal."""
    if nome not in BLOCOS:
        raise KeyError("bloco desconhecido: %s" % nome)
    corpo = BLOCOS[nome]["funcao"](PARES_DE_EXEMPLO if pares is None else pares)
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

def _partes_do_bloco(nome):
    """(consultas, trocas de conjunto) de um bloco: nome -> linhas, e (conjunto, campo) -> linhas."""
    texto = bloco(nome)
    linhas = texto.split("\n")
    _, segmentos = _segmentos(linhas)
    consultas = OrderedDict((s["nome"], linhas[s["cabeca"]:s["nucleo"]]) for s in segmentos)
    _, achados = _conjuntos(linhas)
    conjuntos = OrderedDict()
    for (conjunto, campo), (inicio, fim) in achados.items():
        if campo is None:
            tem_campos = any(c == conjunto and f is not None for (c, f) in achados)
            if not tem_campos:
                conjuntos[(conjunto, None)] = linhas[inicio:fim]
        else:
            conjuntos[(conjunto, campo)] = linhas[inicio:fim]
    return consultas, conjuntos


def montar(referencia, blocos, respostas=None):
    """O mapeamento montado: a referência com as consultas e os campos dos blocos no lugar (emenda de texto).

    `blocos` é a lista de nomes, na ordem. `respostas` (dict) preenche as lacunas que não são do canal; `None` não
    responde nada. Ver o docstring do módulo para as regras de sobreposição e de `base`."""
    linhas = referencia.split("\n")

    consultas, campos = OrderedDict(), OrderedDict()   # chave -> (linhas, nome do bloco)
    for k, nome in enumerate(blocos):
        if nome not in BLOCOS:
            raise KeyError("bloco desconhecido: %s" % nome)
        base = BLOCOS[nome]["base"]
        de_consultas, de_campos = _partes_do_bloco(nome)
        for chave_de, origem, rotulo in ((de_consultas, consultas, "a consulta"), (de_campos, campos, "o campo")):
            for chave, texto in chave_de.items():
                if chave in origem:
                    anterior = origem[chave][1]
                    if not (base == anterior and anterior in blocos[:k]):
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
    for chave, (texto, _) in campos.items():
        if chave not in achados:
            raise ValueError("o campo %s não existe na referência" % ".".join(p for p in chave if p))
        trocas[chave] = texto
    conjuntos_inteiros = set(c for (c, f) in trocas if f is None)
    cortes = []
    for chave, texto in trocas.items():
        if chave[1] is not None and chave[0] in conjuntos_inteiros:
            continue
        inicio, fim = achados[chave]
        cortes.append((inicio, fim, texto))
    saida = []
    cursor = 0
    for inicio, fim, texto in sorted(cortes, key=lambda c: c[0]):
        saida += linhas[cursor:inicio] + texto
        cursor = fim
    saida += linhas[cursor:]
    return "\n".join(saida)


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
