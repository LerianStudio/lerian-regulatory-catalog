#!/usr/bin/env python3
"""Teste local do gerador de blocos do Cadoc 6209 (`tools/bcb6209_blocos.py`).

Prova, sem o motor: as doze lacunas da referência e os textos delas, as respostas que deixam só as duas
lacunas do canal, a montagem por emenda de texto (o que não muda fica byte a byte), a regra de sobreposição,
a conferência dos blocos do `manual.md` contra o gerador, o auxiliar de rótulos do plano e a linha de comando.

Roda com `python3 tools/test_bcb6209_blocos.py -v`. Não escreve nada no repositório.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import yaml

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import bcb6209_blocos as gerador  # noqa: E402

DOC = ROOT / "br" / "bcb" / "cadoc-6209"
REFERENCIA = DOC / "binding.example.yaml"
MANUAL = DOC / "manual.md"
PRAZO_DO_TRIMESTRE = "até o prazo do trimestre (30/04/2027 no 1T2027)"
CONTRATO = DOC / "contract.yaml"

# As respostas do cliente que não são do canal: o que a implantação escreve de uma vez (síntese, sem pessoa real).
RESPOSTAS = {
    "conferidoEm": "2027-03",
    "ispb": None,
    "operacoesDeclaradas": "a instituição não tem outras operações não financeiras",
    "intrabancariasDeclaradas": "a instituição não tem crédito rotativo",
    "usuariosDeclarados": "a instituição não tem usuário que a base não mostre",
    "cartoes": "a instituição não emite cartão",
    "caixasEletronicos": "a instituição não tem caixa eletrônico",
    "participantes": "a instituição não é de conglomerado",
    "contatos": [
        {"linha": "D", "nome": "Diretor Exemplo", "telefone": "1100000001", "email": "diretor@exemplo.test"},
        {"linha": "T1", "nome": "Tecnico Um", "cargo": "Analista", "telefone": "1100000002", "email": "t1@exemplo.test"},
        {"linha": "T2", "nome": "Tecnico Dois", "cargo": "Analista", "telefone": "1100000003", "email": "t2@exemplo.test"},
        {"linha": "I", "email": "institucional@exemplo.test"},
    ],
}

# Sem bloco de canal o campo `acessoAtm` é uma resposta (um valor para todas as linhas); com um bloco de canal ele sai
# da consulta, linha a linha, e a montagem recusa a resposta dele.
RESPOSTAS_SEM_CANAL = dict(RESPOSTAS, acessoAtm="04")

# A variante com cópia de outra empresa não diz que a instituição não é de conglomerado: a líder e a outra empresa
# entram em `participantes`, e o OPEINTRA da outra empresa, que a cópia não traz, se declara.
RESPOSTAS_DO_CONGLOMERADO = dict(
    RESPOSTAS,
    participantes=[{"nome": "Lider Exemplo", "ispb": "12345678"}, {"nome": "Empresa B Exemplo", "ispb": "00000002"}],
    intrabancariasDeclaradas=[{"operacao": "03", "quantidade": 10, "valor": "1000.00",
                               "origem": "empresa B, organização 33333333-3333-4333-8333-333333333333"}])

# A variante de tabela escreve ela mesma os três conjuntos declarados que lê da tabela do cliente, e esvazia
# `operacoes` inteiro: o `acessoAtm` fica numa coluna de `operacoesDeclaradas`, e a resposta dele não tem onde entrar
# (a montagem recusa a resposta de um campo do conjunto que um bloco escreve inteiro).
RESPOSTAS_DO_CONGLOMERADO_SEM_CANAL = dict(RESPOSTAS_DO_CONGLOMERADO, acessoAtm="04")

RESPOSTAS_SEM_OS_TRES_DECLARADOS = {k: v for k, v in RESPOSTAS.items()
                                    if k not in ("operacoesDeclaradas", "intrabancariasDeclaradas",
                                                 "usuariosDeclarados", "acessoAtm")}

# Uma organização inventada para a cópia (a outra empresa do conglomerado).
ORGANIZACAO_B = "33333333-3333-4333-8333-333333333333"
# O sufixo que a variante de exemplo do conglomerado dá às consultas da cópia.
SUFIXO_DA_COPIA = gerador.SUFIXO_DE_EXEMPLO

# As doze lacunas da referência e o texto de cada uma (a referência é o árbitro dos textos).
LACUNAS_DA_REFERENCIA = {
    "caixasEletronicos": (
        "Escreva os caixas eletrônicos no último dia do trimestre, um código de função por caixa "
        "(`manual.md`, ESTATATM); some as empresas listadas em participantes; ou declare que não há"
    ),
    "cartoes": (
        "Escreva por função e bandeira o estoque de cartões no último dia do trimestre e a quantidade e o valor "
        "das transações do trimestre (`manual.md`, ESTATCRT); some as empresas listadas em participantes; ou "
        "declare que não há"
    ),
    "contatos": "Escreva os quatro contatos: D (diretor), T1 e T2 (técnicos) e I (e-mail institucional)",
    "institution.conferidoEm": "Escreva o trimestre (AAAA-MM) dos dados preenchidos à mão, depois de conferir todos eles",
    "institution.ispb": "Escreva o ISPB da própria instituição autorizada, nunca o do liquidante nem o de outra empresa do grupo "
        "(M p.28). Se ela não tem ISPB, apague este campo: o arquivo leva a raiz do CNPJ",
    "intrabancariasDeclaradas": (
        "Escreva o crédito rotativo (10, cada acréscimo do saldo usado), os cheques intrabancários pagos no guichê "
        "(01) que nenhuma rota de operação 01 lança e o que a base não guarda; os juros (09) só quando o razão não os grava; inclua as operações das "
        "outras instituições listadas em participantes; ou declare que não há"
    ),
    "operacoes.acessoAtm": (
        "Depende do canal: 04 fora do caixa eletrônico; 01, 02 ou 03 no canal 06. Com um bloco de canal, o código "
        "sai da consulta, linha a linha; sem ele, escreva o código do canal fixo. Declare em `operacoesDeclaradas` só "
        "as operações do canal 06 que a base não lê: a que a base lê já sai com o código, e declará-la de novo conta "
        "duas vezes"
    ),
    "operacoes.canal": (
        "O Midaz não guarda o canal. Diga de onde ele sai: a coluna `sub_type` ou `scheme` da transação, a metadata "
        "que a instituição preenche, ou a rota (só se as rotas forem por canal). Valor fixo só para instituição com "
        "um canal só"
    ),
    "operacoesDeclaradas": (
        "Escreva as consultas de saldo e extrato (05), as outras operações não financeiras (07) e o que a base não "
        "guarda; declare o TRANSOPA de outra instituição listada em participantes só se nenhuma fonte adicional o lê; ou declare "
        "que não há"
    ),
    "participantes": (
        "Escreva as instituições autorizadas a funcionar pelo Banco Central que participam do conglomerado, a líder "
        "inclusive (M p.6, nota 2); outra empresa do grupo não entra; fora de conglomerado, declare que não há"
    ),
    "usuarios.canalRemoto": "O Midaz não guarda o canal. Diga de onde ele sai: internet, home, office ou mobile",
    "usuariosDeclarados": (
        "Escreva os usuários que a base não mostra: quem só fez no canal operação que o razão não "
        "grava (consulta de saldo ou extrato, ou operação não financeira, produto 07) ou só recebe "
        "alerta por SMS; o usuário de home banking (PF) e a conta PJ de office banking que a base não "
        "mostra, por exemplo quando o mapeamento não lê esse canal; declare outra instituição "
        "listada em participantes só no que nenhuma fonte adicional lê; os tomadores cuja liberação o razão não "
        "conta como uso do canal e que não fizeram outra transação nele, da lista que a implantação "
        "entrega, entram aqui, salvo se quem aprova adotar a leitura literal (`manual.md`); o canal "
        "08 (API, BaaS, Open Finance) fica fora da leitura da base por leitura nossa, e quem aprova "
        "pode declarar aqui o usuário do BaaS, com `origem` (`manual.md`); em `cotitulares`, escreva "
        "só em chave PF os cotitulares que usaram o canal (por conta usada no canal, os titulares que "
        "movimentaram essa conta no canal, menos um, que o padrão já contou), só de contas que "
        "`usuarios` contou na mesma chave; conta PJ conta uma vez (M p.8, nota 3); o cotitular de "
        "conta PF que só existe aqui (só consulta, SMS, home, outra instituição) vai em `quantidade`, com "
        "`origem`; ou declare que não há"
    ),
}


# Cada variante montada: nome -> blocos, respostas e as lacunas que a montagem deixa. A variante de um cliente
# responde tudo e liga o canal (zero lacunas); uma com resposta e sem bloco de canal deixa as duas do canal.
VARIANTES = {
    "cliente-coluna": {"blocos": ["canal-coluna"], "respostas": RESPOSTAS, "lacunas": []},
    "cliente-metadado": {"blocos": ["canal-metadado"], "respostas": RESPOSTAS, "lacunas": []},
    "cliente-rota": {"blocos": ["canal-rota"], "respostas": RESPOSTAS, "lacunas": []},
    "cliente-lender": {"blocos": ["canal-coluna", "canal-lender"], "respostas": RESPOSTAS, "lacunas": []},
    # a cópia de uma outra empresa: sem bloco de canal, ficam as duas lacunas do canal; com a coluna, nenhuma
    "conglomerado": {"blocos": ["conglomerado"], "respostas": RESPOSTAS_DO_CONGLOMERADO_SEM_CANAL,
                     "lacunas": ["operacoes.canal", "usuarios.canalRemoto"]},
    "conglomerado-coluna": {"blocos": ["canal-coluna", "conglomerado"], "respostas": RESPOSTAS_DO_CONGLOMERADO,
                            "lacunas": []},
    # na forma por metadado a leitura do canal é da coleção compartilhada: a cópia a lê sem organização
    "conglomerado-metadado": {"blocos": ["canal-metadado", "conglomerado"], "respostas": RESPOSTAS_DO_CONGLOMERADO,
                              "lacunas": []},
    # a cópia que o manual imprime para cada forma do canal, emendada na líder com a mesma forma: zero lacunas, e as
    # colunas obrigatórias do canal chegam pelo `also`
    "copia-na-forma-coluna": {"blocos": ["canal-coluna", "conglomerado-canal-coluna"],
                              "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-na-forma-metadado": {"blocos": ["canal-metadado", "conglomerado-canal-metadado"],
                                "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-na-forma-rota": {"blocos": ["canal-rota", "conglomerado-canal-rota"],
                            "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-na-forma-lender": {"blocos": ["canal-coluna", "canal-lender", "conglomerado-canal-lender"],
                              "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    # a variante de tabela esvazia `operacoes`, `intrabancarias` e `usuarios` (sem lacuna) e lê os três conjuntos
    # declarados da tabela do cliente; os outros quatro conjuntos declarados e `institution` seguem as respostas
    # (conferido à mão contra a tabela de conjuntos do FC3: nenhum campo `from: manual` sobra).
    "variante-tabela": {"blocos": ["variante-tabela"], "respostas": RESPOSTAS_SEM_OS_TRES_DECLARADOS, "lacunas": []},
    # as duas cadeias alternativas da mesma titularidade: com o canal e as respostas, zero lacunas; sem as respostas
    # (a forma que a prova no razão monta), ficam as doze da referência
    "mesma-titular-comum": {"blocos": ["canal-coluna", "mesma-titular-comum"], "respostas": RESPOSTAS, "lacunas": []},
    "mesma-por-sentido": {"blocos": ["canal-coluna", "mesma-por-sentido"], "respostas": RESPOSTAS, "lacunas": []},
    "mesma-titular-comum-sem-respostas": {"blocos": ["mesma-titular-comum"], "respostas": None,
                                          "lacunas": sorted(LACUNAS_DA_REFERENCIA)},
    # a devolução de Pix do BTG (a marca `transferType` que o trilho grava): o canal da coluna e o bloco de cada valor
    "pix-btg-fora": {"blocos": ["canal-coluna", "devolucao-pix-btg-fora"], "respostas": RESPOSTAS, "lacunas": []},
    "pix-btg-conta": {"blocos": ["canal-coluna", "devolucao-pix-btg-conta"], "respostas": RESPOSTAS, "lacunas": []},
    # a devolução de Pix do JD e da Lerian (formas que vêm só da documentação do Midaz)
    "pix-jd-fora": {"blocos": ["canal-coluna", "devolucao-pix-jd"], "respostas": RESPOSTAS, "lacunas": []},
    "pix-lerian-fora": {"blocos": ["canal-coluna", "devolucao-pix-lerian"], "respostas": RESPOSTAS, "lacunas": []},
    # os mesmos quatro blocos na forma por metadado do canal (o cliente que grava o canal na metadata da transação)
    "pix-btg-fora-metadado": {"blocos": ["canal-metadado", "devolucao-pix-btg-fora-metadado"], "respostas": RESPOSTAS,
                              "lacunas": []},
    "pix-btg-conta-metadado": {"blocos": ["canal-metadado", "devolucao-pix-btg-conta-metadado"],
                               "respostas": RESPOSTAS, "lacunas": []},
    "pix-jd-fora-metadado": {"blocos": ["canal-metadado", "devolucao-pix-jd-metadado"], "respostas": RESPOSTAS,
                             "lacunas": []},
    "pix-lerian-fora-metadado": {"blocos": ["canal-metadado", "devolucao-pix-lerian-metadado"],
                                 "respostas": RESPOSTAS, "lacunas": []},
    # a devolução de Pix pela reversão do Midaz (forma (3), valor `conta`) e o canal declarado do 03 de um TED de empréstimo
    # o canal da reversão é uma constante, não um campo manual: o motor não a lista como lacuna, e `a_declarar` a lista
    "pix-revert-conta": {"blocos": ["canal-coluna", "devolucao-pix-revert-conta"], "respostas": RESPOSTAS, "lacunas": [],
                         "a_declarar": ["devolucoes_pix_por_mes", "uso_revertidas_por_mes"]},
    # o Lender com a reversão de Pix: o `canal-lender` não reescreve a cadeia do 08 da base, e a reversão a troca sozinha
    "lender-revert-conta": {"blocos": ["canal-coluna", "canal-lender", "devolucao-pix-revert-conta"],
                            "respostas": RESPOSTAS, "lacunas": [],
                            "a_declarar": ["devolucoes_pix_por_mes", "uso_revertidas_por_mes"]},
    # a devolução da TED do TED JD (`flow` = `REFUND`) fora do 03, nas duas formas do canal que as opções de Pix têm
    "ted-jd-fora": {"blocos": ["canal-coluna", "devolucao-ted-jd"], "respostas": RESPOSTAS, "lacunas": []},
    "ted-jd-fora-metadado": {"blocos": ["canal-metadado", "devolucao-ted-jd-metadado"], "respostas": RESPOSTAS,
                             "lacunas": []},
    # o Pix JD e o TED JD juntos: a devolução do Pix fora do 09 e a da TED fora do 03, nas duas formas do canal
    "pix-ted-jd-fora": {"blocos": ["canal-coluna", "devolucao-pix-ted-jd"], "respostas": RESPOSTAS, "lacunas": []},
    "pix-ted-jd-fora-metadado": {"blocos": ["canal-metadado", "devolucao-pix-ted-jd-metadado"],
                                 "respostas": RESPOSTAS, "lacunas": []},
    "canal-do-03-99": {"blocos": ["canal-coluna", "canal-do-03"], "respostas": RESPOSTAS, "lacunas": []},
    # a líder com uma opção do Pix ou o canal do 03, e a cópia de outra empresa montada sobre essa líder: a cópia leva as
    # consultas da opção, com o sufixo (o motor carrega e planeja a líder e a cópia juntas)
    "copia-pix-lerian": {"blocos": ["canal-coluna", "devolucao-pix-lerian", "conglomerado"],
                         "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-pix-jd": {"blocos": ["canal-coluna", "devolucao-pix-jd", "conglomerado"],
                     "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-pix-btg-fora": {"blocos": ["canal-coluna", "devolucao-pix-btg-fora", "conglomerado"],
                           "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-pix-btg-conta": {"blocos": ["canal-coluna", "devolucao-pix-btg-conta", "conglomerado"],
                            "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-pix-revert-conta": {"blocos": ["canal-coluna", "devolucao-pix-revert-conta", "conglomerado"],
                               "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": [],
                               "a_declarar": ["devolucoes_pix_por_mes", "devolucoes_pix_por_mes_b",
                                              "uso_revertidas_por_mes", "uso_revertidas_por_mes_b"]},
    "copia-pix-lerian-metadado": {"blocos": ["canal-metadado", "devolucao-pix-lerian-metadado", "conglomerado"],
                                  "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-pix-jd-metadado": {"blocos": ["canal-metadado", "devolucao-pix-jd-metadado", "conglomerado"],
                              "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-pix-btg-fora-metadado": {"blocos": ["canal-metadado", "devolucao-pix-btg-fora-metadado", "conglomerado"],
                                    "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-pix-btg-conta-metadado": {"blocos": ["canal-metadado", "devolucao-pix-btg-conta-metadado", "conglomerado"],
                                     "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
    "copia-canal-do-03": {"blocos": ["canal-coluna", "canal-do-03", "conglomerado"],
                          "respostas": RESPOSTAS_DO_CONGLOMERADO, "lacunas": []},
}

# As opções da líder que mudam as consultas que a cópia lê (a devolução de Pix e o canal do 03): a cópia só sai certa
# sobre uma líder que as tem.
OPCOES_NA_FORMA_DO_METADADO = ("devolucao-pix-lerian-metadado", "devolucao-pix-jd-metadado",
                               "devolucao-pix-btg-fora-metadado", "devolucao-pix-btg-conta-metadado",
                               "devolucao-ted-jd-metadado", "devolucao-pix-ted-jd-metadado")
OPCOES_QUE_MUDAM_A_COPIA = ("devolucao-pix-lerian", "devolucao-pix-jd", "devolucao-pix-btg-fora",
                            "devolucao-pix-btg-conta", "devolucao-pix-revert-conta", "canal-do-03",
                            "devolucao-ted-jd", "devolucao-pix-ted-jd")


def corrido(texto: str) -> str:
    """O texto com o comentário de várias linhas emendado numa linha só: o gerador quebra o comentário em cem bytes,
    e o teste de uma frase não pode depender de onde a linha quebra."""
    return re.sub(r"\n *# ?", " ", texto)


def ler_referencia() -> str:
    return REFERENCIA.read_text(encoding="utf-8")


def textos_das_lacunas(texto: str) -> dict:
    """Caminho da lacuna -> pendingReason, lido do YAML (independente de `lacunas`)."""
    dados = yaml.safe_load(texto)
    achados = {}
    for nome, conjunto in dados["datasets"].items():
        if "pendingReason" in conjunto:
            achados[nome] = conjunto["pendingReason"]
        for campo, definicao in (conjunto.get("fields") or {}).items():
            if definicao.get("from") == "manual" and "pendingReason" in definicao:
                achados[nome + "." + campo] = definicao["pendingReason"]
    return achados


class BlocoDeTeste:
    """Registra blocos só do teste e os tira no fim."""

    def __init__(self, caso: unittest.TestCase):
        self.nomes = []
        caso.addCleanup(self.limpar)

    def registrar(self, nome, texto, base=None, retira=None):
        gerador.registrar(nome, lambda pares=None, _t=texto: _t, base=base, retira=retira)
        self.nomes.append(nome)

    def limpar(self):
        for nome in self.nomes:
            gerador.BLOCOS.pop(nome, None)


def bloco_de_consulta(ref: str, nome: str, novo_nome: str = None, marca: str = None) -> str:
    """Texto de um bloco de teste: a consulta `nome` da referência, com outro nome e/ou uma marca na descrição."""
    consultas = gerador.consultas_do_texto(ref)
    linhas = consultas[nome].split("\n")
    for i, linha in enumerate(linhas):
        if linha.startswith("  - name: "):
            if novo_nome:
                linhas[i] = "  - name: " + novo_nome
        if marca and linha.startswith("    description: "):
            linhas[i] = linha + " " + marca
            break
    return "queries:\n" + "\n".join(linhas) + "\n"


class Lacunas(unittest.TestCase):
    def test_referencia_tem_as_doze_lacunas(self):
        ref = ler_referencia()
        self.assertEqual(sorted(LACUNAS_DA_REFERENCIA), gerador.lacunas(ref))
        self.assertEqual(12, len(gerador.lacunas(ref)))
        self.assertEqual(LACUNAS_DA_REFERENCIA, textos_das_lacunas(ref))

    def test_respostas_deixam_so_o_canal(self):
        ref = ler_referencia()
        saida = gerador.montar(ref, [], RESPOSTAS_SEM_CANAL)
        self.assertEqual(["operacoes.canal", "usuarios.canalRemoto"], gerador.lacunas(saida))
        dados = yaml.safe_load(saida)
        self.assertEqual("04", dados["datasets"]["operacoes"]["fields"]["acessoAtm"]["value"])
        self.assertEqual("2027-03", dados["datasets"]["institution"]["fields"]["conferidoEm"]["value"])
        self.assertNotIn("ispb", dados["datasets"]["institution"]["fields"])
        self.assertEqual(["D", "T1", "T2", "I"], [l["linha"] for l in dados["datasets"]["contatos"]["rows"]])
        self.assertIn("emptyReason", dados["datasets"]["cartoes"])
        self.assertNotIn("pendingReason", dados["datasets"]["cartoes"])

    def test_respostas_nao_preenchem_o_canal(self):
        ref = ler_referencia()
        for chave in ("canal", "canalRemoto", "inventada"):
            with self.assertRaises(ValueError):
                gerador.montar(ref, [], {chave: "01"})


class Montar(unittest.TestCase):
    def test_montar_preserva_o_texto(self):
        ref = ler_referencia()
        self.assertEqual(ref, gerador.montar(ref, [], None))

        bloco = BlocoDeTeste(self)
        texto = bloco_de_consulta(ref, "tipos_de_conta", marca="(bloco de teste)")
        texto += bloco_de_consulta(ref, "tipos_de_conta", novo_nome="consulta_nova_de_teste")[len("queries:\n"):]
        bloco.registrar("so-de-teste", texto)

        saida = gerador.montar(ref, ["so-de-teste"], None)
        dados = yaml.safe_load(saida)
        original = gerador.consultas_do_texto(ref)
        nova = gerador.consultas_do_texto(saida)

        nomes_ref = list(original)
        self.assertEqual(nomes_ref + ["consulta_nova_de_teste"], list(nova))
        self.assertEqual(nomes_ref + ["consulta_nova_de_teste"], [q["name"] for q in dados["queries"]])
        for nome in nomes_ref:
            if nome == "tipos_de_conta":
                self.assertIn("(bloco de teste)", nova[nome])
                self.assertNotEqual(original[nome], nova[nome])
            else:
                self.assertEqual(original[nome], nova[nome], nome)
        self.assertIn("contas_ativas", nomes_ref)
        # tudo fora dos blocos trocados fica igual: tirando as duas consultas, os textos coincidem
        sem = lambda t, nomes: gerador.consultas_do_texto(t) and [
            l for n, b in gerador.consultas_do_texto(t).items() if n not in nomes for l in b.split("\n")]
        self.assertEqual(sem(ref, ["tipos_de_conta"]),
                         sem(saida, ["tipos_de_conta", "consulta_nova_de_teste"]))
        self.assertEqual(ref.split("\ndatasets:\n")[1], saida.split("\ndatasets:\n")[1])

    def test_montar_com_bloco_so_muda_o_que_o_bloco_escreve(self):
        """A propriedade de emenda com bloco: toda linha fora da consulta trocada, da consulta nova e do campo
        trocado fica byte a byte, na mesma ordem e no mesmo lugar (a de `test_montar_preserva_o_texto` é sem bloco)."""
        ref = ler_referencia()
        bloco = BlocoDeTeste(self)
        texto = bloco_de_consulta(ref, "tipos_de_conta", marca="(bloco de teste)")
        texto += bloco_de_consulta(ref, "tipos_de_conta", novo_nome="consulta_nova_de_teste")[len("queries:\n"):]
        texto += ("datasets:\n  operacoes:\n    fields:\n      canal:\n        from: constant\n"
                  "        value: \"01\"\n")
        bloco.registrar("emenda-de-teste", texto)
        saida = gerador.montar(ref, ["emenda-de-teste"], None)

        linhas, linhas_saida = ref.split("\n"), saida.split("\n")
        _, segmentos = gerador._segmentos(linhas)
        seg = [s for s in segmentos if s["nome"] == "tipos_de_conta"][0]
        _, achados = gerador._conjuntos(linhas)
        ini_c, fim_c = achados[("operacoes", "canal")]
        trocada = gerador.consultas_do_texto(saida)["tipos_de_conta"].split("\n")
        nova = gerador.consultas_do_texto(saida)["consulta_nova_de_teste"].split("\n")
        campo = ["      canal:", "        from: constant", "        value: \"01\""]
        # a referência sem as três partes trocadas, e a saída sem as mesmas três, coincidem linha a linha
        _, seg_saida = gerador._segmentos(linhas_saida)
        s_t = [s for s in seg_saida if s["nome"] == "tipos_de_conta"][0]
        s_n = [s for s in seg_saida if s["nome"] == "consulta_nova_de_teste"][0]
        _, achados_saida = gerador._conjuntos(linhas_saida)
        ini_s, fim_s = achados_saida[("operacoes", "canal")]
        self.assertEqual(campo, linhas_saida[ini_s:fim_s])
        self.assertEqual(trocada, linhas_saida[s_t["cabeca"]:s_t["nucleo"]])
        self.assertEqual(nova, linhas_saida[s_n["cabeca"]:s_n["nucleo"]])
        restante_ref = (linhas[:seg["cabeca"]] + linhas[seg["nucleo"]:ini_c] + linhas[fim_c:])
        # a consulta nova entra no fim de `queries:`, depois da última consulta da referência
        cortes = sorted([(s_t["cabeca"], s_t["nucleo"]), (s_n["cabeca"], s_n["nucleo"]), (ini_s, fim_s)])
        restante_saida, cursor = [], 0
        for ini, fim in cortes:
            restante_saida += linhas_saida[cursor:ini]
            cursor = fim
        restante_saida += linhas_saida[cursor:]
        self.assertEqual(restante_ref, restante_saida)

    def test_montar_guarda_as_linhas_em_branco_depois_da_consulta_trocada(self):
        """Verde desde o início (o código já copia o rabo da consulta): as linhas entre o fim de uma consulta trocada e a
        próxima ficam como na referência, e a consulta trocada leva o texto do próprio bloco, nunca o da referência.
        Uma consulta sem rabo não prova nada: esta tem rabo, e o bloco real `canal-coluna` troca várias."""
        ref = ler_referencia()
        linhas = ref.split("\n")
        _, segmentos = gerador._segmentos(linhas)
        com_rabo = [s for s in segmentos if s["fim"] > s["nucleo"]]
        self.assertTrue(com_rabo, "a referência precisa ter consulta com linhas em branco no fim")
        alvo = com_rabo[0]["nome"]
        bloco = BlocoDeTeste(self)
        bloco.registrar("emenda-com-rabo",
                        bloco_de_consulta(ref, alvo, marca="(bloco de teste)"))
        casos = [("emenda-com-rabo", [alvo]), ("canal-coluna", None)]
        for nome, trocadas in casos:
            saida = gerador.montar(ref, [nome], None)
            do_bloco = gerador.consultas_do_texto(gerador.bloco(nome))
            if trocadas is None:
                trocadas = [n for n in do_bloco if n in gerador.consultas_do_texto(ref)]
            self.assertTrue(trocadas, nome)
            linhas_saida = saida.split("\n")
            _, seg_saida = gerador._segmentos(linhas_saida)
            por_nome = {x["nome"]: x for x in seg_saida}
            for seg in segmentos:
                if seg["nome"] not in trocadas:
                    continue
                novo = por_nome[seg["nome"]]
                self.assertEqual(linhas[seg["nucleo"]:seg["fim"]], linhas_saida[novo["nucleo"]:novo["fim"]],
                                 "%s: as linhas depois de `%s`" % (nome, seg["nome"]))
                self.assertEqual(do_bloco[seg["nome"]].split("\n"),
                                 linhas_saida[novo["cabeca"]:novo["nucleo"]], "%s: `%s`" % (nome, seg["nome"]))

    def test_montar_recusa_sobreposicao(self):
        ref = ler_referencia()
        bloco = BlocoDeTeste(self)
        bloco.registrar("teste-a", bloco_de_consulta(ref, "tipos_de_conta", marca="a"))
        bloco.registrar("teste-b", bloco_de_consulta(ref, "tipos_de_conta", marca="b"))
        with self.assertRaises(ValueError) as erro:
            gerador.montar(ref, ["teste-a", "teste-b"], None)
        mensagem = str(erro.exception)
        for parte in ("tipos_de_conta", "teste-a", "teste-b"):
            self.assertIn(parte, mensagem)

        bloco.registrar("teste-c", bloco_de_consulta(ref, "tipos_de_conta", marca="c"), base="teste-a")
        saida = gerador.montar(ref, ["teste-a", "teste-c"], None)
        # o texto do bloco derivado fica no lugar da consulta, inteiro; o do `teste-a` e o da referência não
        texto = gerador.consultas_do_texto(saida)["tipos_de_conta"]
        da_c = gerador.consultas_do_texto(gerador.bloco("teste-c"))["tipos_de_conta"]
        da_a = gerador.consultas_do_texto(gerador.bloco("teste-a"))["tipos_de_conta"]
        self.assertNotEqual(da_c, da_a)
        self.assertEqual(da_c, texto)
        self.assertNotEqual(da_a, texto)
        self.assertNotEqual(gerador.consultas_do_texto(ref)["tipos_de_conta"], texto)
        with self.assertRaises(ValueError):
            gerador.montar(ref, ["teste-c", "teste-a"], None)
        with self.assertRaises(ValueError):
            gerador.montar(ref, ["teste-b", "teste-c"], None)

    def test_montar_recusa_conjunto_inteiro_e_campo_do_mesmo_conjunto(self):
        """Um bloco que escreve o conjunto inteiro e outro que escreve um campo dele: o campo sumiria sem erro."""
        ref = ler_referencia()
        bloco = BlocoDeTeste(self)
        bloco.registrar("conjunto-inteiro", "datasets:\n  operacoes:\n    emptyReason: \"de teste\"\n")
        bloco.registrar(
            "campo-solto",
            "datasets:\n  operacoes:\n    fields:\n      canal:\n        from: constant\n        value: \"01\"\n")
        for ordem in (["conjunto-inteiro", "campo-solto"], ["campo-solto", "conjunto-inteiro"]):
            with self.assertRaises(ValueError) as erro:
                gerador.montar(ref, ordem, None)
            mensagem = str(erro.exception)
            for parte in ("operacoes", "conjunto-inteiro", "campo-solto"):
                self.assertIn(parte, mensagem, ordem)

    def test_montar_recusa_conjunto_inteiro_com_fonte_also(self):
        """O Reporter recusa o conjunto que tem `emptyReason` e uma fonte `also` (`load-datasets.go`): a montagem
        recusa antes, quando dois blocos escrevem o conjunto inteiro e a fonte, e nomeia o conjunto."""
        ref = ler_referencia()
        bloco = BlocoDeTeste(self)
        bloco.registrar("conjunto-vazio", "datasets:\n  operacoes:\n    emptyReason: \"de teste\"\n")
        bloco.registrar("cartoes-vazios", "datasets:\n  cartoes:\n    emptyReason: \"do bloco\"\n")
        bloco.registrar(
            "fonte-also",
            "datasets:\n  operacoes:\n    also:\n      - from: {query: operacoes_trimestre}\n"
            "        fields: {canal: {from: query, column: canal}}\n")
        for ordem in (["conjunto-vazio", "fonte-also"], ["fonte-also", "conjunto-vazio"]):
            with self.assertRaises(ValueError, msg=str(ordem)) as erro:
                gerador.montar(ref, ordem, None)
            for parte in ("operacoes", "conjunto-vazio"):
                self.assertIn(parte, str(erro.exception), ordem)
        # a fonte `also` sozinha, ou com o campo de outro conjunto, entra
        gerador.montar(ref, ["fonte-also", "cartoes-vazios"], None)

    def test_montar_recusa_bloco_que_sobrepoe_uma_resposta(self):
        """A resposta do cliente e o bloco escrevem o mesmo campo ou conjunto, ou um o conjunto e o outro um campo
        dele: nenhum dos dois pode sumir sem erro (a regra da sobreposição vale também para as respostas)."""
        ref = ler_referencia()
        bloco = BlocoDeTeste(self)
        bloco.registrar(
            "campo-do-atm",
            "datasets:\n  operacoes:\n    fields:\n      acessoAtm:\n        from: constant\n        value: \"05\"\n")
        bloco.registrar("cartoes-do-bloco", "datasets:\n  cartoes:\n    emptyReason: \"do bloco\"\n")
        bloco.registrar("operacoes-inteira", "datasets:\n  operacoes:\n    emptyReason: \"de teste\"\n")
        casos = (("campo-do-atm", {"acessoAtm": "04"}, "acessoAtm"),
                 ("cartoes-do-bloco", {"cartoes": "a instituição não emite cartão"}, "cartoes"),
                 ("operacoes-inteira", {"acessoAtm": "04"}, "operacoes"))
        for nome, respostas, parte in casos:
            with self.subTest(bloco=nome):
                with self.assertRaises(ValueError) as erro:
                    gerador.montar(ref, [nome], respostas)
                self.assertIn(nome, str(erro.exception))
                self.assertIn(parte, str(erro.exception))
                self.assertIn("resposta", str(erro.exception))
        # sem resposta no mesmo lugar, o bloco entra: a recusa é só da sobreposição
        gerador.montar(ref, ["campo-do-atm"], {"cartoes": "a instituição não emite cartão"})

    def test_bloco_desconhecido(self):
        with self.assertRaises(KeyError) as erro:
            gerador.bloco("nao-existe")
        self.assertIn("nao-existe", str(erro.exception))
        with self.assertRaises(KeyError):
            gerador.montar(ler_referencia(), ["nao-existe"], None)

    def test_bloco_tem_o_cabecalho(self):
        bloco = BlocoDeTeste(self)
        bloco.registrar("com-cabecalho", "queries:\n")
        self.assertEqual("# bloco com-cabecalho\nqueries:\n", gerador.bloco("com-cabecalho"))
        self.assertIn("com-cabecalho", gerador.BLOCOS)

    def test_bloco_de_dataset_troca_so_o_campo(self):
        ref = ler_referencia()
        bloco = BlocoDeTeste(self)
        bloco.registrar(
            "campo-de-teste",
            "datasets:\n  operacoes:\n    fields:\n      canal:\n        from: constant\n        value: \"01\"\n")
        saida = gerador.montar(ref, ["campo-de-teste"], None)
        self.assertEqual(sorted(set(LACUNAS_DA_REFERENCIA) - {"operacoes.canal"}), gerador.lacunas(saida))
        dados = yaml.safe_load(saida)
        self.assertEqual("01", dados["datasets"]["operacoes"]["fields"]["canal"]["value"])
        antes = ref.split("\n  operacoes:\n")[0]
        self.assertEqual(antes, saida.split("\n  operacoes:\n")[0])


def leituras_que_mapeiam_o_canal(dados):
    """Os nomes das leituras de tabela (com `table`) cujo `compute` leva `canalBruto`, `canalCru`, a rota ou `metadata.*`
    a uma constante, salvo a etiqueta de presença (uma só constante). O preenchimento do canal cru não conta: ele devolve o próprio valor e só tem a constante
    `semCanal` no `otherwise`, nunca um código."""
    achadas = []
    for q in dados["queries"]:
        if "table" not in q:
            continue
        for c in q.get("compute") or []:
            caso = c.get("case") or {}
            coluna = caso.get("column") or ""
            lida = coluna in ("canalBruto", "canalCru", "rotaTransacao") or coluna.startswith("metadata.")
            codigos = [x for x in (caso.get("when") or {}).values() if isinstance(x, dict) and "constant" in x]
            # a etiqueta de presença da Lerian (`devolucao` em toda resposta) não mapeia nada: todo valor leva a mesma
            # constante, e o `otherwise` é essa constante
            etiqueta = (isinstance(caso.get("otherwise"), dict) and "constant" in caso["otherwise"]
                        and all(x == caso["otherwise"] for x in codigos))
            if lida and codigos and not etiqueta:
                achadas.append(q["name"])
    return achadas


class Variantes(unittest.TestCase):
    def test_canal_coluna(self):
        texto = gerador.bloco("canal-coluna")
        self.assertTrue(texto.startswith("# bloco canal-coluna\n"))
        self.assertIn("canalBruto", texto)
        self.assertNotIn("canalInformado", texto)
        caso = yaml.safe_load(texto)
        por_nome = {q["name"]: q for q in caso["queries"]}
        quando = [c for c in por_nome["operacoes_por_mes"]["compute"] if c["as"] == "canal"][0]["case"]
        self.assertEqual("canalBruto", quando["column"])
        self.assertEqual("refuse", quando["otherwise"])
        self.assertEqual({"constant": "01"}, quando["when"]["app"])
        self.assertEqual({"constant": "03"}, quando["when"]["internet"])
        self.assertTrue(gerador.BLOCOS["canal-coluna"]["canal"])

    def test_canal_remoto(self):
        por_nome = {q["name"]: q for q in yaml.safe_load(gerador.bloco("canal-coluna"))["queries"]}
        remoto = [c for c in por_nome["usuarios_titulares"]["compute"] if c["as"] == "canalRemoto"][0]["case"]
        self.assertEqual("canal", remoto["column"])
        self.assertEqual("refuse", remoto["otherwise"])
        esperado = {c: {"constant": "mobile" if c == "01" else "internet" if c == "03" else "fora"}
                    for c in ["01", "02", "03", "04", "05", "06", "07", "08", "99"]}
        self.assertEqual(esperado, remoto["when"])

    def test_acesso_atm_por_linha_do_canal(self):
        """O acesso ATM se calcula por linha, na consulta que fecha o TRANSOPA: o canal 06 dá o código da instituição
        (uma constante só, que o cliente escreve) e todo outro canal dá 04. Vale para toda montagem com bloco de canal e
        para a cópia da outra empresa; o campo do conjunto lê a coluna da consulta."""
        casos = 0
        for nome, v in VARIANTES.items():
            if not any(gerador.BLOCOS[b]["canal"] for b in v["blocos"]):
                continue
            dados = yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))
            q = {x["name"]: x for x in dados["queries"]}
            fechos = ["operacoes_trimestre"] + [n for n in q if n.startswith("operacoes_trimestre_")]
            for fecho in fechos:
                item = [c for c in q[fecho]["compute"] if c["as"] == "acessoAtm"]
                self.assertEqual(1, len(item), (nome, fecho))
                caso = item[0]["case"]
                self.assertEqual("canal", caso["column"], (nome, fecho))
                self.assertEqual(["06"], list(caso["when"]), (nome, fecho))
                self.assertEqual({"constant": "04"}, caso["otherwise"], (nome, fecho))
                self.assertNotIn(caso["when"]["06"]["constant"], ["01", "02", "03", "04"], (nome, fecho))
                self.assertEqual(["canal", "acessoAtm", "produto"], q[fecho]["aggregate"]["groupBy"], (nome, fecho))
                casos += 1
            campo = dados["datasets"]["operacoes"]["fields"]["acessoAtm"]
            self.assertEqual({"from": "query", "column": "acessoAtm"}, campo, nome)
        self.assertGreaterEqual(casos, 20)

    def test_cenario_do_canal_01_e_do_canal_06_na_mesma_leitura(self):
        """Duas linhas lidas no mesmo trimestre, uma do canal 01 e uma do canal 06, saem com o acesso certo cada uma:
        04 e o código da instituição. Este teste avalia só o `case` do canal e o do acesso, num avaliador local que
        não junta, não agrega nem soma `running`: ele prova a forma dos dois `case`, não a ordem do motor. A prova
        no motor é o livro `canal-atm` do razão (tools/homologation/cadoc6209-ledger), que roda a cadeia inteira."""
        pares = [("app", "01"), ("caixa", "06")]
        antigo = gerador.BLOCOS["canal-coluna"]["pares"]
        gerador.BLOCOS["canal-coluna"]["pares"] = pares
        try:
            dados = yaml.safe_load(gerador.montar(ler_referencia(), ["canal-coluna"], RESPOSTAS))
        finally:
            gerador.BLOCOS["canal-coluna"]["pares"] = antigo
        q = {x["name"]: x for x in dados["queries"]}
        canal = [c for c in q["operacoes_por_mes"]["compute"] if c["as"] == "canal"]
        acesso = [c for c in q["operacoes_trimestre"]["compute"] if c["as"] == "acessoAtm"]
        mapa = {"queries": [{"name": "canal", "compute": canal}, {"name": "acesso", "compute": acesso}]}
        saida, recusas = avaliar(mapa, ["canal", "acesso"], [{"canalBruto": "app"}, {"canalBruto": "caixa"}])
        self.assertEqual([], recusas)
        self.assertEqual(["01", "06"], [linha["canal"] for linha in saida])
        a_escrever = acesso[0]["case"]["when"]["06"]["constant"]
        self.assertEqual(["04", a_escrever], [linha["acessoAtm"] for linha in saida])
        # o valor de fábrica do 06 não é código nenhum: a geração recusa até a instituição escrever o dela
        self.assertNotIn(a_escrever, ["01", "02", "03", "04"])

    def test_resposta_do_acesso_atm_nao_entra_com_bloco_de_canal(self):
        for blocos in (["canal-coluna"], ["canal-metadado"], ["canal-rota"]):
            with self.assertRaises(ValueError) as erro:
                gerador.montar(ler_referencia(), blocos, RESPOSTAS_SEM_CANAL)
            self.assertIn("acessoAtm", str(erro.exception), blocos)

    def test_variantes_tem_as_lacunas_esperadas(self):
        ref = ler_referencia()
        for nome, v in VARIANTES.items():
            self.assertEqual(v["lacunas"], gerador.lacunas(gerador.montar(ref, v["blocos"], v["respostas"])), nome)

    def test_variantes_listam_o_que_o_cliente_ainda_declara(self):
        """O canal da reversão é uma constante que o cliente troca: o motor não tem `pendingReason` para ela, e a lista
        de lacunas não a mostra. `a_declarar` a mostra, por variante."""
        ref = ler_referencia()
        for nome, v in VARIANTES.items():
            self.assertEqual(v.get("a_declarar", []),
                             gerador.a_declarar(gerador.montar(ref, v["blocos"], v["respostas"])), nome)
        self.assertEqual([], gerador.a_declarar(ref))

    def test_variantes_guardam_o_canal(self):
        ref = ler_referencia()
        feitas = 0
        for nome, v in VARIANTES.items():
            if not any(gerador.BLOCOS[b]["canal"] for b in v["blocos"]):
                continue
            feitas += 1
            dados = yaml.safe_load(gerador.montar(ref, v["blocos"], v["respostas"]))
            q = {x["name"]: x for x in dados["queries"]}
            # a cadeia da líder e, havendo cópia, a de cada cópia (os nomes dela levam o sufixo)
            sufixos = [""] + [s for s in ("_b",) if "operacoes_trimestre" + s in q]
            if any(b.startswith("conglomerado") for b in v["blocos"]):
                self.assertEqual(["", "_b"], sufixos, nome)

            def agrupa(n):
                return q[n]["aggregate"]["groupBy"]

            for s in sufixos:
                for n in ("operacoes_por_mes", "liberacoes_trimestre", "operacoes_com_liberacoes",
                          "operacoes_trimestre", "uso_por_mes", "uso_de_liberacoes", "uso_com_liberacoes",
                          "uso_por_conta"):
                    self.assertIn("canal", agrupa(n + s), "%s: %s" % (nome, n + s))
                for n in ("operacoes_por_mes", "operacoes_com_liberacoes", "uso_por_mes", "uso_com_liberacoes"):
                    self.assertEqual("mes", agrupa(n + s)[-1], "%s: %s" % (nome, n + s))
                for n in ("operacoes_com_liberacoes", "uso_com_liberacoes"):
                    for correndo in q[n + s]["aggregate"]["running"]:
                        self.assertEqual("canal", correndo["opening"]["match"]["canal"], "%s: %s" % (nome, n + s))
            # nenhuma leitura de tabela mapeia o canal a código: nem o `case` do canal, nem outro sobre `canalBruto`, a
            # rota ou a metadata (a forma que o FC9 proíbe, como o `case` de `metadata.canal` na leitura do Mongo)
            self.assertEqual([], leituras_que_mapeiam_o_canal(dados), nome)
            for n, consulta in q.items():
                if any(c.get("as") in ("canalRemoto", "canalConjunto") for c in consulta.get("compute") or []):
                    self.assertIn("from", consulta, "%s: %s" % (nome, n))
                    self.assertNotIn("table", consulta, "%s: %s" % (nome, n))
                computa = [c for c in consulta.get("compute") or [] if c.get("as") == "canal"]
                if not computa:
                    continue
                # o `case` que leva ao código fica numa composição, nunca numa leitura de tabela
                self.assertIn("from", consulta, "%s: %s calcula o canal numa leitura de tabela" % (nome, n))
                self.assertNotIn("table", consulta, "%s: %s" % (nome, n))
                if n.startswith(("liberacoes_trimestre", "uso_de_liberacoes")):
                    continue
                respostas = [str(r) for c in computa for r in list((c["case"].get("when") or {}).values())
                             + [c["case"]["otherwise"]]]
                if len(set(respostas)) == 1 and respostas[0].startswith("{'constant'"):
                    # o canal declarado (uma constante só, sem `refuse`) não recusa linha nenhuma: o filtro de
                    # produto não tem o que proteger
                    continue
                cadeia, atual = [consulta], consulta
                while atual.get("from") in q:
                    atual = q[atual["from"]]
                    cadeia.append(atual)
                filtro = {"field": "produto", "operator": "nin", "values": ["fora"]}
                self.assertTrue(any(filtro in (c.get("filters") or []) for c in cadeia), "%s: %s" % (nome, n))
                # numa consulta, o `compute` corre antes do `filters`, mas o motor recusa só a linha que o filtro mantém
        self.assertGreaterEqual(feitas, 1)

    def test_linha_sem_canal_preenche_antes_de_todo_group_by(self):
        """FC9: a tarifa e o Pix recebido não têm canal e precisam gerar. O `sub_type`, o `scheme` e a metadata podem
        faltar, e o motor recusa chave de grupo sem valor (`dataset.groupKey`): todo `groupBy` que leva `canalBruto`
        lê uma consulta que o preencheu antes, com `otherwise: {constant: semCanal}`. O `case` do código, depois do
        filtro de produto, é que recusa `semCanal`, e só na linha de produto."""
        ref = ler_referencia()
        feitas = 0
        for nome, v in VARIANTES.items():
            dados = yaml.safe_load(gerador.montar(ref, v["blocos"], v["respostas"]))
            q = {x["name"]: x for x in dados["queries"]}
            for n, consulta in q.items():
                if "canalBruto" not in ((consulta.get("aggregate") or {}).get("groupBy") or []):
                    continue
                feitas += 1
                preenche, atual = None, consulta
                while atual is not None and preenche is None:
                    if any(c.get("as") == "canalBruto" for c in atual.get("compute") or []):
                        preenche = atual
                    atual = q.get(atual.get("from"))
                self.assertIsNotNone(preenche, "%s: %s agrupa pelo canal cru sem preenchê-lo antes" % (nome, n))
                item = [c for c in preenche["compute"] if c["as"] == "canalBruto"][0]
                self.assertEqual({"constant": "semCanal"}, item["case"]["otherwise"], "%s: %s" % (nome, n))
                mapa = {"queries": [{"name": "preenche", "compute": [item]}]}
                crua = item["case"]["column"]
                saida, recusas = avaliar(mapa, ["preenche"], [{}, {crua: None}, {crua: "valor-que-ninguem-lista"}])
                self.assertEqual([], recusas, "%s: %s" % (nome, n))
                self.assertEqual(["semCanal"] * 3, [x["canalBruto"] for x in saida], "%s: %s" % (nome, n))
                listado = sorted(item["case"]["when"])[0]
                saida, _ = avaliar(mapa, ["preenche"], [{crua: listado}])
                self.assertEqual([listado], [x["canalBruto"] for x in saida], "%s: %s" % (nome, n))
            # o `case` do código, depois do filtro de produto: o produto sem canal recusa, a tarifa não
            for n in ("operacoes_por_mes", "operacoes_com_canal"):
                if n not in q or not any(c.get("as") in ("canal", "canalDoContrato") for c in q[n].get("compute") or []):
                    continue
                item = [c for c in q[n]["compute"] if c.get("as") in ("canal", "canalDoContrato")][0]
                mapa = {"queries": [{"name": "codigo", "compute": [item], "filters": q[n]["filters"]}]}
                _, recusas = avaliar(mapa, ["codigo"], [{"produto": "01", "canalBruto": "semCanal"}])
                self.assertEqual([("codigo", item["as"])], recusas, "%s: %s" % (nome, n))
                saida, recusas = avaliar(mapa, ["codigo"], [{"produto": "fora", "canalBruto": "semCanal"}])
                self.assertEqual(([], []), (saida, recusas), "%s: %s" % (nome, n))
        self.assertGreaterEqual(feitas, 6)

    def test_a_guarda_acha_o_case_de_codigo_na_leitura_do_mongo(self):
        """O defeito que o FC9 proíbe: um `case` de código sobre `metadata.canal` na leitura da coleção `transaction`
        (a leitura do protótipo). A guarda o acha; o texto que o gerador monta não tem nenhum."""
        ref = ler_referencia()
        dados = yaml.safe_load(gerador.montar(ref, ["canal-metadado"], RESPOSTAS))
        self.assertEqual([], leituras_que_mapeiam_o_canal(dados))
        canal = [q for q in dados["queries"] if q["name"] == "canal_da_transacao"][0]
        canal["compute"] = [c for c in canal["compute"] if c["as"] != "canalCru"] + [
            {"as": "canalCru", "case": {"column": "metadata.canal", "when": {"app": {"constant": "01"},
                                                                              "internet": {"constant": "03"}},
                                        "otherwise": "refuse"}}]
        self.assertEqual(["canal_da_transacao"], leituras_que_mapeiam_o_canal(dados))
        dados = yaml.safe_load(gerador.montar(ref, ["canal-coluna"], RESPOSTAS))
        lancamentos = [q for q in dados["queries"] if q["name"] == "lancamentos"][0]
        self.assertEqual([], leituras_que_mapeiam_o_canal(dados), "o preenchimento devolve o próprio valor")
        lancamentos["compute"][0]["case"]["when"]["app"] = {"constant": "01"}
        self.assertEqual(["lancamentos"], leituras_que_mapeiam_o_canal(dados))

    def test_canal_do_03_le_os_valores_dados(self):
        """O bloco que parte do `canal-coluna` leva os valores crus que recebe (`pares`). A reversão não os leva: ela
        não lê o canal da transação (o `sub_type` da reversão é o do Pix recebido), e o canal dela é declarado."""
        pares = [["valor-a", "01"], ["valor-b", "03"]]
        texto = gerador.bloco("canal-do-03", pares)
        self.assertIn("valor-a", texto)
        self.assertNotIn('"app"', texto)
        revert = gerador.bloco("devolucao-pix-revert-conta", pares)
        self.assertNotIn("valor-a", revert)
        for consulta in yaml.safe_load(revert)["queries"]:
            for j in consulta.get("join") or []:
                self.assertNotIn("sub_type", (j.get("columns") or {}).values(), consulta["name"])

    def test_valor_do_canal_que_nao_cabe_em_cem_bytes_recusa_com_erro_claro(self):
        """Um valor cru do canal que passa de cem bytes não se quebra em linha de mapa em fluxo: `bloco` o diz num
        `ValueError` que cita a linha, e não num `AttributeError` de dentro do gerador."""
        for nome in ("canal-coluna", "canal-do-03"):
            with self.assertRaises(ValueError, msg=nome) as erro:
                gerador.bloco(nome, [("x" * 120, "01"), ("internet", "03")])
            self.assertIn("cem bytes", str(erro.exception), nome)
            self.assertIn("x" * 20, str(erro.exception), nome)

    def test_uso_por_conta_diz_o_grao_com_o_canal(self):
        q = {x["name"]: x for x in yaml.safe_load(gerador.montar(ler_referencia(), ["canal-coluna"], RESPOSTAS))["queries"]}
        self.assertIn("canal", q["uso_por_conta"]["aggregate"]["groupBy"])
        self.assertIn("e canal", q["uso_por_conta"]["description"])

    def test_canal_metadado(self):
        texto = gerador.bloco("canal-metadado")
        self.assertTrue(texto.startswith("# bloco canal-metadado\n"))
        self.assertTrue(gerador.BLOCOS["canal-metadado"]["canal"])
        self.assertIsNone(gerador.BLOCOS["canal-metadado"]["base"])
        q = {x["name"]: x for x in yaml.safe_load(texto)["queries"]}
        # por leitura: a leitura por transação, o canal da transação e a composição que junta o valor cru
        # (`canalCru`); a consulta de baixo o preenche em `canalBruto` e, onde a leitura agrupa, agrupa na mesma
        # consulta (o motor calcula antes de agrupar): nenhuma composição só de preenchimento
        for leitura, nome_da_leitura, junta, agrupa in (
                ("lancamentos", "lancamentos_por_transacao", "lancamentos_com_canal", True),
                ("liberacoes_lidas", "liberacoes_por_transacao", "liberacoes_com_canal", False),
                ("uso_lido", "uso_por_transacao", "uso_com_canal", True)):
            por_transacao = q[nome_da_leitura]
            self.assertIn("table", por_transacao)
            self.assertEqual(por_transacao["name"], q[junta]["from"])
            self.assertEqual([{"query": "canal_da_transacao", "match": {"transaction_id": "transacaoDoCanal"}}],
                             q[junta]["join"])
            for n in (junta, leitura):
                self.assertNotIn("table", q[n])
            # a que junta não calcula, e a que calcula não junta
            self.assertNotIn("compute", q[junta])
            self.assertNotIn("join", q[leitura])
            self.assertEqual(junta, q[leitura]["from"])
            self.assertEqual(["canalBruto"], [c["as"] for c in q[leitura]["compute"]])
            self.assertEqual("canalCru", q[leitura]["compute"][0]["case"]["column"])
            self.assertEqual(agrupa, "aggregate" in q[leitura])
            if agrupa:
                self.assertIn("canalBruto", q[leitura]["aggregate"]["groupBy"])
                self.assertNotIn("canalCru", q[leitura]["aggregate"]["groupBy"])
        self.assertEqual([], [n for n in q if n.endswith("_preenchidos") or n.endswith("_preenchido")])
        canal = q["canal_da_transacao"]
        self.assertEqual("midaz_transaction_mongodb", canal["dataSource"])
        self.assertEqual("transaction", canal["table"])
        entradas = canal["filters"][0]["values"]
        # as liberações e os usos são subconjunto das transações de `lancamentos_por_transacao` (os mesmos filtros e
        # mais alguns): uma fonte basta, e a leitura do Mongo não espera por mais duas
        self.assertEqual(["lancamentos_por_transacao"], [v["query"] for v in entradas])
        self.assertEqual({"transaction_id"}, set(v["column"] for v in entradas))
        # a leitura traz o valor cru e nenhum `case` de código: o documento ausente não recusa aqui
        copia = {c["as"]: c["case"] for c in canal["compute"]}
        self.assertEqual(["canalCru", "transacaoDoCanal"], sorted(copia))
        for caso in copia.values():
            self.assertEqual(caso["column"], caso["otherwise"]["column"])
        self.assertEqual("metadata.canal", copia["canalCru"]["column"])
        for n in ("lancamentos_por_transacao", "uso_por_transacao"):
            self.assertIn("transaction_id", q[n]["aggregate"]["groupBy"])
        # o `case` do código fica na composição, depois do filtro de produto
        caso = [c for c in q["operacoes_por_mes"]["compute"] if c["as"] == "canal"][0]["case"]
        self.assertEqual("canalBruto", caso["column"])
        self.assertEqual("refuse", caso["otherwise"])

    def test_canal_rota(self):
        texto = gerador.bloco("canal-rota")
        self.assertTrue(texto.startswith("# bloco canal-rota\n"))
        self.assertTrue(gerador.BLOCOS["canal-rota"]["canal"])
        self.assertIn("rotas por fluxo", corrido(texto))
        self.assertIn("rotas por canal", corrido(texto))
        q = {x["name"]: x for x in yaml.safe_load(texto)["queries"]}
        for n in ("operacoes_por_mes", "liberacoes_trimestre", "uso_por_mes", "uso_de_liberacoes"):
            caso = [c for c in q[n]["compute"] if c["as"] == "canal"][0]["case"]
            self.assertEqual("rotaTransacao", caso["column"], n)
            self.assertEqual("refuse", caso["otherwise"], n)
            for rota in caso["when"]:
                self.assertRegex(rota, r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
        # a leitura não muda: o razão continua igual
        self.assertNotIn("lancamentos", q)
        self.assertNotIn("canalBruto", texto)

    def test_canal_lender(self):
        self.assertEqual("canal-coluna", gerador.BLOCOS["canal-lender"]["base"])
        self.assertTrue(gerador.BLOCOS["canal-lender"]["canal"])
        texto = gerador.bloco("canal-lender")
        self.assertTrue(texto.startswith("# bloco canal-lender\n"))
        q = {x["name"]: x for x in yaml.safe_load(texto)["queries"]}
        coluna = {x["name"]: x for x in yaml.safe_load(gerador.bloco("canal-coluna"))["queries"]}
        # o bloco não reescreve nenhuma consulta da base com o mesmo texto (a montagem com a reversão de Pix recusa
        # a consulta que dois blocos escrevem): toda consulta dele é uma que a base não tem, ou outra
        for n in q:
            if n in coluna:
                self.assertNotEqual(coluna[n], q[n], n)
        # as liberações leem o canal da metadata; o resto fica no texto do bloco da base
        # as três consultas das liberações, a cadeia do 08 da base e a leitura de conta que filtra por
        # `liberacoes_lidas` (uma leitura de tabela só se filtra por outra leitura de tabela); as duas leituras de
        # diagnóstico de conta (`tipos_de_conta`, `contas_sem_titular`) leem só a tabela `account` e não saem aqui
        # (a cadeia do 08 fica toda no bloco da base: o `canal-lender` não a reescreve, e a base já leva `canal` no
        # `groupBy` e na abertura)
        self.assertEqual({"liberacoes_por_transacao", "liberacoes_com_canal", "liberacoes_lidas", "canal_da_transacao",
                          "contas_ativas"}, set(q))
        self.assertNotIn("{query: liberacoes_lidas,", gerador.consultas_do_texto(texto)["contas_ativas"])
        self.assertEqual([{"query": "liberacoes_por_transacao", "column": "transaction_id"}],
                         q["canal_da_transacao"]["filters"][0]["values"])
        self.assertNotIn("canalBruto", yaml.safe_dump(q["liberacoes_por_transacao"]))
        self.assertEqual("liberacoes_por_transacao", q["liberacoes_com_canal"]["from"])
        self.assertEqual("liberacoes_com_canal", q["liberacoes_lidas"]["from"])
        self.assertEqual("semCanal", q["liberacoes_lidas"]["compute"][0]["case"]["otherwise"]["constant"])
        self.assertIn("PATCH", texto)
        # sem o bloco da base antes, a montagem recusa
        with self.assertRaises(ValueError):
            gerador.montar(ler_referencia(), ["canal-lender", "canal-coluna"], None)
        with self.assertRaises(ValueError):
            gerador.montar(ler_referencia(), ["canal-metadado", "canal-lender"], None)

    def test_canal_coluna_so_troca_o_canal(self):
        ref = ler_referencia()
        saida = gerador.montar(ref, ["canal-coluna"], None)
        antes, depois = gerador.consultas_do_texto(ref), gerador.consultas_do_texto(saida)
        trocadas = {"lancamentos", "liberacoes_lidas", "uso_lido", "operacoes_por_mes", "liberacoes_trimestre",
                    "operacoes_com_liberacoes", "operacoes_trimestre", "uso_por_mes", "uso_de_liberacoes",
                    "uso_com_liberacoes", "uso_por_conta", "usuarios_titulares", "cotitulares_por_canal",
                    "usuarios_trimestre"}
        for nome, texto in antes.items():
            if nome in trocadas:
                self.assertNotEqual(texto, depois[nome], nome)
            else:
                self.assertEqual(texto, depois[nome], nome)
        self.assertEqual(list(antes) + ["cotitulares_por_uso"], list(depois))


def referencias_de_consulta(q):
    """Os nomes de consulta que uma consulta cita: `from`, `join`, filtro por consulta e abertura de `running`."""
    citadas = []
    if "from" in q:
        citadas.append(q["from"])
    citadas += [j["query"] for j in q.get("join") or [] if "query" in j]
    for f in q.get("filters") or []:
        citadas += [v["query"] for v in f.get("values") or [] if isinstance(v, dict) and "query" in v]
    for r in (q.get("aggregate") or {}).get("running") or []:
        if "opening" in r:
            citadas.append(r["opening"]["query"])
    return citadas


# O que o escopo da instituição não compartilha tem organização; o que ele compartilha não tem (FC11).
COMPARTILHADAS = {("midaz_transaction_mongodb", "transactionroute"), ("midaz_transaction_mongodb", "operationroute"),
                  ("midaz_transaction_mongodb", "transaction")}
FILTRO_DA_ORGANIZACAO = {"field": "organization_id", "operator": "eq", "values": [ORGANIZACAO_B]}


class Conglomerado(unittest.TestCase):
    def copia(self, texto=None, organizacao=ORGANIZACAO_B, sufixo="_b"):
        texto = ler_referencia() if texto is None else texto
        dados = yaml.safe_load(gerador.conglomerado(texto, organizacao, sufixo))
        return dados, {q["name"]: q for q in dados["queries"]}

    def test_a_copia_leva_a_cadeia_do_08_as_guardas_e_o_usuremot(self):
        _, q = self.copia()
        for n in ("operacoes_trimestre", "operacoes_com_liberacoes", "operacoes_por_mes", "liberacoes_trimestre",
                  "liberacoes", "liberacoes_lidas", "liberacoes_entre_ledgers", "tarifas_em_emprestimo",
                  "lancamentos_sem_rota", "usuarios_trimestre", "uso_por_mes", "uso_de_liberacoes", "titular",
                  "cotitulares_por_canal", "vinculos_encerrados"):
            self.assertIn(n + "_b", q, n)
        # a guarda da perna externa protege o TRANSOPA: a cópia a lê e a junta onde a líder a junta (`partes_da_rota`)
        self.assertIn("pernas_externas_sem_rota_b", q)
        self.assertEqual(["pernas_externas_sem_rota_b"],
                         [j["query"] for j in q["partes_da_rota_b"]["join"] if j.get("match") == {"mes": "mes"}])
        self.assertEqual("@external/BRL", [f for f in q["pernas_externas_sem_rota_b"]["filters"]
                                           if f["field"] == "account_alias"][0]["values"][0])
        # a guarda do arquivo lê uma tabela sem organização: a da líder já vale para a cópia, e a cópia não a repete
        self.assertNotIn("trimestre_arquivado_b", q)
        self.assertNotIn("trimestre_arquivado_b", [j.get("query") for j in q["lancamentos_classificados_b"]["join"]])
        self.assertTrue(all(n.endswith("_b") for n in q))
        # a cópia não tem consulta que a líder não tem
        ref = {x["name"] for x in yaml.safe_load(ler_referencia())["queries"]}
        self.assertTrue(set(n[:-2] for n in q) <= ref)

    def test_a_copia_filtra_toda_leitura_que_o_escopo_nao_compartilha(self):
        _, q = self.copia()
        lidas = 0
        for n, consulta in q.items():
            if "table" not in consulta:
                self.assertNotIn(FILTRO_DA_ORGANIZACAO, consulta.get("filters") or [], n)
                continue
            lidas += 1
            filtros = [f for f in consulta.get("filters") or [] if f["field"] == "organization_id"]
            if (consulta["dataSource"], consulta["table"]) in COMPARTILHADAS:
                self.assertEqual([], filtros, n)
            else:
                self.assertEqual([FILTRO_DA_ORGANIZACAO], filtros, n)
        self.assertGreaterEqual(lidas, 10)
        # o CRM entra pela organização (FC11)
        for n in ("titular_b", "titulares_conjuntos_b", "vinculos_encerrados_b"):
            self.assertEqual("plugin_crm", q[n]["dataSource"])
            self.assertIn(FILTRO_DA_ORGANIZACAO, q[n]["filters"])

    def test_a_copia_nao_cita_consulta_da_lider(self):
        _, q = self.copia()
        for n, consulta in q.items():
            for citada in referencias_de_consulta(consulta):
                self.assertIn(citada, q, "%s cita %s, que não é da cópia" % (n, citada))
        # a abertura da cópia lê as liberações da mesma empresa
        for correndo in q["operacoes_com_liberacoes_b"]["aggregate"]["running"]:
            self.assertEqual("liberacoes_trimestre_b", correndo["opening"]["query"])

    def test_a_copia_junta_como_a_referencia(self):
        _, q = self.copia()
        lider = {x["name"]: x for x in yaml.safe_load(ler_referencia())["queries"]}
        for n, consulta in q.items():
            original = lider[n[:-2]]
            # a única junção que a cópia não repete é a da guarda do arquivo (a da líder já vale para ela)
            self.assertEqual([j.get("match") for j in original.get("join") or []
                              if j.get("query") != "trimestre_arquivado"],
                             [j.get("match") for j in consulta.get("join") or []], n)
            self.assertEqual([(r["opening"].get("match"), r["opening"].get("column"))
                              for r in (original.get("aggregate") or {}).get("running") or []],
                             [(r["opening"].get("match"), r["opening"].get("column"))
                              for r in (consulta.get("aggregate") or {}).get("running") or []], n)
            self.assertEqual((original.get("aggregate") or {}).get("groupBy"),
                             (consulta.get("aggregate") or {}).get("groupBy"), n)
            # no máximo uma consulta junta por `{mes: mes}` em cada composição (planejador: RPT-0143)
            por_mes = [j for j in consulta.get("join") or [] if j.get("match") == {"mes": "mes"}]
            self.assertLessEqual(len(por_mes), 1, n)
        self.assertEqual("lancamentos_sem_rota_b", [j["query"] for j in q["lancamentos_classificados_b"]["join"]
                                                      if j.get("match") == {"mes": "mes"}][0])

    def test_o_also_so_em_operacoes_e_usuarios(self):
        dados, _ = self.copia()
        self.assertEqual(["operacoes", "usuarios"], sorted(dados["datasets"]))
        for nome, consulta in (("operacoes", "operacoes_trimestre_b"), ("usuarios", "usuarios_trimestre_b")):
            also = dados["datasets"][nome]["also"]
            self.assertEqual([consulta], [a["from"]["query"] for a in also])
            lider = yaml.safe_load(ler_referencia())["datasets"][nome]["fields"]
            # os campos que a líder mapeia por consulta; o que ela deixa como lacuna fica fora
            esperados = {c: d for c, d in lider.items() if d["from"] == "query"}
            self.assertEqual(esperados, also[0]["fields"])
        self.assertNotIn("intrabancarias", dados["datasets"])

    def test_a_copia_conta_as_consultas(self):
        texto = gerador.conglomerado(ler_referencia(), ORGANIZACAO_B, "_b")
        self.assertEqual(len(yaml.safe_load(texto)["queries"]), gerador.quantas_consultas(texto))
        self.assertEqual(46, gerador.quantas_consultas(texto))
        # a forma por metadado traz mais consultas por empresa (a leitura por transação e a do canal)
        metadado = gerador.montar(ler_referencia(), ["canal-metadado"], None)
        mais = gerador.conglomerado(metadado, ORGANIZACAO_B, "_b")
        self.assertGreater(gerador.quantas_consultas(mais), gerador.quantas_consultas(texto))
        # a leitura de metadata é da coleção compartilhada: sem organização, e filtrada pela cópia
        q = {x["name"]: x for x in yaml.safe_load(mais)["queries"]}
        self.assertEqual([], [f for f in q["canal_da_transacao_b"]["filters"] if f["field"] == "organization_id"])
        for correndo in q["canal_da_transacao_b"]["filters"][0]["values"]:
            self.assertTrue(correndo["query"].endswith("_b"))

    def test_a_copia_na_forma_do_canal_da_lider_traz_os_campos_obrigatorios(self):
        """O bloco que o manual imprime para cada forma do canal liga ao `also` toda coluna obrigatória do contrato que
        a líder mapeia por consulta ou constante: sem `canal`, `acessoAtm` ou `canalRemoto` o planejador marca a
        fonte adicional com lacuna obrigatória, e o mapeamento não se aprova."""
        contrato = yaml.safe_load(CONTRATO.read_text(encoding="utf-8"))
        obrigatorios = {d["name"]: {f["name"] for f in d["fields"] if f.get("required")}
                        for d in contrato["datasets"] if d["name"] in ("operacoes", "usuarios")}
        for forma in ("coluna", "metadado", "rota", "lender"):
            nome = "conglomerado-canal-" + forma
            self.assertFalse(gerador.BLOCOS[nome]["canal"], nome)
            dados = yaml.safe_load(gerador.bloco(nome))
            for conjunto, campos in obrigatorios.items():
                also = dados["datasets"][conjunto]["also"]
                self.assertEqual(1, len(also), nome)
                self.assertEqual(set(), campos - set(also[0]["fields"]), "%s: %s" % (nome, conjunto))
            # o `also` de cada forma lê a cadeia que ela copiou, com o canal preenchido antes de todo agrupamento
            q = {x["name"]: x for x in dados["queries"]}
            self.assertIn("canal", q["operacoes_trimestre_b"]["aggregate"]["groupBy"], nome)
            # a cópia sem canal deixa as duas colunas do canal por escrever, e por isso o manual a imprime à parte
        sem_canal = yaml.safe_load(gerador.bloco("conglomerado"))["datasets"]
        self.assertEqual({"canal", "acessoAtm"}, obrigatorios["operacoes"] - set(sem_canal["operacoes"]["also"][0]["fields"]))
        self.assertEqual({"canalRemoto"}, obrigatorios["usuarios"] - set(sem_canal["usuarios"]["also"][0]["fields"]))

    def test_a_copia_da_lider_com_opcao_leva_as_consultas_da_opcao(self):
        """A líder com uma opção do Pix ou o canal do 03 tem a cópia que leva as consultas da opção, com o sufixo e o
        filtro da organização. O bloco impresso da forma do canal não as leva (lê só a referência da forma)."""
        base = {q["name"] for q in yaml.safe_load(gerador.montar(ler_referencia(), ["canal-coluna"], RESPOSTAS))["queries"]}
        for opcao in OPCOES_QUE_MUDAM_A_COPIA:
            lider = gerador.montar(ler_referencia(), ["canal-coluna", opcao], RESPOSTAS_DO_CONGLOMERADO)
            nomes_da_lider = {q["name"] for q in yaml.safe_load(lider)["queries"]}
            novas = nomes_da_lider - base
            self.assertTrue(novas, opcao)
            texto = gerador.conglomerado(lider, ORGANIZACAO_B, "_b")
            copia = {q["name"]: q for q in yaml.safe_load(texto)["queries"]}
            citadas = {n for n in nomes_da_lider if n + "_b" in copia}
            # a opção entra no fecho de OPERACOES ou de USUREMOT: ao menos uma consulta nova dela vai à cópia
            self.assertTrue(novas & citadas, opcao)

    def lider_com_filtros_em_fluxo(self):
        """A referência com os filtros de `rotas_de_ponte` escritos em estilo de fluxo (`filters: [...]`): o mesmo
        YAML, em outro layout que o texto do gerador não tem."""
        texto = ler_referencia()
        inicio = texto.index("  - name: rotas_de_ponte\n")
        de = texto.index("    filters:\n", inicio)
        ate = texto.index("    aggregate:\n", de)
        itens = [l.strip()[2:] for l in texto[de:ate].split("\n")[1:] if l.strip()]
        editado = texto[:de] + "    filters: [" + ", ".join(itens) + "]\n" + texto[ate:]
        self.assertEqual(yaml.safe_load(texto), yaml.safe_load(editado))
        return editado

    def test_a_copia_recusa_lider_com_filtros_em_estilo_de_fluxo(self):
        """O filtro da organização entra no bloco `filters:` do layout do gerador; uma líder que o escreve de outro
        jeito daria duas chaves `filters` e a cópia leria toda organização: a cópia recusa, nomeando a consulta."""
        with self.assertRaises(ValueError) as erro:
            gerador.conglomerado(self.lider_com_filtros_em_fluxo(), ORGANIZACAO_B, "_c")
        self.assertIn("rotas_de_ponte", str(erro.exception))

    def test_a_copia_recusa_citacao_entre_aspas_que_o_sufixo_nao_alcanca(self):
        """`from: "liberacoes_lidas"` (o mesmo YAML) não é renomeado: a cópia leria a consulta da líder."""
        texto = ler_referencia()
        editado = texto.replace("    from: liberacoes_lidas\n", '    from: "liberacoes_lidas"\n', 1)
        self.assertNotEqual(texto, editado)
        self.assertEqual(yaml.safe_load(texto), yaml.safe_load(editado))
        with self.assertRaises(ValueError) as erro:
            gerador.conglomerado(editado, ORGANIZACAO_B, "_c")
        self.assertIn("liberacoes_com_papel", str(erro.exception))

    def test_o_fecho_recusa_nome_entre_aspas_antes_da_copia(self):
        """Prova da recusa de `_fecho`, verde desde o começo: a consulta de nome entre aspas não entra no fecho, e a
        cópia nem chega a `_confere_a_copia` (que por isso não confere o nome)."""
        texto = ler_referencia()
        editado = texto.replace("  - name: rotas_de_ponte\n", '  - name: "rotas_de_ponte"\n', 1)
        self.assertNotEqual(texto, editado)
        with self.assertRaises(ValueError) as erro:
            gerador.conglomerado(editado, ORGANIZACAO_B, "_c")
        self.assertIn("rotas_de_ponte", str(erro.exception))

    def test_linha_de_comando_da_copia_recusa_com_saida_2_a_lider_de_filtros_em_fluxo(self):
        pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, pasta, True)
        caminho = Path(pasta) / "lider.yaml"
        caminho.write_text(self.lider_com_filtros_em_fluxo(), encoding="utf-8")
        ambiente = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        pronta = subprocess.run([sys.executable, str(TOOLS / "bcb6209_blocos.py"), "conglomerado", str(caminho),
                                 ORGANIZACAO_B, "_c"], cwd=str(ROOT), env=ambiente, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(2, pronta.returncode)
        self.assertEqual("", pronta.stdout)
        self.assertIn("rotas_de_ponte", pronta.stderr)

    def test_a_copia_da_lider_na_forma_do_metadado_leva_as_consultas_da_opcao(self):
        """Como a da coluna: a cópia de outra empresa sobre uma líder na forma por metadado com a opção do Pix leva as
        consultas da opção, com o sufixo (a marca se lê da coleção `transaction`, que não tem organização)."""
        base = {q["name"] for q in
                yaml.safe_load(gerador.montar(ler_referencia(), ["canal-metadado"], RESPOSTAS))["queries"]}
        for opcao in OPCOES_NA_FORMA_DO_METADADO:
            lider = gerador.montar(ler_referencia(), ["canal-metadado", opcao], RESPOSTAS_DO_CONGLOMERADO)
            nomes_da_lider = {q["name"] for q in yaml.safe_load(lider)["queries"]}
            novas = nomes_da_lider - base
            self.assertTrue(novas, opcao)
            texto = gerador.conglomerado(lider, ORGANIZACAO_B, "_b")
            copia = {q["name"]: q for q in yaml.safe_load(texto)["queries"]}
            citadas = {n for n in nomes_da_lider if n + "_b" in copia}
            self.assertTrue(novas & citadas, opcao)
            self.assertIn("marca_da_transacao_b", copia, opcao)

    def test_o_bloco_impresso_da_forma_nao_leva_a_opcao_da_lider(self):
        """O que o manual diz: o bloco `conglomerado-canal-coluna` e a cópia da líder com opção diferem."""
        lider = gerador.montar(ler_referencia(), ["canal-coluna", "devolucao-pix-lerian"], RESPOSTAS_DO_CONGLOMERADO)
        com_opcao = gerador.conglomerado(lider, ORGANIZACAO_B, "_b")
        impresso = gerador.bloco("conglomerado-canal-coluna")
        self.assertNotEqual({q["name"] for q in yaml.safe_load(com_opcao)["queries"]},
                            {q["name"] for q in yaml.safe_load(impresso)["queries"]})

    def test_montar_grava_a_copia_depois_da_lider_com_opcao(self):
        """Verde desde o início: a cópia derivada vem depois da líder e a segue; sem opção, o bloco impresso da forma
        segue também."""
        gerador.montar(ler_referencia(), ["canal-coluna", "devolucao-pix-lerian", "conglomerado"],
                       RESPOSTAS_DO_CONGLOMERADO)
        gerador.montar(ler_referencia(), ["canal-coluna", "conglomerado-canal-coluna"], RESPOSTAS_DO_CONGLOMERADO)

    def test_o_sufixo_repetido_recusa(self):
        uma = gerador.montar(ler_referencia(), ["conglomerado"], None)
        with self.assertRaises(ValueError) as erro:
            gerador.conglomerado(uma, "44444444-4444-4444-8444-444444444444", "_b")
        self.assertIn("sufixo", str(erro.exception))
        # outro sufixo, outra empresa: segue
        outra = gerador.conglomerado(uma, "44444444-4444-4444-8444-444444444444", "_c")
        self.assertEqual(46, gerador.quantas_consultas(outra))

    def test_a_copia_nao_pede_outra_entrada_alem_da_organizacao_e_do_sufixo(self):
        # a mesma líder, outra organização: só o filtro muda
        _, a = self.copia()
        _, b = self.copia(organizacao="44444444-4444-4444-8444-444444444444")
        self.assertEqual(list(a), list(b))
        trocada = yaml.safe_dump(a).replace(ORGANIZACAO_B, "44444444-4444-4444-8444-444444444444")
        self.assertEqual(yaml.safe_load(trocada), b)

    def test_o_bloco_do_gerador(self):
        texto = gerador.bloco("conglomerado")
        self.assertTrue(texto.startswith("# bloco conglomerado\n"))
        self.assertIn("organization_id", texto)
        self.assertEqual([], gerador.rotulos_do_plano(texto))
        self.assertTrue(gerador.BLOCOS["conglomerado"]["derivado"])

    def test_a_montagem_poe_a_copia_e_o_also(self):
        ref = ler_referencia()
        saida = gerador.montar(ref, ["conglomerado"], RESPOSTAS)
        dados = yaml.safe_load(saida)
        nomes = [q["name"] for q in dados["queries"]]
        original = [q["name"] for q in yaml.safe_load(ref)["queries"]]
        self.assertEqual(original, nomes[:len(original)])
        self.assertEqual(46, len(nomes) - len(original))
        self.assertEqual("operacoes_trimestre_b", dados["datasets"]["operacoes"]["also"][0]["from"]["query"])
        self.assertNotIn("also", dados["datasets"]["intrabancarias"])
        # o que a montagem não troca fica byte a byte: a líder igual, com a cópia só no fim
        antes, depois = gerador.consultas_do_texto(gerador.montar(ref, [], RESPOSTAS)), gerador.consultas_do_texto(saida)
        for n, texto in antes.items():
            self.assertEqual(texto, depois[n], n)

    def test_duas_copias_somam_dois_also(self):
        ref = gerador.montar(ler_referencia(), [], RESPOSTAS)
        uma = gerador.montar(ref, ["conglomerado"], None)
        bloco = BlocoDeTeste(self)
        outra = "44444444-4444-4444-8444-444444444444"
        gerador.registrar("conglomerado-c", lambda texto: gerador.conglomerado(texto, outra, "_c"), derivado=True)
        bloco.nomes.append("conglomerado-c")
        duas = yaml.safe_load(gerador.montar(uma, ["conglomerado-c"], None))
        self.assertEqual(["operacoes_trimestre_b", "operacoes_trimestre_c"],
                         [a["from"]["query"] for a in duas["datasets"]["operacoes"]["also"]])
        self.assertEqual(["usuarios_trimestre_b", "usuarios_trimestre_c"],
                         [a["from"]["query"] for a in duas["datasets"]["usuarios"]["also"]])
        # a cópia da outra empresa é a da primeira com o sufixo e a organização dela
        self.assertEqual(92, len([q for q in duas["queries"] if q["name"][-2:] in ("_b", "_c")]))

    def test_a_copia_leva_o_canal_da_forma_escolhida(self):
        coluna = gerador.montar(ler_referencia(), ["canal-coluna"], RESPOSTAS)
        dados, q = self.copia(coluna)
        self.assertIn("canal", q["operacoes_trimestre_b"]["aggregate"]["groupBy"])
        self.assertEqual({"from": "query", "column": "canal"},
                         dados["datasets"]["operacoes"]["also"][0]["fields"]["canal"])
        # o acesso ATM sai da consulta da cópia, linha a linha, como o da líder
        self.assertIn("acessoAtm", q["operacoes_trimestre_b"]["aggregate"]["groupBy"])
        self.assertEqual({"from": "query", "column": "acessoAtm"},
                         dados["datasets"]["operacoes"]["also"][0]["fields"]["acessoAtm"])
        self.assertEqual({"from": "query", "column": "canalRemoto"},
                         dados["datasets"]["usuarios"]["also"][0]["fields"]["canalRemoto"])


class VarianteDeTabela(unittest.TestCase):
    def variante(self):
        texto = gerador.montar(ler_referencia(), ["variante-tabela"], RESPOSTAS_SEM_OS_TRES_DECLARADOS)
        return texto, yaml.safe_load(texto)

    def test_tres_conjuntos_vazios_com_motivo(self):
        _, dados = self.variante()
        for nome in ("operacoes", "intrabancarias", "usuarios"):
            conjunto = dados["datasets"][nome]
            self.assertEqual(["emptyReason"], list(conjunto), nome)
            self.assertTrue(conjunto["emptyReason"].strip(), nome)

    def test_tres_leituras_da_tabela_por_trimestre(self):
        _, dados = self.variante()
        q = {x["name"]: x for x in dados["queries"]}
        for nome, colunas in (("operacoesDeclaradas", ["canal", "produto", "acessoAtm", "quantidade", "valor"]),
                              ("intrabancariasDeclaradas", ["operacao", "quantidade", "valor"]),
                              ("usuariosDeclarados", ["canalRemoto", "pessoa", "quantidade", "origem"])):
            conjunto = dados["datasets"][nome]
            leitura = q[conjunto["from"]["query"]]
            self.assertIn("table", leitura, nome)
            self.assertEqual([{"field": "trimestre", "operator": "eq", "values": [{"parameter": "dataBase"}]}],
                             leitura["filters"], nome)
            for coluna in colunas + ["origem"]:
                self.assertEqual({"from": "query", "column": coluna}, conjunto["fields"][coluna], nome)
        # as três leituras são de tabela do cliente, não do razão
        for nome in ("operacoesDeclaradas", "intrabancariasDeclaradas", "usuariosDeclarados"):
            leitura = q[dados["datasets"][nome]["from"]["query"]]
            self.assertNotIn(leitura["dataSource"], ("midaz_transaction", "midaz_onboarding", "plugin_crm"))

    def test_cotitulares_fica_vazia_na_variante(self):
        _, dados = self.variante()
        self.assertNotIn("cotitulares", dados["datasets"]["usuariosDeclarados"]["fields"])

    def test_nenhum_conjunto_le_consulta_do_razao_nem_guarda(self):
        # o arquivo montado ainda traz as consultas do razão e as guardas, mas nenhum conjunto as lê: o motor só
        # executa o que um conjunto alcança, então elas não extraem nem recusam
        _, dados = self.variante()
        q = {x["name"]: x for x in dados["queries"]}
        lidas = set()
        for conjunto in dados["datasets"].values():
            if "from" in conjunto:
                lidas.add(conjunto["from"]["query"])
        # `institution` lê `declarante`; fora ele, os conjuntos só leem as três leituras da tabela do cliente
        lidas.discard("declarante")
        self.assertEqual(3, len(lidas))
        fecho, pilha = set(), list(lidas)
        while pilha:
            n = pilha.pop()
            if n not in fecho:
                fecho.add(n)
                pilha += referencias_de_consulta(q[n])
        self.assertEqual(lidas, fecho)
        for n in fecho:
            self.assertNotIn(q[n]["dataSource"], ("midaz_transaction", "midaz_onboarding", "midaz_transaction_mongodb",
                                                  "plugin_crm"))

    def test_o_resto_do_mapeamento_fica_como_esta(self):
        texto, dados = self.variante()
        ref = gerador.montar(ler_referencia(), [], RESPOSTAS_SEM_OS_TRES_DECLARADOS)
        for nome in ("institution", "cartoes", "caixasEletronicos", "participantes", "contatos"):
            self.assertEqual(yaml.safe_load(ref)["datasets"][nome], dados["datasets"][nome], nome)
        self.assertEqual([], gerador.lacunas(texto))

    def test_entradas_da_funcao(self):
        texto = gerador.variante_tabela(ler_referencia(), "base_do_cliente", "cadoc6209")
        q = {x["name"]: x for x in yaml.safe_load(texto)["queries"]}
        self.assertEqual({"base_do_cliente"}, {c["dataSource"] for c in q.values()})
        self.assertEqual({"cadoc6209_operacoes", "cadoc6209_intrabancarias", "cadoc6209_usuarios"},
                         {c["table"] for c in q.values()})
        with self.assertRaises(ValueError):
            gerador.variante_tabela("queries:\n", "base_do_cliente", "cadoc6209")


class RetiradaDeConsulta(unittest.TestCase):
    """Um bloco pode retirar consultas da referência: a cadeia alternativa troca a do padrão, e a que ela não usa sai."""

    def test_bloco_retira_a_consulta_e_o_resto_fica_byte_a_byte(self):
        ref = ler_referencia()
        BlocoDeTeste(self).registrar("so-retira", "queries:\n", retira=["pares_conjuntos", "pares_iguais"])
        saida = gerador.montar(ref, ["so-retira"], None)
        antes, depois = gerador.consultas_do_texto(ref), gerador.consultas_do_texto(saida)
        self.assertEqual([n for n in antes if n not in ("pares_conjuntos", "pares_iguais")], list(depois))
        for n, texto in depois.items():
            self.assertEqual(antes[n], texto, n)
        # o comentário que abria a consulta retirada sai com ela
        self.assertIn("# Duas contas conjuntas: o mesmo número de cotitulares", ref)
        self.assertNotIn("# Duas contas conjuntas: o mesmo número de cotitulares", saida)

    def test_retirar_consulta_que_a_referencia_nao_tem_recusa(self):
        BlocoDeTeste(self).registrar("retira-fantasma", "queries:\n", retira=["nao_existe"])
        with self.assertRaisesRegex(ValueError, "nao_existe"):
            gerador.montar(ler_referencia(), ["retira-fantasma"], None)


def consultas_do_texto_em_yaml(texto):
    return OrderedDictDeTeste((q["name"], q) for q in yaml.safe_load(texto)["queries"])


OrderedDictDeTeste = __import__("collections").OrderedDict

# A cadeia do padrão, da primeira consulta à última que o `opening` da OPEINTRA lê.
PRIMEIRA_DA_CADEIA, ULTIMA_DA_CADEIA = "titulares_com_varias_contas", "mesma_titularidade_trimestre"
CADEIAS_ALTERNATIVAS = ("mesma-titular-comum", "mesma-por-sentido")


def devolve(consulta):
    """As colunas que uma consulta de composição fechada devolve a quem a junta (o que o planejador reivindica)."""
    agregado = consulta.get("aggregate") or {}
    return set(agregado.get("groupBy") or []) | set(m["as"] for m in agregado.get("measures") or [])


class MesmaTitularidade(unittest.TestCase):
    """As duas cadeias alternativas do critério da mesma titularidade (OPEINTRA 03)."""

    def bloco(self, nome):
        return consultas_do_texto_em_yaml(gerador.bloco(nome))

    def variante(self, nome):
        return consultas_do_texto_em_yaml(gerador.montar(ler_referencia(), [nome], None))

    def test_os_blocos_existem_e_ficam_sozinhos(self):
        for nome in CADEIAS_ALTERNATIVAS:
            self.assertIn(nome, gerador.BLOCOS)
            self.assertTrue(gerador.bloco(nome).startswith("# bloco %s\n" % nome), nome)
            self.assertIsNone(gerador.BLOCOS[nome]["base"], nome)
            self.assertFalse(gerador.BLOCOS[nome]["canal"], nome)
            self.assertFalse(gerador.BLOCOS[nome]["derivado"], nome)

    def test_troca_so_a_cadeia_e_o_que_ela_alimenta_fica(self):
        ref = ler_referencia()
        antes = gerador.consultas_do_texto(ref)
        nomes = list(antes)
        cadeia = nomes[nomes.index(PRIMEIRA_DA_CADEIA):nomes.index(ULTIMA_DA_CADEIA) + 1]
        for nome in CADEIAS_ALTERNATIVAS:
            depois = gerador.consultas_do_texto(gerador.montar(ref, [nome], None))
            mudadas = set(n for n in antes if n not in depois or antes[n] != depois[n])
            self.assertTrue(mudadas <= set(cadeia), "%s muda fora da cadeia: %s" % (nome, sorted(mudadas - set(cadeia))))
            # a OPEINTRA que lê o resultado e a abertura dela ficam como a referência as tem
            self.assertEqual(antes["intrabancarias_com_mesma"], depois["intrabancarias_com_mesma"], nome)
            for n in nomes[nomes.index(ULTIMA_DA_CADEIA) + 1:]:
                self.assertEqual(antes[n], depois[n], "%s: %s" % (nome, n))
            self.assertIn(ULTIMA_DA_CADEIA, depois, nome)
            for n in gerador.BLOCOS[nome]["retira"]:
                self.assertIn(n, cadeia, nome)
                self.assertNotIn(n, depois, nome)

    def test_nenhuma_consulta_fica_sem_leitor_por_causa_da_troca(self):
        ref = ler_referencia()

        def sem_leitor(texto):
            dados = yaml.safe_load(texto)
            q = {x["name"]: x for x in dados["queries"]}
            lidas = set()
            for conjunto in dados["datasets"].values():
                for fonte in [conjunto] + list(conjunto.get("also") or []):
                    if "from" in fonte:
                        lidas.add(fonte["from"]["query"])
            for x in q.values():
                lidas |= set(referencias_de_consulta(x))
            return set(q) - lidas

        for nome in CADEIAS_ALTERNATIVAS:
            self.assertLessEqual(sem_leitor(gerador.montar(ref, [nome], None)), sem_leitor(ref), nome)
            # e toda consulta que uma consulta cita existe
            q = self.variante(nome)
            for n, x in q.items():
                for citada in referencias_de_consulta(x):
                    self.assertIn(citada, q, "%s: %s cita %s" % (nome, n, citada))

    def test_cruzam_o_holder_id_com_o_documento_do_crm(self):
        for nome in CADEIAS_ALTERNATIVAS:
            q = self.variante(nome)
            contas = q["contas_do_titular"]
            self.assertEqual(("midaz_onboarding", "account"), (contas["dataSource"], contas["table"]), nome)
            self.assertIn("holder_id", contas["select"], nome)
            titulares = q["titulares_cadastrados"]
            self.assertEqual(("plugin_crm", "holders"), (titulares["dataSource"], titulares["table"]), nome)
            self.assertIn({"field": "_id", "operator": "in",
                           "values": [{"query": "contas_do_titular", "column": "holder_id"}]}, titulares["filters"], nome)
            self.assertIn("document", titulares["select"], nome)
            junta = q["contas_com_documento"]["join"]
            self.assertEqual([("documentos_dos_titulares", {"holder_id": "titularDoCadastro"}, "inner")],
                             [(j["query"], j["match"], j.get("type")) for j in junta], nome)

    def test_o_bloco_faz_dos_cotitulares_membros_da_pessoa(self):
        for nome in CADEIAS_ALTERNATIVAS:
            q = self.bloco(nome)
            # a linha que o bloco escreve: os cotitulares viram membros da pessoa, e o resto da cadeia os lê
            self.assertEqual("membros", q["pessoas_cotitulares"]["from"], nome)
            self.assertEqual("creditos_com_origem", q["creditos_com_membros_da_origem"]["from"], nome)
            self.assertEqual("creditos_com_membros_da_origem", q["membros_da_origem_no_destino"]["from"], nome)

    def test_a_troca_deixa_a_leitura_dos_cotitulares_como_a_referencia(self):
        for nome in CADEIAS_ALTERNATIVAS:
            q = self.variante(nome)
            # estas linhas são da referência, e o bloco não as escreve: a troca as deixa como estão. A leitura dos
            # créditos é filtrada pela leitura do CRM dos cotitulares (a leitura de tabela só se filtra por outra
            # leitura de tabela) e pelas contas lidas
            filtro = [f for f in q["transferencias"]["filters"] if f["field"] == "account_id"][0]
            self.assertEqual([("contas_do_titular", "id"), ("cotitulares", "account_id")],
                             [(v["query"], v["column"]) for v in filtro["values"]], nome)
            self.assertEqual("plugin_crm", q["cotitulares"]["dataSource"], nome)
            self.assertEqual("membros", q["membros_do_destino"]["from"], nome)
            self.assertEqual("membros", q["membros_da_origem"]["from"], nome)

    def test_conta_na_composicao_filtra_a_coluna_composta_e_nao_usa_having(self):
        for nome in CADEIAS_ALTERNATIVAS:
            q = self.bloco(nome)
            for n, x in q.items():
                if "table" not in x:
                    self.assertNotIn("having", x, "%s: %s usa having numa composição" % (nome, n))
            self.assertNotIn("having", yaml.safe_dump(list(q.values())), nome)
            # a contagem de contas por pessoa é de uma composição, e o filtro está na coluna que ela calculou
            contagem = q["contas_por_pessoa"]
            self.assertNotIn("table", contagem)
            self.assertEqual("contas_com_documento", contagem["from"])
            self.assertEqual([{"as": "contas", "fn": "count", "of": "id"}], contagem["aggregate"]["measures"])
            self.assertEqual(["pessoa"], contagem["aggregate"]["groupBy"])
            varias = q[PRIMEIRA_DA_CADEIA]
            self.assertEqual("contas_por_pessoa", varias["from"])
            self.assertEqual([{"field": "contas", "operator": "gt", "values": ["1"]}], varias["filters"])
            # todo filtro sobre uma contagem feita numa composição está numa composição
            contados = set()
            for x in q.values():
                for m in (x.get("aggregate") or {}).get("measures") or []:
                    if m["fn"] in ("count", "countDistinct") and "table" not in x:
                        contados.add(m["as"])
            filtrados = [f["field"] for x in q.values() if "table" not in x for f in x.get("filters") or []]
            self.assertGreaterEqual(len(set(filtrados) & contados), 2, nome)

    def test_por_sentido_compara_duas_contagens_da_mesma_composicao(self):
        q = self.bloco("mesma-por-sentido")
        achados = q["credito_com_membros_achados"]
        self.assertEqual("membros_por_credito", achados["from"])
        self.assertEqual([{"field": "achados", "operator": "eq", "values": [{"column": "tamanho"}]}], achados["filters"])
        base = q["membros_por_credito"]
        self.assertEqual({"tamanho", "achados"}, set(m["as"] for m in base["aggregate"]["measures"]))
        self.assertTrue(all(m["fn"] == "count" for m in base["aggregate"]["measures"]))
        # a titular comum não compara contagens: basta um achado. O livro `titular-comum` roda a cadeia padrão; esta
        # cadeia roda só numa cópia com a variante trocada, e nenhuma rodada executa o filtro de coluna contra coluna
        # do `por-sentido`: ele é provado ao carregar e planejar
        comum = self.bloco("mesma-titular-comum")["credito_com_membro_comum"]
        self.assertEqual([{"field": "achados", "operator": "gt", "values": ["0"]}], comum["filters"])

    def test_por_sentido_exige_ao_menos_um_titular_do_pagador(self):
        q = self.bloco("mesma-por-sentido")
        veredito = {c["as"]: c["case"] for c in q["creditos_com_veredito"]["compute"]}
        # sem titular (nem `holder_id`, nem cotitular do CRM) a conta pagadora nunca é de mesma titularidade
        pessoa = veredito["sePessoa"]
        self.assertEqual("comMembros", pessoa["column"])
        self.assertEqual({"column": "contasOrigem"}, pessoa["otherwise"])
        filtros = q["mesma_titularidade_trimestre"]["filters"]
        for campo in ("sePessoa", "seTitular", "todosOsMembros"):
            self.assertIn(campo, [f["field"] for f in filtros], campo)
        self.assertIn("pagadora", gerador.bloco("mesma-por-sentido"))
        self.assertIn("pagadora", gerador.bloco("mesma-titular-comum"))

    def test_nenhuma_composicao_do_bloco_junta_e_calcula(self):
        for nome in CADEIAS_ALTERNATIVAS:
            for n, x in self.bloco(nome).items():
                self.assertFalse(x.get("join") and x.get("compute"), "%s: %s junta e calcula" % (nome, n))

    def test_nenhuma_composicao_recebe_o_mesmo_nome_de_dois_parceiros(self):
        # o planejador reivindica toda coluna que um parceiro devolve (RPT-0143: uma coluna, um valor)
        for nome in CADEIAS_ALTERNATIVAS:
            q = self.variante(nome)
            for n in self.bloco(nome):
                x = q[n]
                if not x.get("join"):
                    continue
                trazidas = []
                for j in x["join"]:
                    parceiro = q[j["query"]]
                    self.assertIn("aggregate", parceiro, "%s: %s junta %s, que não é fechada" % (nome, n, j["query"]))
                    trazidas += sorted(devolve(parceiro))
                repetidas = set(c for c in trazidas if trazidas.count(c) > 1)
                self.assertEqual(set(), repetidas, "%s: %s recebe o mesmo nome de dois parceiros" % (nome, n))

    def test_o_bloco_diz_o_que_apagar(self):
        for nome in CADEIAS_ALTERNATIVAS:
            texto = gerador.bloco(nome)
            cabecalho = texto.split("queries:")[0]
            for apagada in gerador.BLOCOS[nome]["retira"]:
                self.assertIn(apagada, cabecalho, "%s não diz que apaga %s" % (nome, apagada))
            self.assertEqual([], gerador.rotulos_do_plano(texto), nome)

    def test_os_calculos_do_veredito_sao_os_da_referencia(self):
        # a operação, a quantidade e o valor da mesma titularidade não mudam: a OPEINTRA 03 lê as mesmas colunas
        ref = {x["name"]: x for x in yaml.safe_load(ler_referencia())["queries"]}["creditos_com_veredito"]
        esperado = [c for c in ref["compute"] if c["as"] != "mesmaTitularidade"]
        for nome in CADEIAS_ALTERNATIVAS:
            veredito = self.bloco(nome)["creditos_com_veredito"]
            self.assertEqual(esperado, [c for c in veredito["compute"] if c["as"] in
                                        ("operacaoDaMesma", "quantidadeDaMesma", "valorDaMesma")], nome)


# ---------------------------------------------------------------- avaliador das linhas de amostra

def _confere_a_forma(nome, q):
    """Recusa, antes de qualquer linha, a forma de `compute` e de `filters` que o avaliador não conhece: conferida só
    quando uma linha a alcança, ela passaria calada com a amostra vazia ou com a linha que não chega até ela."""
    for item in q.get("compute") or []:
        if set(item) != {"as", "case"}:
            raise ValueError("%s: o avaliador conhece só `compute` com `case`" % nome)
        caso = item["case"]
        if not {"column", "otherwise"} <= set(caso) <= {"column", "when", "otherwise"}:
            raise ValueError("%s: forma de `case` que o avaliador não conhece" % nome)
        respostas = list((caso.get("when") or {}).values()) + [caso["otherwise"]]
        for resposta in respostas:
            if resposta != "refuse" and (not isinstance(resposta, dict) or len(resposta) != 1
                                         or next(iter(resposta)) not in ("constant", "column")):
                raise ValueError("%s: resposta de `case` que o avaliador não conhece" % nome)
    for f in q.get("filters") or []:
        if f["operator"] not in ("eq", "in", "nin"):
            raise ValueError("%s: operador '%s' que o avaliador não conhece" % (nome, f["operator"]))
        if not f.get("values") or any(not isinstance(v, (str, int, bool)) for v in f["values"]):
            raise ValueError("%s: valor de filtro que o avaliador não conhece" % nome)


def avaliar(mapa, consultas, linhas):
    """Passa `linhas` (dicts) pelas consultas `consultas` do mapeamento já lido (`mapa`, dict), na ordem dada, e devolve
    `(linhas que saem, recusas)`; cada recusa é `(consulta, coluna)`. Conhece só o subconjunto que os blocos usam e
    espelha o motor: por consulta, primeiro cada `compute` (um `case` com `column`, `when` de valor para
    `{constant}` ou `{column}` e `otherwise` `refuse` ou uma resposta; a linha sem valor, chave ausente ou `None`,
    vai ao `otherwise`: `rows_compute.go:180-199`), depois os `filters` (`eq`, `in`, `nin`; o `nin` mantém a linha
    sem valor: `rows_compare.go:131-139`) e só então a recusa, apenas nas linhas não listadas que os filtros mantêm
    (`stage.go:583-586`). Junção, agregação e `running` não são avaliados; forma que o avaliador não conhece levanta
    `ValueError`, nunca passa calada."""
    por_nome = {q["name"]: q for q in mapa["queries"]}
    recusas = []
    atuais = [dict(linha) for linha in linhas]
    for nome in consultas:
        q = por_nome[nome]
        for chave in q:
            if chave not in ("name", "description", "from", "compute", "filters"):
                raise ValueError("%s: o avaliador não conhece a chave '%s'" % (nome, chave))
        _confere_a_forma(nome, q)
        marcadas = []
        for linha in atuais:
            nova, recusadas = dict(linha), []
            for item in q.get("compute") or []:
                caso = item["case"]
                valor = linha.get(caso["column"])
                resposta = (caso.get("when") or {}).get(valor) if valor is not None else None
                if resposta is None:
                    resposta = caso["otherwise"]
                if resposta == "refuse":
                    recusadas.append(item["as"])
                    continue
                if "constant" in resposta:
                    nova[item["as"]] = resposta["constant"]
                else:
                    nova[item["as"]] = linha.get(resposta["column"])
            marcadas.append((nova, recusadas))
        mantidas = []
        for nova, recusadas in marcadas:
            ficou = True
            for f in q.get("filters") or []:
                valor = nova.get(f["field"])
                if f["operator"] == "eq":
                    ficou = ficou and valor == f["values"][0]
                elif f["operator"] == "in":
                    ficou = ficou and valor in f["values"]
                else:
                    ficou = ficou and (valor is None or valor not in f["values"])
            if ficou:
                mantidas.append((nova, recusadas))
        atuais = []
        for nova, recusadas in mantidas:
            if recusadas:
                recusas += [(nome, coluna) for coluna in recusadas]
            else:
                atuais.append(nova)
    return atuais, recusas


class Avaliador(unittest.TestCase):
    def test_avaliador_espelha_o_motor(self):
        mapa = yaml.safe_load("""
queries:
  - name: recusa
    compute:
      - as: v
        case: {column: marca, when: {A: {constant: a}}, otherwise: refuse}
  - name: sem_valor_fica
    filters:
      - {field: marca, operator: nin, values: [X]}
  - name: filtra_antes
    filters:
      - {field: grupo, operator: eq, values: [dentro]}
    compute:
      - as: v
        case: {column: marca, when: {A: {constant: a}}, otherwise: refuse}
  - name: copia
    compute:
      - as: copiada
        case: {column: marca, when: {A: {column: outra}}, otherwise: {column: marca}}
""")
        # 1. sem valor (chave ausente ou None) e `otherwise: refuse`: recusa; o valor listado passa
        saida, recusas = avaliar(mapa, ["recusa"], [{"marca": "A"}, {}, {"marca": None}, {"marca": "Z"}])
        self.assertEqual([{"marca": "A", "v": "a"}], saida)
        self.assertEqual([("recusa", "v")] * 3, recusas)
        # 2. `nin` mantém a linha sem valor e tira a que o filtro lista
        saida, recusas = avaliar(mapa, ["sem_valor_fica"], [{}, {"marca": None}, {"marca": "X"}, {"marca": "Y"}])
        self.assertEqual([{}, {"marca": None}, {"marca": "Y"}], saida)
        self.assertEqual([], recusas)
        # 3. o `case` que recusaria uma linha que o filtro tira não recusa
        saida, recusas = avaliar(mapa, ["filtra_antes"], [{"grupo": "fora", "marca": "Z"}, {"grupo": "dentro", "marca": "A"}])
        self.assertEqual([{"grupo": "dentro", "marca": "A", "v": "a"}], saida)
        self.assertEqual([], recusas)
        # 4. `{column: x}` copia o valor (na resposta listada e no `otherwise`)
        saida, _ = avaliar(mapa, ["copia"], [{"marca": "A", "outra": "o"}, {"marca": "B"}])
        self.assertEqual(["o", "B"], [linha["copiada"] for linha in saida])
        # forma que o avaliador não conhece levanta
        com_agregado = {"queries": [{"name": "q", "aggregate": {"groupBy": ["a"]}}]}
        with self.assertRaises(ValueError):
            avaliar(com_agregado, ["q"], [{}])

    def test_forma_que_nenhuma_linha_alcanca_tambem_levanta(self):
        # o avaliador confere a forma de cada consulta antes das linhas: a forma desconhecida que a amostra não
        # alcança (ou uma amostra vazia) não passa calada
        casos = {
            "operador": "{name: q, filters: [{field: a, operator: gte, values: [1]}]}",
            "valor de filtro": "{name: q, filters: [{field: a, operator: eq, values: [{column: b}]}]}",
            "filtro sem valores": "{name: q, filters: [{field: a, operator: notNull}]}",
            "eq sem valores": "{name: q, filters: [{field: a, operator: eq}]}",
            "resposta listada": "{name: q, compute: [{as: v, case: {column: a, when: {A: {constant: a}, B: {fn: x}}, "
                                "otherwise: refuse}}]}",
            "otherwise": "{name: q, compute: [{as: v, case: {column: a, when: {A: {constant: a}}, "
                         "otherwise: {fn: x}}}]}",
        }
        for nome, consulta in casos.items():
            mapa = yaml.safe_load("queries:\n  - %s\n" % consulta)
            for linhas in ([], [{"a": "A"}], [{"a": "Z"}]):
                with self.subTest(forma=nome, linhas=linhas):
                    with self.assertRaises(ValueError):
                        avaliar(mapa, ["q"], linhas)


class DevolucaoDePix(unittest.TestCase):
    NAO_09 = ["01", "02", "03", "04", "06", "10", "fora"]
    MARCAS_DO_RECEBIDO = [None, "CASHIN", "REFUND_CASHIN", "CASHIN_RELEASE_CREDIT", "CASHOUT", "XYZ"]
    CADEIA = ["pix_btg_do_09", "pix_btg_classificado"]

    def variante(self, nome):
        v = VARIANTES[nome]
        return yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))

    def test_devolucao_pix_btg(self):
        esperado_09 = {
            "pix-btg-fora": {"CASHOUT": "09", "REFUND_CASHOUT": "fora", "CASHIN_CAUTELAR_HOLD": "fora",
                             "CASHIN_RELEASE_DEBIT": "fora"},
            "pix-btg-conta": {"CASHOUT": "09", "REFUND_CASHOUT": "09", "CASHIN_CAUTELAR_HOLD": "09",
                              "CASHIN_RELEASE_DEBIT": "fora"},
        }
        for variante, valor in (("pix-btg-fora", "devolucao-pix-btg-fora"), ("pix-btg-conta", "devolucao-pix-btg-conta")):
            texto = gerador.bloco(valor)
            self.assertTrue(texto.startswith("# bloco %s\n" % valor), valor)
            self.assertEqual("canal-coluna", gerador.BLOCOS[valor]["base"], valor)
            self.assertFalse(gerador.BLOCOS[valor]["canal"], valor)
            q = {x["name"]: x for x in yaml.safe_load(texto)["queries"]}
            # a marca só se lê nas linhas do produto 09; qualquer outro valor de `produto` leva `naoPix`
            a = q["pix_btg_do_09"]["compute"][0]["case"]
            self.assertEqual("produto", a["column"])
            self.assertEqual("refuse", a["otherwise"])
            self.assertEqual({"column": "marcaBruta"}, a["when"]["09"])
            self.assertEqual({"constant": "naoPix"}, dict((k, v) for k, v in a["when"].items() if k != "09")["fora"])
            self.assertEqual(set(self.NAO_09 + ["09"]), set(a["when"]))
            b = q["pix_btg_classificado"]["compute"][0]["case"]
            self.assertEqual("marcaDo09", b["column"])
            self.assertEqual("refuse", b["otherwise"])
            self.assertEqual({"naoPix", "CASHOUT", "REFUND_CASHOUT", "CASHIN_CAUTELAR_HOLD", "CASHIN_RELEASE_DEBIT"},
                             set(b["when"]))
            self.assertTrue(all("when" in c["case"] and c["case"]["when"] for c in q["pix_btg_classificado"]["compute"]))
            # a cadeia lê o produto de B
            self.assertEqual("pix_btg_classificado", q["operacoes_por_perna"]["from"])
            self.assertEqual("partes_por_produto", q["pix_btg_do_09"]["from"])
            self.assertEqual("pix_btg_do_09", q["pix_btg_classificado"]["from"])
            # as linhas de amostra, pela variante montada
            mapa = self.variante(variante)
            for produto in self.NAO_09:
                for marca in self.MARCAS_DO_RECEBIDO:
                    linha = {"produto": produto}
                    if marca is not None:
                        linha["marcaBruta"] = marca
                    saida, recusas = avaliar(mapa, self.CADEIA, [linha])
                    self.assertEqual([], recusas, "%s %s %s" % (variante, produto, marca))
                    self.assertEqual(1, len(saida), "%s %s %s" % (variante, produto, marca))
                    self.assertEqual(produto, saida[0]["produto"], "%s %s %s" % (variante, produto, marca))
            for marca, produto in esperado_09[variante].items():
                saida, recusas = avaliar(mapa, self.CADEIA, [{"produto": "09", "marcaBruta": marca}])
                self.assertEqual([], recusas, "%s %s" % (variante, marca))
                self.assertEqual([produto], [linha["produto"] for linha in saida], "%s %s" % (variante, marca))
            for linha in ({"produto": "09", "marcaBruta": "XYZ"}, {"produto": "09"}, {"produto": "09", "marcaBruta": None},
                          {"produto": "09", "marcaBruta": "CASHIN"}):
                saida, recusas = avaliar(mapa, self.CADEIA, [linha])
                self.assertEqual([], saida, "%s %s" % (variante, linha))
                self.assertEqual([("pix_btg_classificado", "produto")], recusas, "%s %s" % (variante, linha))

    # A cadeia do USUREMOT, por variante: da composição que preenche a marca até `uso_por_mes`.
    CADEIA_DE_USO = {
        "pix-btg-fora": ["uso_marcado", "uso_pix_btg_do_09", "uso_pix_btg_classificado", "uso_por_mes"],
        "pix-btg-conta": ["uso_marcado", "uso_pix_btg_do_09", "uso_pix_btg_classificado", "uso_por_mes"],
        "pix-jd-fora": ["uso_marcado", "uso_pix_jd_do_09", "uso_pix_jd_marca", "uso_pix_jd_classificado", "uso_por_mes"],
        "pix-lerian-fora": ["uso_marcado", "uso_pix_lerian_do_09", "uso_pix_lerian_classificado", "uso_por_mes"],
    }

    def linha_de_uso(self, variante, produto, marcas):
        """Uma linha de `uso_lido` com a rota já junta: o produto da rota e as marcas cruas (`<coluna>Crua`)."""
        linha = {"metadata.cadoc6209Produto": produto, "canalBruto": "app"}
        linha.update({coluna + "Crua": valor for coluna, valor in marcas.items() if valor is not None})
        return linha

    def usa(self, mapa, variante, linha):
        """(produtos que chegam ao agrupamento de `uso_por_mes`, recusas) da linha, pela cadeia do USUREMOT. O
        agrupamento não é avaliado: a consulta entra sem ele, e o que sai dela é o que ele agruparia."""
        mapa = yaml.safe_load(yaml.safe_dump(mapa))
        for q in mapa["queries"]:
            if q["name"] == "uso_por_mes":
                q.pop("aggregate")
        saida, recusas = avaliar(mapa, self.CADEIA_DE_USO[variante], [linha])
        return [x["produto"] for x in saida], recusas

    def test_o_usuremot_segue_a_marca_que_o_bloco_da_ao_09(self):
        """Uma perna que o bloco tira do 09 (`fora`) sai do USUREMOT, e uma que ele conta no 09 faz o titular debitado
        usuário do canal: o USUREMOT e o 09 leem a mesma marca, no mesmo lugar, com a mesma resposta."""
        marcas = {
            "pix-btg-fora": lambda m: {"marcaBruta": m},
            "pix-btg-conta": lambda m: {"marcaBruta": m},
            "pix-jd-fora": lambda m: {"marcaFluxo": m[0], "marcaDirecao": m[1]},
            "pix-lerian-fora": lambda m: {"marcaDevolucao": m},
        }
        casos = {
            "pix-btg-fora": [("CASHOUT", "09"), ("REFUND_CASHOUT", "fora"), ("CASHIN_CAUTELAR_HOLD", "fora"),
                             ("CASHIN_RELEASE_DEBIT", "fora")],
            "pix-btg-conta": [("CASHOUT", "09"), ("REFUND_CASHOUT", "09"), ("CASHIN_CAUTELAR_HOLD", "09"),
                              ("CASHIN_RELEASE_DEBIT", "fora")],
            "pix-jd-fora": [(("CASH_OUT", "OUT"), "09"), (("P2P", "OUT"), "09"), (("REFUND", "OUT"), "fora"),
                            (("MED", "OUT"), "fora")],
            "pix-lerian-fora": [(None, "09"), ("devolucao", "fora")],
        }
        for variante, lista in casos.items():
            mapa = self.variante(variante)
            for marca, esperado in lista:
                linha = self.linha_de_uso(variante, "09", marcas[variante](marca))
                produtos, recusas = self.usa(mapa, variante, linha)
                self.assertEqual([], recusas, "%s %s" % (variante, marca))
                # `fora` não chega ao agrupamento: o titular debitado não vira usuário
                self.assertEqual([] if esperado == "fora" else ["09"], produtos, "%s %s" % (variante, marca))
            # a marca que o bloco não lista, ou a falta dela, no 09: recusa, como no 09
            for crua in ({}, ):
                produtos, recusas = self.usa(mapa, variante, self.linha_de_uso(variante, "09", crua))
                if variante == "pix-lerian-fora":
                    self.assertEqual((["09"], []), (produtos, recusas), variante)
                else:
                    self.assertEqual(([], 1), (produtos, len(recusas)), variante)
            # outro produto passa com o produto que a rota dá, qualquer que seja a marca
            for produto in ("01", "02", "03", "04", "06", "10", "fora"):
                for marca, _ in lista:
                    linha = self.linha_de_uso(variante, produto, marcas[variante](marca))
                    produtos, recusas = self.usa(mapa, variante, linha)
                    self.assertEqual([], recusas, "%s %s %s" % (variante, produto, marca))
                    self.assertEqual([] if produto == "fora" else [produto], produtos, "%s %s %s" % (variante, produto, marca))

    def test_a_cadeia_do_usuremot_le_a_marca_por_transacao(self):
        for variante in self.MARCAS_DO_TRILHO:
            q = {x["name"]: x for x in self.variante(variante)["queries"]}
            # a leitura de uso ganha a transação no grão, e a marca se junta uma vez a toda linha
            self.assertIn("transaction_id", q["uso_lido"]["aggregate"]["groupBy"], variante)
            self.assertEqual({"marca_da_transacao", "rotas_classificadas"},
                             {j["query"] for j in q["uso_com_rota"]["join"]}, variante)
            self.assertEqual("uso_lido", q["uso_com_rota"]["from"], variante)
            self.assertEqual("uso_com_rota", q["uso_marcado"]["from"], variante)
            self.assertNotIn("join", q["uso_marcado"], variante)
            # `uso_por_mes` lê o fim da cadeia e já não calcula o produto da rota
            self.assertNotIn("produto", [c["as"] for c in q["uso_por_mes"]["compute"]], variante)
            ultima = self.CADEIA_DE_USO[variante][-2]
            self.assertEqual(ultima, q["uso_por_mes"]["from"], variante)
            self.assertEqual("uso_marcado", q[self.CADEIA_DE_USO[variante][1]]["from"], variante)
            self.assertNotIn("produto", q["uso_por_mes"]["aggregate"]["groupBy"], variante)
            # a leitura da marca guarda as transações das duas leituras
            entradas = q["marca_da_transacao"]["filters"][0]["values"]
            self.assertEqual([{"query": "lancamentos_por_transacao", "column": "transaction_id"},
                              {"query": "uso_lido", "column": "transaction_id"}], entradas, variante)
            # nenhuma consulta de baixo some: toda consulta que a cadeia lê existe, e `uso_com_rota` já não é só a rota
            for nome in self.CADEIA_DE_USO[variante]:
                self.assertIn(nome, q, variante)

    def test_a_marca_se_le_uma_vez_e_o_canal_fica(self):
        for variante in ("pix-btg-fora", "pix-btg-conta"):
            q = {x["name"]: x for x in self.variante(variante)["queries"]}
            # a leitura da marca é uma só, por transação, e o `lancamentos` volta ao grão de antes com a marca
            self.assertIn("marca_da_transacao", q)
            self.assertEqual("transaction", q["marca_da_transacao"]["table"])
            self.assertEqual("lancamentos_marcados", q["lancamentos"]["from"])
            self.assertEqual("lancamentos_por_transacao", q["lancamentos_com_marca"]["from"])
            self.assertIn("marcaBruta", q["lancamentos"]["aggregate"]["groupBy"])
            self.assertIn("canalBruto", q["lancamentos"]["aggregate"]["groupBy"])
            self.assertIn("transaction_id", q["lancamentos_por_transacao"]["aggregate"]["groupBy"])
            self.assertIn({"query": "lancamentos_por_transacao", "column": "route_id"},
                          q["pernas_classificadas"]["filters"][0]["values"])

    def test_blocos_de_devolucao_do_jd_e_da_lerian(self):
        for nome in ("devolucao-pix-jd", "devolucao-pix-lerian"):
            texto = gerador.bloco(nome)
            self.assertTrue(texto.startswith("# bloco %s\n" % nome), nome)
            self.assertEqual("canal-coluna", gerador.BLOCOS[nome]["base"], nome)
            self.assertFalse(gerador.BLOCOS[nome]["canal"], nome)
            self.assertIn("documentação", texto, nome)
            self.assertIn("conferida sobre lançamentos reais", texto, nome)
        q = {x["name"]: x for x in yaml.safe_load(gerador.bloco("devolucao-pix-jd"))["queries"]}
        c = q["pix_jd_classificado"]["compute"][0]["case"]
        self.assertEqual("marcaJd", c["column"])
        self.assertEqual("refuse", c["otherwise"])
        self.assertEqual({"naoPix", "envio", "OUT"}, set(c["when"]))
        self.assertEqual({"constant": "fora"}, c["when"]["OUT"])
        q = {x["name"]: x for x in yaml.safe_load(gerador.bloco("devolucao-pix-lerian"))["queries"]}
        self.assertEqual({"field": "metadata.refund_id", "operator": "notNull"},
                         dict((k, v) for k, v in q["marca_da_transacao"]["filters"][1].items()))
        self.assertEqual([{"field": "marcaDo09", "operator": "nin", "values": ["devolucao"]}],
                         q["pix_lerian_classificado"]["filters"])
        self.assertNotIn("compute", q["pix_lerian_classificado"])

    MARCAS_DO_TRILHO = {"pix-btg-fora": ["marcaBruta"], "pix-btg-conta": ["marcaBruta"],
                        "pix-jd-fora": ["marcaFluxo", "marcaDirecao"], "pix-lerian-fora": ["marcaDevolucao"]}
    # As consultas que leem a marca por trilho: a do 09 (`<trilho>_do_09`) e a do USUREMOT (`uso_<trilho>_do_09`).
    CABECAS_DA_MARCA = {"pix-btg-fora": ["pix_btg_do_09", "uso_pix_btg_do_09"],
                        "pix-btg-conta": ["pix_btg_do_09", "uso_pix_btg_do_09"],
                        "pix-jd-fora": ["pix_jd_do_09", "uso_pix_jd_do_09"],
                        "pix-lerian-fora": ["pix_lerian_do_09", "uso_pix_lerian_do_09"]}
    # A leitura da marca crua e a consulta que a preenche: o único lugar em que um `case` lê `<coluna>Crua`.
    PREENCHEDORAS = ("lancamentos_marcados", "uso_marcado")

    def violacoes_da_marca(self, mapa, colunas, cabecas):
        """O que a estrutura do mapeamento montado diz sobre a leitura da marca, em toda consulta (junção, agregação e
        `running` incluídos: o avaliador de linhas não os avalia). A propriedade: a marca preenchida só é lida por um
        `case` em `produto`, na resposta do `09`, com `otherwise: refuse`, e só nas consultas `cabecas`; a crua só é
        lida na consulta que a preenche; nenhum `groupBy`, filtro ou medida usa a marca, salvo o `groupBy` de
        `lancamentos`, que volta ao grão de antes. Devolve uma lista de textos (vazia quando vale)."""
        crua = [c + "Crua" for c in colunas]
        marcas = set(colunas) | set(crua)
        achados = []
        for consulta in mapa["queries"]:
            nome = consulta["name"]
            if nome == "marca_da_transacao":
                continue
            for item in consulta.get("compute") or []:
                caso = item["case"]
                if caso.get("column") in marcas and not (nome in self.PREENCHEDORAS and caso["column"] in crua):
                    achados.append("%s: `case` em `%s`" % (nome, caso["column"]))
                respostas = list((caso.get("when") or {}).items())
                if isinstance(caso.get("otherwise"), dict):
                    respostas.append(("otherwise", caso["otherwise"]))
                for chave, resposta in respostas:
                    if isinstance(resposta, dict) and resposta.get("column") in marcas:
                        if not (nome in cabecas and caso.get("column") == "produto" and str(chave) == "09"
                                and caso.get("otherwise") == "refuse"):
                            achados.append("%s: lê `%s` fora do 09" % (nome, resposta["column"]))
            agregado = consulta.get("aggregate") or {}
            if nome != "lancamentos":
                achados += ["%s: `groupBy` em `%s`" % (nome, c) for c in agregado.get("groupBy") or [] if c in marcas]
            achados += ["%s: medida sobre `%s`" % (nome, m.get("of")) for m in agregado.get("measures") or []
                        if m.get("of") in marcas]
            achados += ["%s: filtro em `%s`" % (nome, f["field"]) for f in consulta.get("filters") or []
                        if f["field"] in marcas]
        return achados

    def test_marca_so_no_09(self):
        """A prova do isolamento nas quatro variantes de Pix, sobre o YAML montado (nunca uma cópia)."""
        for variante, colunas in self.MARCAS_DO_TRILHO.items():
            mapa = self.variante(variante)
            cabecas = self.CABECAS_DA_MARCA[variante]
            self.assertEqual([], self.violacoes_da_marca(mapa, colunas, cabecas), variante)
            # cada consulta do 09 lê cada marca uma vez, e nenhuma outra a lê
            lidas = sorted(c["name"] for c in mapa["queries"] for i in c.get("compute") or []
                           for r in (i["case"].get("when") or {}).values()
                           if isinstance(r, dict) and r.get("column") in colunas)
            self.assertEqual(sorted(cabecas * len(colunas)), lidas, variante)

    def test_o_isolamento_pega_a_leitura_da_marca_fora_do_09(self):
        """Os mutantes que a prova estrutural tem de ver: um `case` sobre a marca (o defeito de ler a marca em toda
        perna), um `groupBy`, um filtro e uma medida sobre ela, em consulta qualquer. O teste de antes só contava as
        respostas `{column: marca}` de um `case` em `produto` e passava com todos eles."""
        for variante, colunas in self.MARCAS_DO_TRILHO.items():
            cabecas = self.CABECAS_DA_MARCA[variante]
            marca = colunas[0]
            mutantes = {
                "case em partes_da_rota": ("partes_da_rota", lambda q: q.setdefault("compute", []).append(
                    {"as": "lidaEmTudo", "case": {"column": marca, "when": {"QUALQUER": {"constant": "x"}},
                                                  "otherwise": "refuse"}})),
                "resposta em partes": ("partes", lambda q: q.setdefault("compute", []).append(
                    {"as": "copiaDaMarca", "case": {"column": "produto", "when": {"01": {"column": marca}},
                                                    "otherwise": "refuse"}})),
                "groupBy em operacoes_por_mes": ("operacoes_por_mes", lambda q: q["aggregate"]["groupBy"].append(marca)),
                "filtro em operacoes_por_mes": ("operacoes_por_mes", lambda q: q.setdefault("filters", []).append(
                    {"field": marca, "operator": "nin", "values": ["x"]})),
                "medida em operacoes_por_mes": ("operacoes_por_mes", lambda q: q["aggregate"]["measures"].append(
                    {"as": "m", "fn": "count", "of": marca})),
            }
            for nome_do_mutante, (consulta, muda) in mutantes.items():
                mapa = self.variante(variante)
                muda([q for q in mapa["queries"] if q["name"] == consulta][0])
                self.assertNotEqual([], self.violacoes_da_marca(mapa, colunas, cabecas),
                                    "%s: o mutante '%s' passou" % (variante, nome_do_mutante))

        # comportamento, de A até a última consulta do bloco: nenhuma linha fora do 09 chega aos valores do trilho
        cadeias = {"pix-btg-fora": ["pix_btg_do_09", "pix_btg_classificado"],
                   "pix-btg-conta": ["pix_btg_do_09", "pix_btg_classificado"],
                   "pix-jd-fora": ["pix_jd_do_09", "pix_jd_marca", "pix_jd_classificado"],
                   "pix-lerian-fora": ["pix_lerian_do_09", "pix_lerian_classificado"]}
        recebidas = {"pix-btg-fora": [{}, {"marcaBruta": "CASHIN"}, {"marcaBruta": "REFUND_CASHIN"},
                                      {"marcaBruta": "CASHIN_RELEASE_CREDIT"}, {"marcaBruta": "CASHOUT"}],
                     "pix-jd-fora": [{}, {"marcaFluxo": "CASH_IN", "marcaDirecao": "IN"},
                                     {"marcaFluxo": "REFUND", "marcaDirecao": "IN"},
                                     {"marcaFluxo": "MED", "marcaDirecao": "OUT"},
                                     {"marcaFluxo": "CASH_OUT", "marcaDirecao": "OUT"}],
                     "pix-lerian-fora": [{}, {"marcaDevolucao": "devolucao"}]}
        recebidas["pix-btg-conta"] = recebidas["pix-btg-fora"]
        for variante, cadeia in cadeias.items():
            mapa = self.variante(variante)
            for produto in self.NAO_09:
                for marcas in recebidas[variante]:
                    linha = dict(marcas, produto=produto)
                    saida, recusas = avaliar(mapa, cadeia, [linha])
                    self.assertEqual([], recusas, "%s %s %s" % (variante, produto, marcas))
                    self.assertEqual([produto], [x["produto"] for x in saida], "%s %s %s" % (variante, produto, marcas))
        # as linhas do 09, como os blocos dizem
        jd = self.variante("pix-jd-fora")
        for fluxo, direcao, esperado in (("CASH_OUT", "OUT", "09"), ("P2P", "OUT", "09"), ("REFUND", "OUT", "fora"),
                                         ("MED", "OUT", "fora")):
            saida, recusas = avaliar(jd, cadeias["pix-jd-fora"], [{"produto": "09", "marcaFluxo": fluxo,
                                                                    "marcaDirecao": direcao}])
            self.assertEqual([], recusas, "%s %s" % (fluxo, direcao))
            self.assertEqual([esperado], [x["produto"] for x in saida], "%s %s" % (fluxo, direcao))
        for linha in ({"produto": "09", "marcaFluxo": "REFUND", "marcaDirecao": "IN"},
                      {"produto": "09", "marcaFluxo": "CASH_IN", "marcaDirecao": "IN"},
                      {"produto": "09"}, {"produto": "09", "marcaFluxo": "REFUND"}):
            saida, recusas = avaliar(jd, cadeias["pix-jd-fora"], [linha])
            self.assertEqual([], saida, str(linha))
            self.assertEqual(1, len(recusas), str(linha))
        lerian = self.variante("pix-lerian-fora")
        saida, recusas = avaliar(lerian, cadeias["pix-lerian-fora"], [{"produto": "09", "marcaDevolucao": "devolucao"}])
        self.assertEqual(([], []), (saida, recusas))
        saida, recusas = avaliar(lerian, cadeias["pix-lerian-fora"], [{"produto": "09"}])
        self.assertEqual(([], ["09"]), (recusas, [x["produto"] for x in saida]))


class MarcaNuncaAgrupa(unittest.TestCase):
    """O agrupamento do motor recusa chave de grupo sem valor, e a junção à esquerda deixa a marca vazia na transação
    sem documento (ou sem a chave). A marca crua nunca entra num `groupBy`: uma composição entre a junção e o
    agrupamento a preenche, com um `case` de `otherwise` constante."""

    PIX = {"pix-btg-fora": ["marcaBruta"], "pix-btg-conta": ["marcaBruta"],
           "pix-jd-fora": ["marcaFluxo", "marcaDirecao"], "pix-lerian-fora": ["marcaDevolucao"]}

    def variante(self, nome):
        v = VARIANTES[nome]
        return yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))

    def test_nenhum_group_by_usa_a_marca_crua(self):
        for variante, colunas in self.PIX.items():
            q = {x["name"]: x for x in self.variante(variante)["queries"]}
            crua = {c + "Crua" for c in colunas}
            marca = q["marca_da_transacao"]
            self.assertEqual(crua, {c["as"] for c in marca["compute"]} - {"transacaoDaMarca"}, variante)
            for consulta in q.values():
                agrupa = (consulta.get("aggregate") or {}).get("groupBy") or []
                self.assertEqual([], [c for c in agrupa if c in crua], "%s %s" % (variante, consulta["name"]))
                # a consulta que agrupa não junta a marca: ela lê a composição que a preencheu
                if set(agrupa) & set(colunas):
                    self.assertNotIn("join", consulta, "%s %s" % (variante, consulta["name"]))
                    anterior = q[consulta["from"]]
                    preenchidas = {c["as"]: c["case"] for c in anterior.get("compute") or []}
                    for coluna in colunas:
                        caso = preenchidas[coluna]
                        self.assertEqual({"constant": "semMarca"}, caso["otherwise"], variante)
                        self.assertEqual(coluna + "Crua", caso["column"], variante)
                    self.assertEqual("lancamentos_com_marca", anterior["from"], variante)
                    self.assertEqual("marca_da_transacao", q["lancamentos_com_marca"]["join"][0]["query"], variante)
                    self.assertNotIn("aggregate", q["lancamentos_com_marca"], variante)

    def test_linha_sem_marca_preenche_e_o_09_sem_marca_recusa(self):
        cadeias = {"pix-btg-fora": ["pix_btg_do_09", "pix_btg_classificado"],
                   "pix-btg-conta": ["pix_btg_do_09", "pix_btg_classificado"],
                   "pix-jd-fora": ["pix_jd_do_09", "pix_jd_marca", "pix_jd_classificado"],
                   "pix-lerian-fora": ["pix_lerian_do_09", "pix_lerian_classificado"]}
        for variante, colunas in self.PIX.items():
            mapa = self.variante(variante)
            for linha_crua in ({}, {c + "Crua": None for c in colunas}, {c + "Crua": "QUALQUER" for c in colunas}):
                preenchida, recusas = avaliar(mapa, ["lancamentos_marcados"], [dict(linha_crua, produto="01")])
                self.assertEqual([], recusas, variante)
                self.assertEqual(["semMarca"] * len(colunas), [preenchida[0][c] for c in colunas], variante)
                # fora do 09 a linha sem marca passa com o produto que tinha; no 09 ela recusa
                for produto, ficou in (("01", True), ("fora", True), ("09", False)):
                    saida, recusas = avaliar(mapa, ["lancamentos_marcados"] + cadeias[variante],
                                             [dict(linha_crua, produto=produto)])
                    if variante == "pix-lerian-fora" and produto == "09":
                        # a Lerian não marca o Pix enviado comum: sem marca é o 09 de sempre
                        self.assertEqual(([], [produto]), (recusas, [x["produto"] for x in saida]), variante)
                    elif ficou:
                        self.assertEqual(([], [produto]), (recusas, [x["produto"] for x in saida]), variante)
                    else:
                        self.assertEqual([], saida, variante)
                        self.assertEqual(1, len(recusas), variante)

    def test_marca_conhecida_passa_como_antes(self):
        mapa = self.variante("pix-btg-fora")
        saida, recusas = avaliar(mapa, ["lancamentos_marcados", "pix_btg_do_09", "pix_btg_classificado"],
                                 [{"produto": "09", "marcaBrutaCrua": "REFUND_CASHOUT"}])
        self.assertEqual(([], ["fora"]), (recusas, [x["produto"] for x in saida]))
        mapa = self.variante("pix-lerian-fora")
        saida, recusas = avaliar(mapa, ["lancamentos_marcados", "pix_lerian_do_09", "pix_lerian_classificado"],
                                 [{"produto": "09", "marcaDevolucaoCrua": "devolucao"}])
        self.assertEqual(([], []), (recusas, saida))


class UsoNaoDependeDaRotaDeOperacao(unittest.TestCase):
    """USUREMOT faz usuário o pagador de uma transação por uma perna `principal` de rota de produto (FC10). A perna
    sem rota de operação também conta: o crédito da ponte de uma transferência entre ledgers fica sem rota num ledger
    que não valida rotas, e as guardas já recusam a perna sem rota que não é de ponte de grupo. A perna com rota
    conta só quando o papel da rota de operação é `principal`: a transação só de tarifa, a recebida e a de rota
    `fora` não fazem ninguém usuário."""

    def consultas(self):
        return {x["name"]: x for x in yaml.safe_load(ler_referencia())["queries"]}

    def test_uso_lido_so_tira_a_rota_de_papel_nao_principal(self):
        filtros = self.consultas()["uso_lido"]["filters"]
        campos = [f["field"] for f in filtros]
        # nenhum filtro da rota da operação derruba a perna sem rota: só o `nin` do papel, que a mantém
        self.assertEqual(["nin"], [f["operator"] for f in filtros if f["field"] == "route_id"])
        # o resto do filtro fica: o crédito da perna de origem, a transação viva e a que não foi desfeita
        for campo in ("type", "tipoOrigem", "ladoOrigem", "situacao", "estornaDe", "estornadaPor", "balance_affected"):
            self.assertIn(campo, campos)

    def test_a_rota_da_ponte_nao_sai_da_lista_do_papel_nao_principal(self):
        # a ponte de um grupo entre ledgers leva a rota `fora` num ledger que valida rotas: sem esta exceção o
        # pagador sairia do USUREMOT só nesse modo, e noutro (sem rota na ponte) contaria
        q = self.consultas()
        rotas = q["rotas_sem_papel_principal"]
        self.assertIn({"field": "entity_id", "operator": "nin",
                       "values": [{"query": "rotas_de_ponte", "column": "route_id"}]}, rotas["filters"])
        ponte = q["rotas_de_ponte"]
        self.assertEqual("operation", ponte["table"])
        filtros = [(f["field"], f["operator"], f.get("values")) for f in ponte["filters"]]
        for esperado in (("grupo", "notNull", None), ("route_id", "notNull", None),
                         ("account_alias", "eq", ["@external/BRL"])):
            self.assertIn(esperado, filtros)

    def _uso_das_pernas(self, pernas, rotas):
        """As pernas que `uso_lido` mantém, com os filtros e as listas de valores do mapeamento de referência: cada
        `{query, column}` é lido da consulta que o nomeia (a lista de rotas lê `operationroute`; as pernas lêem
        `operation`). As linhas já trazem as colunas juntas; os filtros de data e de transação viva, que as linhas do
        teste cumprem todas, não são avaliados. Não é o motor: o motor roda no livro de ledger `usuremot-ponte`."""
        q = self.consultas()
        tabelas = {"operation": pernas, "operationroute": rotas}

        def passa(linha, f, valores):
            v = linha.get(f["field"])
            return {"notNull": lambda: v is not None, "isNull": lambda: v is None,
                    "eq": lambda: v == valores[0], "in": lambda: v in valores,
                    "nin": lambda: v is None or v not in valores}[f["operator"]]()

        def le(nome):
            consulta = q[nome]
            saida = tabelas[consulta["table"]]
            for f in consulta.get("filters") or []:
                if f["field"] in ("created_at", "deleted_at") or any(
                        isinstance(v, dict) and "parameter" in v for v in f.get("values") or []):
                    continue
                valores = []
                for v in f.get("values") or []:
                    if isinstance(v, dict) and "query" in v:
                        valores += [l.get(v["column"]) for l in le(v["query"])]
                    else:
                        valores.append(v)
                saida = [l for l in saida if passa(l, f, valores)]
            return saida

        return le("uso_lido")

    def test_o_pagador_da_ponte_conta_nos_dois_modos_do_ledger(self):
        # a transferência entre ledgers: a parte de origem tem o débito do pagador e o crédito da ponte. Num ledger que
        # valida rotas o crédito leva a rota `fora` da ponte; noutro, não leva rota. O pagador conta nos dois modos.
        # A exceção é da perna: a outra perna que usa a mesma rota de ponte (a devolução de Pix na rota da ponte) não conta.
        papeis = {"ponte": "fora", "devolucao": "fora", "cliente": "principal", "tarifa": "tarifa",
                  "ponte-principal": "principal"}
        rotas = [{"entity_id": r, "metadata.cadoc6209Papel": p} for r, p in papeis.items()]

        def perna(nome, rota, alias, grupo):
            return {"id": nome, "route_id": rota, "account_alias": alias, "grupo": grupo, "type": "CREDIT",
                    "balance_affected": True, "asset_code": "BRL", "situacao": "APPROVED", "estornaDe": None,
                    "estornadaPor": None, "tipoOrigem": "DEBIT", "ladoOrigem": "debit"}

        def mantidas(ponte_com_rota):
            ponte = "ponte" if ponte_com_rota else None
            pernas = [
                perna("ponte-g1", ponte, "@external/BRL", "g1"),
                # Pix recebido devolvido numa rota própria de papel `fora`: fora de grupo
                perna("devolucao", "devolucao", "@external/BRL", None),
                # a devolução na rota da ponte (o mesmo `fora`), fora de grupo, e a tarifa na mesma rota
                perna("devolucao-na-ponte", "ponte", "@external/BRL", None),
                perna("tarifa-na-ponte", "ponte", "tarifas", None),
                perna("tarifa", "tarifa", "tarifas", None),
                perna("cliente", "cliente", "@ana", None),
                # a rota da ponte de papel `principal` serve a ponte e a perna comum: as duas contam
                perna("ponte-principal-g2", "ponte-principal", "@external/BRL", "g2"),
                perna("comum-na-ponte-principal", "ponte-principal", "@ana", None),
            ]
            return sorted(l["id"] for l in self._uso_das_pernas(pernas, rotas))

        sem_ponte_principal = ["cliente", "comum-na-ponte-principal", "ponte-principal-g2"]
        validando, sem_rotas = mantidas(True), mantidas(False)
        # o crédito da ponte fica nos dois modos; a devolução de papel `fora` e a tarifa saem nos dois, também na rota
        # da ponte; a rota de ponte de papel `principal` não perde a perna comum
        self.assertEqual(sorted(["ponte-g1"] + sem_ponte_principal), validando)
        self.assertEqual(sorted(["ponte-g1"] + sem_ponte_principal), sem_rotas)

    def test_uso_lido_nao_tem_filtro_de_tipo_morto(self):
        # `type eq CREDIT` já implica qualquer `type nin [...]` sobre a mesma coluna: o `nin` nunca exclui linha
        filtros = [f for f in self.consultas()["uso_lido"]["filters"] if f["field"] == "type"]
        self.assertEqual([{"field": "type", "operator": "eq", "values": ["CREDIT"]}], filtros)

    def test_uso_lido_exclui_a_rota_de_operacao_sem_papel_principal(self):
        # o `nin` mantém a perna sem rota de operação (a ponte entre ledgers) e tira a de papel não principal;
        # o papel não entra no `groupBy`: o motor recusa agrupar por coluna que falta em alguma linha
        q = self.consultas()
        filtros = [f for f in q["uso_lido"]["filters"] if f["field"] == "route_id"]
        self.assertEqual([{"field": "route_id", "operator": "nin",
                           "values": [{"query": "rotas_sem_papel_principal", "column": "entity_id"}]}], filtros)
        self.assertNotIn("route_id", q["uso_lido"]["aggregate"]["groupBy"])
        rotas = q["rotas_sem_papel_principal"]
        self.assertEqual("operationroute", rotas["table"])
        self.assertEqual({"field": "metadata.cadoc6209Papel", "operator": "in",
                          "values": ["retencao", "tarifa", "fora"]}, rotas["filters"][0])

    def test_o_cotitular_do_usuremot_nao_tem_recusa_morta(self):
        # a leitura do CRM já guarda `related_parties.role eq PRIMARY_HOLDER` item a item (o motor separa a condição
        # de item da de documento em `splitByItem`, `engine/expand.go`): o `case` de papel só renomeia, e uma recusa
        # `otherwise: refuse` nunca dispararia
        q = self.consultas()
        for nome, coluna in (("vinculo_encerrado_antes", "related_parties._id"),
                             ("cotitular_por_conta", "account_id"), ("cotitular_por_conta", "related_parties.document")):
            casos = [c["case"] for c in q[nome]["compute"] if c["case"].get("when") == {"PRIMARY_HOLDER": {"column": coluna}}]
            self.assertEqual(1, len(casos), "%s %s" % (nome, coluna))
            self.assertEqual({"column": coluna}, casos[0]["otherwise"], "%s %s" % (nome, coluna))
        for nome in ("titulares_conjuntos", "vinculos_encerrados"):
            self.assertIn({"field": "related_parties.role", "operator": "eq", "values": ["PRIMARY_HOLDER"]},
                          q[nome]["filters"], nome)

    def test_o_produto_fora_continua_sem_usuario(self):
        mapa = yaml.safe_load(ler_referencia())
        for q in mapa["queries"]:
            if q["name"] == "uso_por_mes":
                del q["aggregate"]  # o avaliador não agrega: confere só o que a consulta deixa passar
        saida, recusas = avaliar(mapa, ["uso_por_mes"], [{"metadata.cadoc6209Produto": "fora"},
                                                          {"metadata.cadoc6209Produto": "09"}])
        self.assertEqual([], recusas)
        self.assertEqual(["09"], [x["produto"] for x in saida])



class DevolucaoPorReversao(unittest.TestCase):
    """A reversão do Midaz de um Pix recebido: o valor é o da perna principal, o canal é declarado e o titular
    debitado pela reversão é usuário do canal."""

    def variante(self, nome="pix-revert-conta"):
        v = VARIANTES[nome]
        return yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))

    def consultas(self, nome="pix-revert-conta"):
        return {x["name"]: x for x in self.variante(nome)["queries"]}

    def sem_agregado(self, nome, consulta):
        mapa = yaml.safe_load(yaml.safe_dump(self.variante(nome)))
        for q in mapa["queries"]:
            if q["name"] == consulta:
                q.pop("aggregate", None)
        return mapa

    def test_o_texto_diz_quando_a_geracao_recusa_o_canal_declarado(self):
        """O motor recusa o valor de fábrica só ao ler uma reversão (o domínio de `operacoes.canal`): num trimestre sem
        reversão a geração passa, e a lista de lacunas não o mostra. Todo texto diz isso, nenhum diz que a geração recusa
        sempre."""
        manual = MANUAL.read_text(encoding="utf-8")
        textos = {"o bloco": corrido(gerador.bloco("devolucao-pix-revert-conta")),
                  "o manual": " ".join(manual[manual.index("O canal da devolução é"):][:1200].split())}
        for onde, texto in textos.items():
            self.assertIn("só no trimestre que tem uma reversão", texto, onde)
            self.assertIn("lista de lacunas", texto, onde)
            self.assertNotIn("`%s`, a geração recusa, porque" % gerador.CANAL_A_DECLARAR, texto, onde)
            self.assertNotIn("enquanto o valor é esse, a geração recusa", texto, onde)

    def test_a_reversao_nao_le_o_canal_da_transacao(self):
        """O Midaz copia o `sub_type` do Pix recebido para a reversão (revert_transaction.go: `SubType = tran.SubType`).
        O canal da devolução é declarado no bloco, e um valor que a instituição não preencheu fica fora do domínio do
        campo `canal`: a geração o recusa ao ler uma reversão, até ela escrever o código."""
        for nome in ("pix-revert-conta", "lender-revert-conta"):
            q = self.consultas(nome)
            for n in ("devolucoes_pix_revertidas", "uso_revertidas"):
                colunas = [c for j in q[n]["join"] for c in j.get("columns", {}).values()]
                self.assertNotIn("sub_type", colunas, "%s %s" % (nome, n))
                self.assertNotIn("canalBruto", q[n]["aggregate"]["groupBy"], "%s %s" % (nome, n))
                self.assertEqual([], [c for c in q[n].get("compute") or []], "%s %s" % (nome, n))
            for n in ("devolucoes_pix_por_mes", "uso_revertidas_por_mes"):
                canal = [c for c in q[n]["compute"] if c["as"] == "canal"][0]["case"]
                self.assertNotIn(canal["column"], ("canalBruto", "canalCru"), "%s %s" % (nome, n))
                respostas = [canal["otherwise"]] + list(canal["when"].values())
                self.assertEqual([{"constant": gerador.CANAL_A_DECLARAR}], [dict(r) for r in respostas][:1], n)
                self.assertEqual(1, len(set(str(r) for r in respostas)), "%s %s: um só canal declarado" % (nome, n))
        self.assertNotIn(gerador.CANAL_A_DECLARAR, gerador.CODIGOS_DO_CANAL)
        # a linha que o motor já refusava (canalBruto vazio) agora passa pelo canal declarado
        mapa = self.sem_agregado("pix-revert-conta", "devolucoes_pix_por_mes")
        for linha in ({"papel": "principal"}, {"papel": "principal", "canalBruto": None},
                      {"papel": "principal", "canalBruto": "internet"}):
            saida, recusas = avaliar(mapa, ["devolucoes_pix_por_mes"], [linha])
            self.assertEqual([], recusas, str(linha))
            self.assertEqual([("09", gerador.CANAL_A_DECLARAR)], [(x["produto"], x["canal"]) for x in saida], str(linha))

    def test_o_valor_e_o_da_perna_principal(self):
        """Só a perna cuja rota de operação tem o papel `principal` conta: a perna de tarifa que a reversão devolve ao
        titular (a reversão inverte toda perna e guarda a rota de cada uma) fica fora."""
        q = self.consultas()
        self.assertEqual("devolucoes_pix_revertidas", q["devolucoes_pix_com_papel"]["from"])
        self.assertEqual([{"query": "papel_da_perna", "match": {"route_id": "rotaOperacao"}}],
                         [{"query": j["query"], "match": j["match"]} for j in q["devolucoes_pix_com_papel"]["join"]])
        self.assertNotIn("compute", q["devolucoes_pix_com_papel"])
        self.assertEqual(["mes", "route_id"], q["devolucoes_pix_revertidas"]["aggregate"]["groupBy"])
        self.assertIn({"query": "devolucoes_pix_revertidas", "column": "route_id"},
                      q["pernas_classificadas"]["filters"][0]["values"])
        self.assertEqual("devolucoes_pix_com_papel", q["devolucoes_pix_por_mes"]["from"])
        mapa = self.sem_agregado("pix-revert-conta", "devolucoes_pix_por_mes")
        for papel, esperado in (("principal", ["09"]), ("tarifa", []), ("retencao", []), ("fora", [])):
            saida, recusas = avaliar(mapa, ["devolucoes_pix_por_mes"], [{"papel": papel}])
            self.assertEqual([], recusas, papel)
            self.assertEqual(esperado, [x["produto"] for x in saida], papel)
        # papel que a lista não traz, ou perna sem papel (rota sem chave): a geração recusa
        for linha in ({"papel": "XYZ"}, {}, {"papel": None}):
            saida, recusas = avaliar(mapa, ["devolucoes_pix_por_mes"], [linha])
            self.assertEqual(([], [("devolucoes_pix_por_mes", "produto")]), (saida, recusas), str(linha))
        # a quantidade segue a transação: a conta soma as linhas que o filtro deixou passar
        medidas = {m["as"]: m for m in q["devolucoes_pix_por_mes"]["aggregate"]["measures"]}
        self.assertEqual({"as": "quantidadeDoMes", "fn": "sum", "of": "transacoes"}, medidas["quantidadeDoMes"])
        self.assertEqual({"as": "valorDoMes", "fn": "sum", "of": "valor"}, medidas["valorDoMes"])
        medidas = {m["as"]: m for m in q["devolucoes_pix_revertidas"]["aggregate"]["measures"]}
        self.assertEqual({"as": "transacoes", "fn": "countDistinct", "of": "transaction_id"}, medidas["transacoes"])

    def test_o_filtro_de_produto_age_e_nao_ha_composicao_so_de_constante(self):
        q = self.consultas()
        self.assertNotIn("devolucoes_pix_do_09", q)
        self.assertIn({"field": "produto", "operator": "nin", "values": ["fora"]}, q["devolucoes_pix_por_mes"]["filters"])
        produto = [c for c in q["devolucoes_pix_por_mes"]["compute"] if c["as"] == "produto"][0]["case"]
        # o filtro tira o que o `case` manda para `fora`: ele pode agir
        self.assertIn({"constant": "fora"}, produto["when"].values())
        self.assertEqual({"constant": "09"}, produto["when"]["principal"])

    def test_a_leitura_da_reversao_nao_tem_a_antijuncao(self):
        """A reversão não é desfeita por outra (o Midaz recusa reverter uma reversão): a anti-junção e o filtro
        `estornadaPor` não agem, e custam uma leitura."""
        q = self.consultas()
        for n in ("devolucoes_pix_revertidas", "uso_revertidas"):
            colunas = [c for j in q[n]["join"] for c in j.get("columns", {})]
            self.assertNotIn("estornadaPor", colunas, n)
            self.assertEqual(1, len([j for j in q[n]["join"] if j["table"] == "transaction"]), n)
            self.assertNotIn("estornadaPor", [f["field"] for f in q[n]["filters"]], n)

    def test_o_titular_debitado_pela_reversao_e_usuario(self):
        for nome in ("pix-revert-conta", "lender-revert-conta"):
            q = self.consultas(nome)
            leitura = q["uso_revertidas"]
            self.assertEqual("operation", leitura["table"])
            self.assertIn({"field": "estornaDe", "operator": "notNull"}, leitura["filters"], nome)
            self.assertNotIn({"field": "estornaDe", "operator": "isNull"}, leitura["filters"], nome)
            self.assertEqual(1, len([f for f in leitura["filters"] if f["field"] == "rotaTransacao"]), nome)
            # a perna é a de crédito principal da reversão, com a conta da perna de débito, como `uso_lido`
            ref = {x["name"]: x for x in yaml.safe_load(ler_referencia())["queries"]}["uso_lido"]
            for f in ref["filters"]:
                if f["field"] not in ("estornaDe", "estornadaPor"):
                    self.assertIn(f, leitura["filters"], nome)
            self.assertEqual(["contaCliente", "mes"], leitura["aggregate"]["groupBy"], nome)
            self.assertEqual("uso_revertidas", q["uso_revertidas_por_mes"]["from"], nome)
            self.assertEqual(["contaCliente", "canal", "mes"], q["uso_revertidas_por_mes"]["aggregate"]["groupBy"], nome)
            for correndo in q["uso_revertidas_por_mes"]["aggregate"]["running"]:
                self.assertEqual("uso_de_liberacoes", correndo["opening"]["query"], nome)
                self.assertEqual({"contaCliente": "account_id", "canal": "canal"}, correndo["opening"]["match"], nome)
            self.assertEqual("uso_revertidas_por_mes", q["aberturas_de_uso"]["from"], nome)
            self.assertEqual(["contaCliente", "canal"], q["aberturas_de_uso"]["aggregate"]["groupBy"], nome)
            for correndo in q["uso_com_liberacoes"]["aggregate"]["running"]:
                self.assertEqual("aberturas_de_uso", correndo["opening"]["query"], nome)
                self.assertEqual({"contaCliente": "contaCliente", "canal": "canal"}, correndo["opening"]["match"], nome)
            # a conta do titular debitado entra na lista das contas ativas, pelo mesmo `in` da leitura de uso
            entradas = q["contas_ativas"]["filters"][0]["values"]
            self.assertIn({"query": "uso_revertidas", "column": "contaCliente"}, entradas, nome)
            self.assertIn({"query": "uso_lido", "column": "contaCliente"}, entradas, nome)


class OpcoesDoMapeamento(unittest.TestCase):
    """A devolução de Pix pela reversão do Midaz e o canal do 03 de um TED que libera empréstimo."""

    def variante(self, nome):
        v = VARIANTES[nome]
        return yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))

    def test_devolucao_pix_revert_conta(self):
        nome = "devolucao-pix-revert-conta"
        texto = gerador.bloco(nome)
        self.assertTrue(texto.startswith("# bloco %s\n" % nome))
        self.assertEqual("canal-coluna", gerador.BLOCOS[nome]["base"])
        self.assertFalse(gerador.BLOCOS[nome]["canal"])
        self.assertNotIn("o cenário de homologação desta opção o executa", corrido(texto))
        q = {x["name"]: x for x in yaml.safe_load(texto)["queries"]}
        leitura = q["devolucoes_pix_revertidas"]
        self.assertEqual("operation", leitura["table"])
        filtros = leitura["filters"]
        # lê só a reversão (`estornaDe` preenchido), pela rota da TRANSAÇÃO, nunca pela rota da operação
        self.assertIn({"field": "estornaDe", "operator": "notNull"}, filtros)
        self.assertNotIn({"field": "estornaDe", "operator": "isNull"}, filtros)
        rotas = [f for f in filtros if f["field"] == "rotaTransacao"]
        self.assertEqual(1, len(rotas))
        self.assertEqual("in", rotas[0]["operator"])
        self.assertEqual(gerador.ROTAS_DE_PIX_RECEBIDO_DE_EXEMPLO, rotas[0]["values"])
        self.assertEqual([], [f for f in filtros if f["field"] == "route_id" and f["operator"] == "in"])
        # os outros filtros do `lancamentos` ficam, menos o da transação desfeita: uma reversão não é desfeita
        base = {x["name"]: x for x in yaml.safe_load(gerador.bloco("canal-coluna"))["queries"]}["lancamentos"]
        for f in base["filters"]:
            if f["field"] not in ("estornaDe", "estornadaPor"):
                self.assertIn(f, filtros)
        # nenhuma tabela de UUIDs num `case`
        for consulta in q.values():
            for item in consulta.get("compute") or []:
                for chave in (item["case"].get("when") or {}):
                    self.assertNotRegex(str(chave), gerador._UUID.pattern)
        # a união é a abertura: a cadeia da reversão abre com o 08 e `operacoes_com_liberacoes` abre com ela
        uniao = q["devolucoes_pix_por_mes"]["aggregate"]
        self.assertEqual(["canal", "produto", "mes"], uniao["groupBy"])
        for correndo in uniao["running"]:
            self.assertEqual("liberacoes_trimestre", correndo["opening"]["query"])
            self.assertEqual({"canal": "canal", "produto": "produto"}, correndo["opening"]["match"])
        self.assertEqual({"field": "mes", "operator": "eq", "values": [{"parameter": "dataBase"}]},
                         q["aberturas_do_trimestre"]["filters"][0])
        correndo = q["operacoes_com_liberacoes"]["aggregate"]["running"]
        self.assertEqual(2, len(correndo))
        for c in correndo:
            self.assertEqual("aberturas_do_trimestre", c["opening"]["query"])
            self.assertEqual({"canal": "canal", "produto": "produto"}, c["opening"]["match"])
        self.assertEqual("mes", q["operacoes_com_liberacoes"]["aggregate"]["groupBy"][-1])
        # a variante montada tem a abertura nova e as consultas novas, na ordem
        mapa = {x["name"]: x for x in self.variante("pix-revert-conta")["queries"]}
        self.assertEqual(
            ["devolucoes_pix_revertidas", "devolucoes_pix_com_papel", "devolucoes_pix_por_mes", "aberturas_do_trimestre",
             "uso_revertidas", "uso_revertidas_por_mes", "aberturas_de_uso"],
            [n for n in mapa if n.startswith(("devolucoes_pix", "aberturas", "uso_revertidas"))])

    def test_canal_do_03_so_no_03(self):
        mapa = self.variante("canal-do-03-99")
        q = {x["name"]: x for x in mapa["queries"]}
        texto = gerador.bloco("canal-do-03")
        self.assertTrue(texto.startswith("# bloco canal-do-03\n"))
        self.assertEqual("canal-coluna", gerador.BLOCOS["canal-do-03"]["base"])
        self.assertFalse(gerador.BLOCOS["canal-do-03"]["canal"])
        self.assertIn("O motor carrega e planeja este bloco; nenhum cenário de homologação o executa sobre "
                      "lançamentos", corrido(texto))
        self.assertNotIn("o cenário de homologação desta opção o executa", corrido(texto))
        # a chave do empréstimo só se lê nas linhas do 03; o resto do produto leva `naoTed`, o produto que não está
        # na lista recusa
        limite = [c for c in q["operacoes_com_canal"]["compute"] if c["as"] == "emprestimoDo03"][0]["case"]
        self.assertEqual("produto", limite["column"])
        self.assertEqual("refuse", limite["otherwise"])
        self.assertEqual({"column": "emprestimoDaRota"}, limite["when"]["03"])
        self.assertEqual({"constant": "naoTed"}, limite["when"]["09"])
        self.assertEqual({"01", "02", "03", "04", "06", "09", "10", "fora"}, set(limite["when"]))
        declarado = q["operacoes_com_canal_do_03"]["compute"][0]["case"]
        self.assertEqual("emprestimoDo03", declarado["column"])
        self.assertEqual("refuse", declarado["otherwise"])
        self.assertEqual({"constant": "99"}, declarado["when"]["bruto"])
        self.assertEqual({"constant": "99"}, declarado["when"]["liquido"])
        self.assertEqual({"column": "canalDoContrato"}, declarado["when"]["fora"])
        self.assertEqual({"column": "canalDoContrato"}, declarado["when"]["naoTed"])
        self.assertEqual("operacoes_com_canal_do_03", q["operacoes_por_mes"]["from"])
        self.assertEqual(["canal", "produto", "mes"], q["operacoes_por_mes"]["aggregate"]["groupBy"])
        self.assertNotIn("compute", q["operacoes_por_mes"])
        cadeia = ["operacoes_com_canal", "operacoes_com_canal_do_03"]
        # linhas de amostra: (produto, chave do empréstimo, canal cru da transação) -> canal
        for produto, chave, esperado in (("03", "bruto", "99"), ("03", "liquido", "99"), ("03", "fora", "03"),
                                         ("09", "bruto", "03"), ("01", "liquido", "03"), ("10", "bruto", "03")):
            linha = {"produto": produto, "emprestimoDaRota": chave, "canalBruto": "internet"}
            saida, recusas = avaliar(mapa, cadeia, [linha])
            self.assertEqual([], recusas, str(linha))
            self.assertEqual([esperado], [x["canal"] for x in saida], str(linha))
        # o produto `fora` sai no filtro de produto da cadeia; sem o filtro, a chave dele é `naoTed` e nada recusa
        saida, recusas = avaliar(mapa, cadeia, [{"produto": "fora", "emprestimoDaRota": "bruto", "canalBruto": "x"}])
        self.assertEqual(([], []), (saida, recusas))
        sem_filtro = yaml.safe_load(yaml.safe_dump(mapa))
        for consulta in sem_filtro["queries"]:
            if consulta["name"] == "operacoes_com_canal":
                del consulta["filters"]
                consulta["compute"] = [c for c in consulta["compute"] if c["as"] == "emprestimoDo03"]
        saida, recusas = avaliar(sem_filtro, ["operacoes_com_canal"],
                                 [{"produto": "fora", "emprestimoDaRota": "bruto"}])
        self.assertEqual([], recusas)
        self.assertEqual(["naoTed"], [x["emprestimoDo03"] for x in saida])
        # o canal cru que o bloco não lista recusa, o do 03 também
        for linha in ({"produto": "03", "emprestimoDaRota": "bruto", "canalBruto": "xyz"},
                      {"produto": "02", "emprestimoDaRota": "fora"}):
            saida, recusas = avaliar(mapa, cadeia, [linha])
            self.assertEqual([], saida, str(linha))
            self.assertEqual([("operacoes_com_canal", "canalDoContrato")], recusas, str(linha))
        # a chave do empréstimo que o `case` não lista recusa; o 08 não muda (outra cadeia)
        saida, recusas = avaliar(mapa, cadeia, [{"produto": "03", "emprestimoDaRota": "qq", "canalBruto": "app"}])
        self.assertEqual(([], [("operacoes_com_canal_do_03", "canal")]), (saida, recusas))
        self.assertEqual({"app": {"constant": "01"}, "internet": {"constant": "03"}},
                         [c for c in q["liberacoes_trimestre"]["compute"] if c["as"] == "canal"][0]["case"]["when"])


# A saída de reserva do manual: a cópia de outra empresa sem o TRANSOPA (a instituição o declara), com a guarda
# `lancamentos_sem_rota` ainda na cópia, junta a `uso_com_rota`. Cada forma do canal e as consultas que saem a mais nela.
FORMAS_DA_SAIDA_DE_RESERVA = {
    "sem-canal": (["conglomerado"], []),
    "coluna": (["canal-coluna", "conglomerado-canal-coluna"], []),
    "rota": (["canal-rota", "conglomerado-canal-rota"], []),
    "lender": (["canal-coluna", "canal-lender", "conglomerado-canal-lender"], []),
    "metadado": (["canal-metadado", "conglomerado-canal-metadado"], ["lancamentos", "lancamentos_com_canal"]),
}
SAEM_NA_SAIDA_DE_RESERVA = (
    "liberacoes_trimestre", "lancamentos_classificados", "partes_da_rota",
    "tarifas_em_emprestimo", "partes", "partes_por_produto", "operacoes_por_perna", "operacoes_por_mes",
    "operacoes_com_liberacoes", "operacoes_trimestre")


def copia_da_saida_de_reserva(forma):
    """O mapeamento da líder com a cópia `_b` editada como o manual manda na saída de reserva: sai o TRANSOPA e as
    guardas dele (e o `also` de `operacoes`), `lancamentos_sem_rota` fica e é junta a `uso_com_rota`."""
    blocos, a_mais = FORMAS_DA_SAIDA_DE_RESERVA[forma]
    texto = gerador.montar(ler_referencia(), blocos, RESPOSTAS_DO_CONGLOMERADO)
    consultas = gerador.consultas_do_texto(texto)
    for nome in SAEM_NA_SAIDA_DE_RESERVA + tuple(a_mais):
        corpo = consultas[nome + "_b"]
        assert texto.count(corpo) == 1, nome
        texto = texto.replace(corpo, "")
    ini = texto.index("    also:\n      - from: {query: operacoes_trimestre_b}")
    texto = texto[:ini] + texto[texto.index("  operacoesDeclaradas:", ini):]
    antigo = ("  - name: uso_com_rota_b\n    from: uso_lido_b\n    join:\n      - query: rotas_classificadas_b\n"
              "        match: {rotaTransacao: entity_id}\n")
    assert texto.count(antigo) == 1
    texto = texto.replace(antigo, antigo + "      - query: lancamentos_sem_rota_b\n        match: {mes: mes}\n")
    anterior = "  - name: uso_por_mes_b\n    from: uso_com_rota_b\n"
    assert texto.count(anterior) == 1
    return texto.replace(anterior, anterior + "    join:\n      - query: pernas_externas_sem_rota_b\n"
                                              "        match: {mes: mes}\n")


class ManualDaClassificacaoDoCanalEDoPix(unittest.TestCase):
    """Os textos do manual sobre a quem o 03 e o 09 contam, o participante indireto do Pix e a devolução enviada. Cada
    teste leu vermelho contra o manual de antes da correção."""

    def manual(self):
        return re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))

    def test_o_03_da_propria_instituicao_so_conta_a_favor_de_pessoa_nao_financeira(self):
        texto = self.manual()
        inicio = texto.index("- **TED.**")
        trecho = texto[inicio:texto.index("- **Boleto e tributo.**", inicio)]
        for parte in ("toda ordem que o cliente emite, qualquer que seja o beneficiário",
                      "a ordem da própria instituição só quando o beneficiário é pessoa física ou jurídica não financeira",
                      "FAQ 6.4.1, M p.30", "instituição financeira", "rota própria, com `fora` nas três chaves"):
            self.assertIn(parte, trecho)
        # A condição do beneficiário é só da ordem da própria instituição (M p.14 e p.18): a TED do cliente conta sempre.
        self.assertNotIn("as ordens dos clientes e as da própria instituição, mas só", trecho)
        self.assertNotIn("| TED enviada a pessoa física ou jurídica não financeira |", texto)
        self.assertIn("| TED enviada pelo cliente | `03` | `fora` |", texto)
        self.assertIn("| TED da própria instituição a pessoa física ou jurídica não financeira | `03` | `fora` |", texto)
        self.assertIn("| TED ou Pix de tesouraria para instituição financeira | `fora` | `fora` |", texto)
        self.assertIn("| Pagamento de obrigação da própria instituição a pessoa não financeira | `99` |", texto)

    def test_o_cheque_depositado_conta_no_02_e_o_pago_no_guiche_no_01(self):
        """Vermelho antes da correção: a linha do cheque dava `fora` ao produto do cheque depositado (a M p.18 o põe no
        02, e a referência o roteia 02/01), e o texto não dizia que a rota com operação `01` e a declaração da mesma
        operação em `intrabancariasDeclaradas` são um ou outro."""
        texto = self.manual()
        self.assertNotIn("| Cheque liquidado, sacado e acolhido na instituição |", texto)
        self.assertIn("| Cheque sacado na instituição e depositado nela | `02` | `01` |", texto)
        self.assertIn("| Cheque sacado na instituição e pago no guichê | `01` | `fora` |", texto)
        for linha in re.findall(r"^\| [^|]*[Cc]heque[^|]*\|[^|]*\|[^|]*\|", self.manual_em_linhas(), re.MULTILINE):
            if "depositado" in linha:
                self.assertIn("`02`", linha)
        inicio = texto.index("- **Pix Automático, cheque e estorno de tarifa.**")
        trecho = texto[inicio:texto.index("- **Benefício e contraprestação.**", inicio)]
        for parte in ("TRANSOPA 02 (M p.18)", "TRANSOPA 01 (M p.18)", "`intrabancariasDeclaradas`",
                      "É um ou outro, nunca os dois", "leitura nossa"):
            self.assertIn(parte, trecho)

    def manual_em_linhas(self):
        return MANUAL.read_text(encoding="utf-8")

    def test_o_acesso_atm_nao_manda_declarar_o_que_a_base_ja_le(self):
        """Vermelho antes da correção: o comentário do bloco, o manual, o motivo pendente do mapeamento e a lacuna do
        manual mandavam declarar em `operacoesDeclaradas` as operações do outro tipo de acesso do canal 06. A base já
        lê toda linha do canal 06 e lhe dá o código da instituição, e o declarado se soma ao lido: a operação lida
        e declarada de novo contava duas vezes."""
        textos = {nome: corrido(gerador.bloco(nome)) for nome in gerador.BLOCOS if "O acesso ATM sai do canal" in gerador.bloco(nome)}
        self.assertTrue(textos)
        textos["manual"] = self.manual()
        textos["mapeamento"] = corrido(ler_referencia())
        for nome, texto in textos.items():
            self.assertNotIn("tem mais de um tipo de acesso", texto, nome)
            self.assertIn("só as operações do canal 06 que a base não lê" if nome == "manual" else "a base não lê", texto, nome)
            self.assertIn("conta duas vezes", texto, nome)
        for nome in ("manual", *(n for n in textos if n.startswith("canal-"))):
            self.assertIn("lacuna declarada", textos[nome], nome)
            self.assertNotIn("pelo valor cru do canal, na consulta que lê o canal", textos[nome], nome)
        self.assertIn("canal 06 que ela não lê vão em `operacoesDeclaradas`", textos["manual"])

    def test_o_participante_indireto_do_pix_conta_o_proprio_pix(self):
        texto = self.manual()
        self.assertNotIn("| Pix de participante indireto |", texto)
        self.assertIn("| Pix que a instituição liquida para um participante indireto | `fora` | `fora` |", texto)
        inicio = texto.index("- **Pix e participante indireto.**")
        trecho = texto[inicio:texto.index("- **Devolução de Pix.**", inicio)]
        for parte in ("participante direto e liquida o Pix de um participante indireto", "dê a essas rotas `fora`",
                      "ela mesma participante indireto", "o Pix enviado dela conta no 09 e o saque via Pix no 10",
                      "o 09 e o 10 sairiam zero", "participante direto ou indireto do Pix"):
            self.assertIn(parte, trecho)
        self.assertNotIn("O manual não conta as operações dos participantes indiretos", texto)

    def test_a_devolucao_enviada_sem_rota_nem_bloco_conta_no_09(self):
        """O manual dizia que o padrão da devolução enviada é `fora`; a referência classifica pela rota, e a devolução
        lançada na rota do Pix enviado conta no 09."""
        texto = self.manual()
        self.assertNotIn("a devolução de Pix enviada (padrão `fora`)", texto)
        self.assertNotIn("e o padrão é `fora`: a devolução não entra no 09", texto)
        inicio = texto.index("### A devolução de Pix enviada")
        trecho = texto[inicio:texto.index("Cada trilho de Pix da Lerian grava", inicio)]
        for parte in ("A referência não tem regra própria para a devolução", "classifica pela rota da transação",
                      "conta no 09 como Pix enviado, e nada recusa", "O valor que recomendamos é `fora`"):
            self.assertIn(parte, trecho)
        # A seção de recomeço não pode dizer que a consulta volta com `fora` para a devolução enviada.
        self.assertNotIn("padrão (`fora`", texto)
        recomeco = texto[texto.index("**Volta ao valor padrão, sem aviso:**"):]
        recomeco = recomeco[:recomeco.index("Antes de aprovar")]
        self.assertIn("classifica a devolução enviada pela rota", recomeco)

    def test_a_tabela_tem_a_recarga_e_as_perguntas_do_banco_central(self):
        texto = self.manual()
        self.assertIn("| Recarga de telefone celular | `04` | `fora` |", texto)
        self.assertIn("| Compra com cartão no estabelecimento | `fora` | `fora` |", texto)
        inicio = texto.index("- **Recarga, cartão e Pix Automático.**")
        trecho = texto[inicio:texto.index("- **Boleto e tributo.**", inicio)]
        for parte in ("(M p.18)", "Dar `fora` à compra com cartão é leitura nossa", "O Pix Automático como Pix",
                      "`operacoesDeclaradas`", "FAQ 6.4.4, M p.31", "FAQ 6.4.11, M p.32", "FAQ 6.4.15, M p.32",
                      "FAQ 6.4.17, M p.33", "FAQ 6.4.18, M p.33", "FAQ 6.5.5, M p.34", "(M p.14)"):
            self.assertIn(parte, trecho)

    def test_a_devolucao_de_ted_do_jd_sai_pelo_bloco_e_nao_por_rota_propria(self):
        """O texto de antes mandava dar ao chargeback uma rota própria com `fora`; o TED JD não oferece essa rota, e o
        manual passou a trazer o bloco que lê `flow` (a prova do bloco está em `DevolucaoDeTed`)."""
        texto = self.manual()
        inicio = texto.index("- **TED.**")
        trecho = texto[inicio:texto.index("- **Recarga, cartão e Pix Automático.**", inicio)]
        for parte in ("O TED JD não tem rota própria", "`flow` igual a `REFUND`", "(leitura nossa"):
            self.assertIn(parte, trecho)
        self.assertNotIn("uma rota própria com `fora`", trecho)

    def test_o_cheque_depositado_conta_uma_vez_no_opeintra_01(self):
        """Vermelho contra o texto que deixava a rota de depósito `02`/`01` e a liquidação à parte `fora`/`01` juntas:
        o mesmo cheque contava duas vezes no OPEINTRA 01."""
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        inicio = texto.index("- **Pix Automático, cheque e estorno de tarifa.**")
        trecho = texto[inicio:texto.index("- **Benefício e contraprestação.**", inicio)]
        for parte in ("a rota de depósito do cliente leva a operação `fora`, e não `01`",
                      "o cheque conta uma vez só no OPEINTRA 01, pela liquidação"):
            self.assertIn(parte, trecho)

    def test_o_atm_autenticado_na_retaguarda_vai_ao_canal_atm(self):
        texto = self.manual()
        self.assertIn("| Pagamento ou depósito no ATM, autenticado na retaguarda | `06` |", texto)
        self.assertIn("A FAQ 6.4.15 (M p.32) é outro caso", texto)


class DevolucaoDeTed(unittest.TestCase):
    """A devolução da TED do TED JD (`metadata.flow` = `REFUND`) sai do 03, e a transação sem documento de metadata não
    recusa. Cada teste leu vermelho contra um bloco que deixava a devolução no 03."""
    CADEIA = ["ted_jd_do_03", "ted_jd_classificado"]
    FORMAS = {"ted-jd-fora": ("devolucao-ted-jd", "canal-coluna"),
              "ted-jd-fora-metadado": ("devolucao-ted-jd-metadado", "canal-metadado")}

    def mapa(self, variante):
        v = VARIANTES[variante]
        return yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))

    def test_a_devolucao_sai_do_03_e_a_transacao_sem_documento_nao_recusa(self):
        for variante, (bloco, base) in self.FORMAS.items():
            self.assertEqual(base, gerador.BLOCOS[bloco]["base"], bloco)
            mapa = self.mapa(variante)
            linhas = [
                # a TED enviada, com documento sem `flow` e sem documento: a etiqueta chega `semMarca`
                {"produto": "03", "marcaDevolucao": "semMarca"},
                {"produto": "03", "marcaDevolucao": None},
                {"produto": "03"},
                # o chargeback e o reembolso da TED (`flow` = `REFUND`): a etiqueta `devolucao`
                {"produto": "03", "marcaDevolucao": "devolucao"},
                # a etiqueta só vale no 03: um Pix, uma tarifa e um saque ficam como estão
                {"produto": "09", "marcaDevolucao": "devolucao"}, {"produto": "09", "marcaDevolucao": "semMarca"},
                {"produto": "fora", "marcaDevolucao": "devolucao"}, {"produto": "01", "marcaDevolucao": "devolucao"}]
            saida, recusas = avaliar(mapa, self.CADEIA, linhas)
            self.assertEqual([], recusas, variante)
            self.assertEqual(["03", "03", "03", "fora", "09", "09", "fora", "01"], [x["produto"] for x in saida], variante)

    def test_a_leitura_da_marca_guarda_so_o_refund(self):
        for variante, (bloco, _) in self.FORMAS.items():
            q = {x["name"]: x for x in self.mapa(variante)["queries"]}
            leitura = q["marca_da_transacao"]
            self.assertEqual("midaz_transaction_mongodb", leitura["dataSource"], variante)
            self.assertIn({"field": "metadata.flow", "operator": "eq", "values": ["REFUND"]}, leitura["filters"], variante)
            self.assertEqual("ted_jd_classificado", q["operacoes_por_perna"]["from"], variante)
            # o `case` do bloco não recusa: nenhuma resposta `refuse` nas duas composições do 03
            for nome in self.CADEIA:
                for calculo in q[nome]["compute"]:
                    self.assertNotEqual("refuse", calculo["case"]["otherwise"], (variante, nome))
            texto = corrido(gerador.bloco(bloco))
            self.assertIn("não recusa a geração", texto, bloco)
            self.assertIn("leitura nossa, do código do trilho", texto, bloco)
            self.assertNotIn("documentação do Midaz", texto, bloco)

    def test_o_livro_do_razao_roda_o_bloco_e_mistura_transacao_com_e_sem_documento(self):
        """O livro `ted-devolucao` roda o mapeamento montado com os dois blocos (o `binding.yaml` da pasta é a saída do
        gerador, byte a byte) sobre uma TED com documento de metadata, uma sem documento, o chargeback (`REFUND`,
        `OUT`) e o reembolso recebido (`REFUND`, `IN`); a TRANSOPA esperada tem o 03 sem o chargeback."""
        pasta = LEDGER / "ted-devolucao"
        esperado = gerador.montar(ler_referencia(), ["canal-coluna", "devolucao-ted-jd"], None)
        self.assertEqual(esperado, (pasta / "binding.yaml").read_text(encoding="utf-8"))
        livro = yaml.safe_load((pasta / "ledger.yaml").read_text(encoding="utf-8"))
        self.assertEqual("../../../tools/homologation/cadoc6209-ledger/ted-devolucao/binding.yaml", livro["mapping"])
        transacoes = {x["name"]: x for x in livro["ledger"]["transactions"]}
        self.assertNotIn("metadata", transacoes["TED sem metadata"])
        self.assertEqual({"flow": "CASH_OUT", "direction": "OUT"}, transacoes["TED com metadata"]["metadata"])
        self.assertEqual({"flow": "REFUND", "direction": "OUT"}, transacoes["Chargeback"]["metadata"])
        self.assertEqual({"flow": "REFUND", "direction": "IN"}, transacoes["Reembolso recebido"]["metadata"])
        transopa = (pasta / "expected" / "2027-03" / "TRANSOPA.TXT").read_bytes().decode("latin-1").split("\r\n")
        # 2 transações e 1.200,00 no 03 do canal 01 (a TED com documento 1.000,00 e a sem documento 200,00)
        self.assertEqual(["20271010304000000000002000000000120000"], [l for l in transopa[1:] if l])

    def test_o_manual_traz_a_devolucao_da_ted_e_a_rota_propria_saiu(self):
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        inicio = texto.index("- **TED.**")
        trecho = texto[inicio:texto.index("- **Recarga, cartão e Pix Automático.**", inicio)]
        self.assertNotIn("Dê a ela uma rota própria com `fora`", trecho)
        self.assertNotIn("o manual não traz bloco para a TED", trecho)
        self.assertNotIn("documentação do Midaz", trecho)
        for parte in ("devolucao-ted-jd", "`flow` igual a `REFUND`", "não tem rota própria", "do código do trilho",
                      "sem documento de metadata", "não recusa", "leitura nossa", "O que se corrige no rascunho"):
            self.assertIn(parte, trecho)


class DevolucaoDePixETedJuntos(unittest.TestCase):
    """O Pix JD e o TED JD num bloco só: o plano pede que toda devolução aprovada (`flow` = `REFUND`) saia da contagem
    de transferências em todas as formas, e os dois blocos separados não se montam juntos (os dois escrevem
    `lancamentos_por_transacao` e `operacoes_por_perna`). Cada teste leu vermelho contra um gerador sem o bloco."""
    CADEIA = ["pix_jd_do_09", "pix_jd_marca", "pix_jd_classificado", "pix_ted_jd_do_03", "pix_ted_jd_classificado"]
    FORMAS = {"pix-ted-jd-fora": ("devolucao-pix-ted-jd", "canal-coluna"),
              "pix-ted-jd-fora-metadado": ("devolucao-pix-ted-jd-metadado", "canal-metadado")}

    def mapa(self, variante):
        v = VARIANTES[variante]
        return yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))

    def test_o_bloco_junto_monta_e_os_dois_separados_continuam_recusados(self):
        for variante, (bloco, base) in self.FORMAS.items():
            self.assertEqual(base, gerador.BLOCOS[bloco]["base"], bloco)
            self.assertFalse(gerador.BLOCOS[bloco]["canal"], bloco)
        with self.assertRaises(ValueError):
            gerador.montar(ler_referencia(), ["canal-coluna", "devolucao-pix-jd", "devolucao-ted-jd"], None)

    def test_a_devolucao_do_pix_sai_do_09_e_a_da_ted_sai_do_03(self):
        for variante in self.FORMAS:
            mapa = self.mapa(variante)
            linhas = [
                {"produto": "09", "marcaFluxo": "CASH_OUT", "marcaDirecao": "OUT"},
                {"produto": "09", "marcaFluxo": "REFUND", "marcaDirecao": "OUT"},
                {"produto": "09", "marcaFluxo": "MED", "marcaDirecao": "OUT"},
                # a TED comum, a sem marca e a devolução da TED, com a direção que ela tiver
                {"produto": "03", "marcaFluxo": "semMarca", "marcaDirecao": "semMarca"},
                {"produto": "03", "marcaFluxo": "CASH_OUT", "marcaDirecao": "OUT"},
                {"produto": "03", "marcaFluxo": "REFUND", "marcaDirecao": "OUT"},
                {"produto": "03", "marcaFluxo": "REFUND", "marcaDirecao": "IN"},
                # a marca só vale no produto da cadeia dela
                {"produto": "01", "marcaFluxo": "REFUND", "marcaDirecao": "OUT"}]
            saida, recusas = avaliar(mapa, self.CADEIA, linhas)
            self.assertEqual([], recusas, variante)
            self.assertEqual(["09", "fora", "fora", "03", "03", "fora", "fora", "01"], [x["produto"] for x in saida],
                             variante)

    def test_o_09_com_valor_que_o_bloco_nao_lista_continua_recusando(self):
        for variante in self.FORMAS:
            saida, recusas = avaliar(self.mapa(variante), self.CADEIA,
                                     [{"produto": "09", "marcaFluxo": "semMarca", "marcaDirecao": "OUT"}])
            self.assertEqual(1, len(recusas), variante)

    def test_o_usuremot_segue_a_mesma_cadeia_e_as_marcas_se_leem_uma_vez(self):
        for variante, (bloco, _) in self.FORMAS.items():
            q = {x["name"]: x for x in self.mapa(variante)["queries"]}
            self.assertEqual("pix_ted_jd_classificado", q["operacoes_por_perna"]["from"], variante)
            self.assertEqual("uso_pix_ted_jd_classificado", q["uso_por_mes"]["from"], variante)
            self.assertEqual("pix_jd_classificado", q["pix_ted_jd_do_03"]["from"], variante)
            self.assertEqual("uso_pix_jd_classificado", q["uso_pix_ted_jd_do_03"]["from"], variante)
            self.assertEqual(1, [x["name"] for x in self.mapa(variante)["queries"]].count("marca_da_transacao"), variante)
            texto = corrido(gerador.bloco(bloco))
            for parte in ("Pix JD e TED JD juntos", "fora do 03", "não se monta junto com outro bloco de devolução"):
                self.assertIn(parte, texto, bloco)

    def test_o_manual_diz_quando_usar_o_bloco_junto(self):
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        inicio = texto.index("- **TED.**")
        trecho = texto[inicio:texto.index("- **Recarga, cartão e Pix Automático.**", inicio)]
        for parte in ("devolucao-pix-ted-jd", "devolucao-pix-ted-jd-metadado"):
            self.assertIn(parte, trecho)
        # a forma sem bloco (canal por rota, canal fixo, outro trilho de Pix) tem a correção à mão dita por inteiro
        rascunho = texto[texto.index("## O que se corrige no rascunho"):]
        rascunho = rascunho[:rascunho.index("## O que o Reporter confere")]
        for parte in ("`canal-rota`", "um só canal fixo", "Pix de outro trilho"):
            self.assertIn(parte, rascunho, parte)
        for parte in ("`quantidade`", "`valor`", "produto `03`"):
            self.assertIn(parte, rascunho, parte)
        # a prévia é a da condição do resto do manual, e nenhuma forma é mandada a uma consulta que a prévia recusa
        # ou que não existe nela (vermelho antes da correção: "prévia de `lancamentos` (com o Pix de outro trilho, a de
        # `lancamentos_por_transacao`)" mandava a forma por metadata a uma composição, RPT-0143, e a reversão de Pix a
        # uma consulta que ela não tem)
        self.assertNotIn("prévia de `lancamentos` (com o Pix de outro trilho", rascunho)
        self.assertIn("abra a prévia de `lancamentos`, ou de `lancamentos_por_transacao` quando o bloco do canal ou da "
                      "devolução faz de `lancamentos` uma composição (o cabeçalho do bloco diz)", rascunho)
        # o que a prévia traz por forma do canal: nenhuma forma ganha uma coluna de canal que não tem
        for parte in ("`canalBruto`", "a rota diz o canal", "não traz o canal"):
            self.assertIn(parte, rascunho, parte)
        # a subtração segue os blocos: toda devolução com `REFUND`, em qualquer direção, e o USUREMOT é dito
        self.assertIn("qualquer direção", rascunho)
        self.assertNotIn("direção `OUT` nesse canal", rascunho)
        self.assertIn("USUREMOT", rascunho)
        self.assertIn("o TED JD não se combina com `canal-rota`", rascunho)
        # o USUREMOT se corrige à mão em `usuarios.<canal>.<pessoa>.quantidade` (o motor aceita), e o manual não
        # afirma uma recusa que não existe (vermelho antes: "As linhas de `usuarios` não se corrigem à mão")
        plano = re.sub(r"\s+", " ", rascunho)
        self.assertNotIn("não se corrigem à mão", plano)
        self.assertNotIn("não muda o USUREMOT", plano)
        self.assertIn("`usuarios.<canal>.<pessoa>.quantidade`", plano)

    def test_a_correcao_a_mao_da_ted_nao_leva_a_rota_propria_da_devolucao(self):
        """Vermelho antes da correção: o caso 1 da correção à mão dizia que o trilho sem `flow` "não tem outra marca de
        devolução neste manual", e a seção da TED dá outra: a rota própria da devolução, com `fora`, cuja devolução
        nunca chega ao 03. O cliente com essa rota subtrairia do 03 uma linha que não a contém."""
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        rascunho = texto[texto.index("## O que se corrige no rascunho"):]
        rascunho = rascunho[:rascunho.index("## O que o Reporter confere")]
        self.assertNotIn("não tem outra marca de devolução", rascunho)
        self.assertNotIn("Essa lista é a única marca: o trilho", rascunho)
        self.assertIn("tem rota própria para a devolução, dê-lhe `fora` e não corrija", rascunho)
        # (a) o canal fixo é do mapeamento, não do contrato
        self.assertNotIn("o canal é o do contrato", rascunho)
        self.assertNotIn("fixo no contrato", rascunho)
        self.assertIn("o canal é o que o mapeamento fixa", rascunho)
        # (b) a lista do TED JD fica no que a linha do 03 contou, e "direção" não é a coluna da prévia
        self.assertIn("cuja perna de crédito a linha do 03 contou", rascunho)
        self.assertIn("não a coluna `direction` da prévia", rascunho)
        # (c) o 03 conta pernas de crédito: `linhas` das linhas com `direction` igual a `credit`, em toda forma
        self.assertIn("O 03 conta pernas de crédito", rascunho)
        self.assertIn("soma de `linhas` das linhas com `direction` igual a `credit`", rascunho)
        self.assertNotIn("Ela traz `transacoes`", rascunho)
        # (c2) só a perna de crédito de rota de operação de papel `principal` entra no 03; tarifa não
        self.assertIn("cuja rota de operação (`route_id`) tem papel `principal`", rascunho)
        # (a2) o vizinho da TED, fora da seção do rascunho, também não põe o canal fixo no contrato
        self.assertNotIn("canal no contrato", texto)
        # (d) o USUREMOT: de onde vem cada fato que a prévia não traz
        self.assertIn("a lista assinada traz, por devolução, a conta debitada e o tipo de pessoa dela", rascunho)
        # (e) a seção do Pix diz que o bloco junto muda também o 03 e o USUREMOT dele
        inicio = texto.index("Cada bloco de devolução de Pix lê a marca do trilho só nas linhas do produto 09")
        pix = texto[inicio:texto.index("Os blocos de devolução partem de `canal-coluna`", inicio)]
        self.assertIn("a perna da TED que ele tira do 03 sai também do USUREMOT", pix)

    @staticmethod
    def rascunho_corrido():
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        rascunho = texto[texto.index("## O que se corrige no rascunho"):]
        return texto, rascunho[:rascunho.index("## O que o Reporter confere")]

    def test_a_rota_propria_da_devolucao_vale_por_lancamento_e_nao_por_trilho(self):
        """Vermelho antes da correção: o manual dizia que o trilho com rota própria da devolução não corrige ("essa
        devolução não chega ao 03"), mas a rota se fixa em cada lançamento: a devolução lançada na rota de envio (antes
        de a rota existir, ou de um tipo que o trilho não separa) fica no 03 e precisa da correção à mão."""
        texto, rascunho = self.rascunho_corrido()
        self.assertNotIn("essa devolução não chega ao 03", rascunho)
        for parte in ("A regra vale por lançamento, não por trilho",
                      "a devolução lançada nela",
                      "A devolução lançada na rota de envio conta no 03 e se corrige à mão, mesmo no trilho que hoje "
                      "tem a rota própria",
                      "antes de a rota existir", "de um tipo que o trilho não separa"):
            self.assertIn(parte, rascunho, parte)
        # o caso 1 da correção à mão é por lançamento: o trilho sem `flow` lança na rota de envio, com ou sem rota
        # própria hoje (vermelho antes: "o trilho sem a marca `flow` e sem rota própria para a devolução")
        self.assertNotIn("sem rota própria para a devolução", rascunho)
        self.assertIn("a que o trilho sem a marca `flow` lança na rota de envio, com ou sem rota própria hoje", rascunho)
        # a lista assinada é a marca da devolução que ficou na rota de envio, não de todo trilho sem rota própria
        self.assertNotIn("a única marca da devolução no trilho sem `flow` e sem rota própria", rascunho)
        self.assertIn("a única marca da devolução lançada na rota de envio", rascunho)
        # o item da TED (fora da seção do rascunho) diz o mesmo: a exceção da rota própria é por lançamento
        inicio = texto.index("Onde o trilho permite uma rota própria para a devolução, use-a com `fora`.")
        ted = texto[inicio:texto.index("**Recarga, cartão e Pix Automático.**", inicio)]
        self.assertIn("lançada antes de a rota existir fica na rota de envio, conta no 03 e se corrige à mão", ted)
        fim = ted.index("Fica sem bloco a devolução de TED")
        self.assertIn("lançada na rota de envio conta no 03 e se corrige no rascunho", ted[fim:])
        self.assertIn("a lançada na rota própria, com `fora`, não conta", ted[fim:])
        # o item lista também o trilho sem `flow` com o canal em coluna ou na metadata (sem bloco: só o TED JD os tem)
        # e repete os dois casos por lançamento do rascunho (vermelho antes: só `canal-rota` e "lançada na rota de envio")
        self.assertIn("do trilho sem a marca `flow` (de quem usa o canal por rota, `canal-rota`, ou mantém o canal em "
                      "coluna ou na metadata", ted[fim:])
        self.assertIn("com ou sem rota própria hoje (a lançada antes de a rota existir, e a de um tipo que o trilho "
                      "não separa)", ted[fim:])

    def test_o_usuremot_a_mao_segue_o_criterio_dos_blocos(self):
        """Vermelho antes da correção: o manual mandava subtrair "as contas cuja única operação no canal no trimestre
        foi a devolução". No motor a conta é usuária só como pagadora (conta debitada, `tipoOrigem` DEBIT) da perna
        principal de uma transação de produto que não é `fora`, ou como conta de cliente creditada por liberação
        (binding: `uso_lido`, `uso_por_mes`, `uso_de_liberacoes`); a TED recebida tem pagadora externa e produto `fora`,
        e não faz o titular usuário. O titular de uma TED recebida e estornada ficava contado (+1)."""
        _, rascunho = self.rascunho_corrido()
        self.assertNotIn("cuja única operação no canal no trimestre foi a devolução", rascunho)
        self.assertNotIn("foi a única operação", rascunho)
        self.assertNotIn("o tipo de pessoa vem do cadastro da instituição", rascunho)
        for parte in ("que o USUREMOT contou e que nenhuma outra transação do trimestre no canal faz usuária",
                      "a conta de cliente que uma liberação de empréstimo credita",
                      "A TED recebida (pagadora externa, produto `fora`) não faz o titular usuário",
                      "conta de tipo `cliente` com titular no CRM",
                      "o tipo de pessoa é o do titular no CRM (`NATURAL_PERSON` é PF e `LEGAL_PERSON` é PJ)",
                      "os registros da própria instituição"):
            self.assertIn(parte, rascunho, parte)
        # o critério é o do mapeamento montado: o manual aponta "Quem a transação faz usuário" (o pagador, a ponte, o
        # papel `principal`), e soma a liberação e a reversão do bloco, sem limitar a reversão ao caso 3 (vermelho
        # antes: "(caso 3) monta o bloco de reversão"; "linha de uso" nomeava o tipo e a transação contada)
        for parte in ("está em \"Quem a transação faz usuário\" (a transação que não foi desfeita)",
                      "quando o mapeamento monta o bloco `devolucao-pix-revert-conta`, a conta que uma reversão dele "
                      "debita, sem conferir o produto",
                      "As devoluções da lista, e as que um bloco montado manda para `fora`, não fazem a conta usuária"):
            self.assertIn(parte, rascunho, parte)
        # o alvo do ponteiro: o rótulo e as cláusulas do papel `principal` e da perna sem rota (a ponte)
        alvo = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        for parte in ("**Quem a transação faz usuário.** A transação de produto contado faz usuário o pagador",
                      "quando a transação tem uma perna de crédito de rota de operação com papel `principal`",
                      "A perna sem rota de operação também conta: é a ponte de uma transferência entre ledgers"):
            self.assertIn(parte, alvo, parte)
        for parte in ("(caso 3) monta o bloco de reversão", "linha de uso", "linhas de uso"):
            self.assertNotIn(parte, rascunho, parte)
        # o critério do manual é o do binding: a leitura do uso e o filtro de produto existem como o manual os descreve
        mapa = {q["name"]: q for q in yaml.safe_load(ler_referencia())["queries"]}
        uso = mapa["uso_lido"]
        filtros = {f["field"]: f for f in uso["filters"]}
        self.assertEqual(["DEBIT"], filtros["tipoOrigem"]["values"])
        self.assertEqual(["CREDIT"], filtros["type"]["values"])
        self.assertEqual(["fora"], mapa["uso_por_mes"]["filters"][0]["values"])
        self.assertEqual("nin", mapa["uso_por_mes"]["filters"][0]["operator"])
        self.assertEqual(["principal"], mapa["uso_de_liberacoes"]["filters"][0]["values"])
        # a perna de crédito do uso é de rota com papel `principal`: o filtro tira as rotas sem esse papel
        self.assertEqual(("nin", [{"query": "rotas_sem_papel_principal", "column": "entity_id"}]),
                         (filtros["route_id"]["operator"], filtros["route_id"]["values"]))
        # a reversão do bloco `devolucao-pix-revert-conta` faz usuário sem conferir o produto: `uso_revertidas` não
        # lê `rotas_classificadas` nem calcula `produto`, e `aberturas_de_uso` a soma ao uso
        v = VARIANTES["pix-revert-conta"]
        montado = {q["name"]: q for q in yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))["queries"]}
        revertidas = montado["uso_revertidas"]
        self.assertNotIn("produto", [c["as"] for c in revertidas.get("compute", [])])
        self.assertNotIn("rotas_classificadas", [j.get("query") for j in revertidas.get("join", [])])
        self.assertEqual("uso_revertidas_por_mes", montado["aberturas_de_uso"]["from"])

    def test_a_subtracao_do_03_conta_as_pernas_principais_de_cada_transacao_da_lista(self):
        """Vermelho antes da correção: o 03 soma `linhas` de pernas, e a lista do TED JD traz transações; o manual não
        dizia quantas pernas subtrair por transação listada."""
        _, rascunho = self.rascunho_corrido()
        for parte in ("por transação da lista, as pernas de crédito de papel `principal` que a linha do 03 contou",
                      "uma só na devolução comum"):
            self.assertIn(parte, rascunho, parte)
        # uma frase só, com o papel `principal` e a `OVERDRAFT` que acompanha a perna; sem a regra repetida
        # (vermelho antes: três frases, a primeira sem o papel, e "e não uma por transação")
        for parte in ("e não uma por transação", "as pernas de crédito das devoluções do trimestre nesse canal",
                      "Subtraia, por transação"):
            self.assertNotIn(parte, rascunho, parte)
        self.assertEqual(1, rascunho.count("Quem aprova subtrai"))
        # a prévia só traz `transaction_id` em `lancamentos_por_transacao` (vermelho antes: "conte as pernas na prévia")
        self.assertNotIn("conte as pernas na prévia", rascunho)
        self.assertIn("as pernas por transação da lista vêm de `lancamentos_por_transacao`, que traz `transaction_id`; "
                      "com `lancamentos`, que não o traz, vêm da lista assinada ou dos registros da instituição", rascunho)
        self.assertIn("com a perna `OVERDRAFT` que acompanha cada uma", rascunho)

    def test_a_previa_diz_qual_rota_da_o_produto_e_agrupa_como_o_lancamentos(self):
        """Vermelho antes da correção: "A rota diz o produto" seguia duas colunas de rota sem dizer qual, e a lista de
        agrupamento deixava de fora `mes` e `direction`. `canalBruto` não é o valor cru: é o valor que o `case` lista,
        ou `semCanal` (a coluna vazia ou o valor não listado), em toda variante cuja prévia traz o canal."""
        _, rascunho = self.rascunho_corrido()
        self.assertNotIn("A rota diz o produto.", rascunho)
        self.assertNotIn("o valor cru da coluna", rascunho)
        for parte in ("por `mes`, `rotaTransacao`, `route_id`, `type` e `direction`",
                      "A rota da transação (`rotaTransacao`) diz o produto, e a rota da operação (`route_id`) diz o "
                      "papel da perna",
                      "`canalBruto`: o valor da coluna que o `case` lista, ou `semCanal`"):
            self.assertIn(parte, rascunho, parte)
        # a lista do manual é a do `lancamentos` do binding, e o canal da prévia é preenchido com `semCanal`
        ref = ler_referencia()
        grupo = {q["name"]: q for q in yaml.safe_load(ref)["queries"]}["lancamentos"]["aggregate"]["groupBy"]
        self.assertEqual(["mes", "rotaTransacao", "route_id", "type", "direction"], grupo)
        com_canal = 0
        for nome, v in VARIANTES.items():
            consultas = {q["name"]: q for q in yaml.safe_load(gerador.montar(ref, v["blocos"], v["respostas"]))["queries"]}
            previa = consultas[PreviaDoCliente.leitura_dos_lancamentos(consultas)]
            agrupa = previa["aggregate"]["groupBy"]
            self.assertEqual(set(grupo), set(agrupa) - {"canalBruto", "transaction_id"}, nome)
            # o manual diz: `canalBruto` só nas formas do canal na coluna, e `transaction_id` só em
            # `lancamentos_por_transacao`
            self.assertEqual("canal-coluna" in v["blocos"] or "canal-lender" in v["blocos"], "canalBruto" in agrupa, nome)
            self.assertEqual(previa["name"] == "lancamentos_por_transacao", "transaction_id" in agrupa, nome)
            if "canalBruto" in agrupa:
                com_canal += 1
                caso = [c for c in previa["compute"] if c["as"] == "canalBruto"][0]["case"]
                self.assertEqual({"constant": "semCanal"}, caso["otherwise"], nome)
                # o `case` mantém cada valor listado: o valor da coluna `canalCru`, não um código
                self.assertEqual("canalCru", caso["column"], nome)
                self.assertTrue(caso["when"], nome)
                for valor, destino in caso["when"].items():
                    self.assertEqual({"column": "canalCru"}, destino, "%s: %s" % (nome, valor))
        self.assertGreater(com_canal, 0)

    def test_o_manual_diz_que_o_bloco_de_ted_jd_junto_tambem_muda_o_03(self):
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        inicio = texto.index("Cada bloco de devolução de Pix lê a marca do trilho só nas linhas do produto 09")
        trecho = texto[inicio:texto.index("Os blocos de devolução partem de `canal-coluna`", inicio)]
        self.assertIn("devolucao-pix-ted-jd", trecho)
        self.assertIn("produto 03", trecho)
        self.assertNotIn("Cada bloco lê a marca do trilho só nas linhas do produto 09", texto)


class DevolucaoDePixNaFormaDoMetadado(unittest.TestCase):
    """Os blocos de devolução de Pix na forma por metadado do canal. A leitura por transação já existe nessa forma, e a
    marca entra junto com o canal: o que muda da forma da coluna é só a leitura; a cadeia de baixo e a do USUREMOT são
    as mesmas."""

    PARES = {"pix-btg-fora-metadado": ("pix-btg-fora", "devolucao-pix-btg-fora-metadado", ["marcaBruta"]),
             "pix-btg-conta-metadado": ("pix-btg-conta", "devolucao-pix-btg-conta-metadado", ["marcaBruta"]),
             "pix-jd-fora-metadado": ("pix-jd-fora", "devolucao-pix-jd-metadado", ["marcaFluxo", "marcaDirecao"]),
             "pix-lerian-fora-metadado": ("pix-lerian-fora", "devolucao-pix-lerian-metadado", ["marcaDevolucao"])}

    def consultas(self, nome):
        v = VARIANTES[nome]
        mapa = yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"], v["respostas"]))
        return {x["name"]: x for x in mapa["queries"]}

    def test_o_bloco_parte_do_canal_por_metadado_e_nao_liga_o_canal(self):
        for variante, (_, bloco, _) in self.PARES.items():
            self.assertEqual("canal-metadado", gerador.BLOCOS[bloco]["base"], bloco)
            self.assertFalse(gerador.BLOCOS[bloco]["canal"], bloco)
            self.assertTrue(gerador.bloco(bloco).startswith("# bloco %s\n" % bloco), bloco)
            texto = corrido(gerador.bloco(bloco))
            self.assertIn("parte do bloco `canal-metadado`", texto, bloco)
            self.assertNotIn("canal-coluna", texto, bloco)

    def test_a_marca_se_junta_com_o_canal_e_se_preenche_antes_de_agrupar(self):
        for variante, (_, _, colunas) in self.PARES.items():
            q = self.consultas(variante)
            crua = {c + "Crua" for c in colunas}
            self.assertEqual(["canal_da_transacao", "marca_da_transacao"],
                             [j["query"] for j in q["lancamentos_com_canal"]["join"]], variante)
            self.assertNotIn("aggregate", q["lancamentos_com_canal"], variante)
            lancamentos = q["lancamentos"]
            self.assertEqual("lancamentos_com_canal", lancamentos["from"], variante)
            preenchidas = {c["as"]: c["case"] for c in lancamentos["compute"]}
            for coluna in colunas:
                self.assertEqual({"constant": "semMarca"}, preenchidas[coluna]["otherwise"], variante)
                self.assertEqual(coluna + "Crua", preenchidas[coluna]["column"], variante)
                self.assertIn(coluna, lancamentos["aggregate"]["groupBy"], variante)
            self.assertEqual("canalCru", preenchidas["canalBruto"]["column"], variante)
            for consulta in q.values():
                agrupa = (consulta.get("aggregate") or {}).get("groupBy") or []
                self.assertEqual([], [c for c in agrupa if c in crua], "%s %s" % (variante, consulta["name"]))

    def test_o_uso_le_a_marca_por_transacao(self):
        for variante in self.PARES:
            q = self.consultas(variante)
            self.assertIn("transaction_id", q["uso_lido"]["aggregate"]["groupBy"], variante)
            self.assertIn("canalBruto", q["uso_lido"]["aggregate"]["groupBy"], variante)
            self.assertEqual(["rotas_classificadas", "marca_da_transacao"],
                             [j["query"] for j in q["uso_com_rota"]["join"]], variante)
            self.assertEqual("uso_lido", q["uso_com_rota"]["from"], variante)
            entradas = [v["query"] for v in q["marca_da_transacao"]["filters"][0]["values"]]
            # o motor recusa o filtro de uma leitura de tabela pelos valores de uma composição: só leituras de tabela
            self.assertEqual(["lancamentos_por_transacao", "uso_por_transacao"], entradas, variante)
            for nome in entradas:
                self.assertIn("table", q[nome], "%s %s" % (variante, nome))
                self.assertNotIn("from", q[nome], "%s %s" % (variante, nome))

    def test_a_leitura_por_transacao_do_canal_fica_como_estava(self):
        base = {x["name"]: x for x in yaml.safe_load(gerador.bloco("canal-metadado"))["queries"]}
        for variante in self.PARES:
            q = self.consultas(variante)
            for nome in ("lancamentos_por_transacao", "uso_por_transacao", "canal_da_transacao", "uso_com_canal",
                         "liberacoes_lidas", "pernas_classificadas"):
                self.assertEqual(base[nome], q[nome], "%s %s" % (variante, nome))

    def test_a_cadeia_de_baixo_e_a_da_forma_da_coluna(self):
        """A mesma marca, a mesma resposta: tudo de `<trilho>_do_09` ao USUREMOT é igual nas duas formas."""
        for variante, (da_coluna, _, _) in self.PARES.items():
            a, b = self.consultas(variante), self.consultas(da_coluna)
            comuns = [n for n in a if n.startswith("pix_") or n.startswith("uso_pix_")]
            self.assertTrue(comuns, variante)
            for nome in comuns + ["operacoes_por_perna", "uso_marcado", "uso_por_mes"]:
                self.assertEqual(b[nome], a[nome], "%s %s" % (variante, nome))
            self.assertEqual(sorted(n for n in b if n.startswith("pix_") or n.startswith("uso_pix_")), sorted(comuns))

    def test_a_linha_sem_marca_preenche(self):
        for variante, (_, _, colunas) in self.PARES.items():
            mapa = {"queries": list(self.consultas(variante).values())}
            for q in mapa["queries"]:
                q.pop("aggregate", None)
            for linha_crua in ({}, {c + "Crua": None for c in colunas}, {c + "Crua": "QUALQUER" for c in colunas}):
                saida, recusas = avaliar(mapa, ["lancamentos"], [dict(linha_crua, canalCru="app")])
                self.assertEqual([], recusas, variante)
                self.assertEqual(["semMarca"] * len(colunas), [saida[0][c] for c in colunas], variante)
                self.assertEqual("app", saida[0]["canalBruto"], variante)

    def test_a_marca_conhecida_chega_a_resposta_do_bloco(self):
        casos = {"pix-btg-fora-metadado": ("marcaBrutaCrua", "REFUND_CASHOUT", "fora"),
                 "pix-btg-conta-metadado": ("marcaBrutaCrua", "REFUND_CASHOUT", "09"),
                 "pix-lerian-fora-metadado": ("marcaDevolucaoCrua", "devolucao", None)}
        cadeias = {"pix-btg-fora-metadado": ["pix_btg_do_09", "pix_btg_classificado"],
                   "pix-btg-conta-metadado": ["pix_btg_do_09", "pix_btg_classificado"],
                   "pix-lerian-fora-metadado": ["pix_lerian_do_09", "pix_lerian_classificado"]}
        for variante, (coluna, valor, produto) in casos.items():
            mapa = {"queries": list(self.consultas(variante).values())}
            for q in mapa["queries"]:
                q.pop("aggregate", None)
            saida, recusas = avaliar(mapa, ["lancamentos"] + cadeias[variante],
                                     [{"produto": "09", "canalCru": "app", coluna: valor}])
            self.assertEqual([], recusas, variante)
            self.assertEqual([produto] if produto else [], [x["produto"] for x in saida], variante)


class Manual(unittest.TestCase):
    PADRAO = re.compile(r"^```yaml\n(# bloco (\S+)\n.*?)^```$", re.DOTALL | re.MULTILINE)

    def blocos_do_manual(self, texto):
        return [(m.group(2), m.group(1)) for m in self.PADRAO.finditer(texto)]

    def paragrafo_da_saida_de_reserva(self):
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        return texto[texto.index("**A saída de reserva.**"):texto.index("### As rotinas da implantação")]

    def test_a_conta_de_dependencias_da_saida_de_reserva_confere_com_a_cadeia(self):
        """Verde desde o começo: as contas do manual (33, 34, 37 e 39 dependências de `usuarios_trimestre`) são as
        da cadeia que o gerador monta."""
        paragrafo = self.paragrafo_da_saida_de_reserva()
        for forma, esperado in (("sem-canal", 33), ("coluna", 34), ("lender", 37), ("metadado", 39)):
            blocos, _ = FORMAS_DA_SAIDA_DE_RESERVA[forma]
            consultas = gerador.consultas_do_texto(gerador.montar(ler_referencia(), blocos[:-1], RESPOSTAS_DO_CONGLOMERADO)
                                                   if len(blocos) > 1 else ler_referencia())
            fecho = gerador._fecho(consultas, ["usuarios_trimestre"], gerador._GUARDAS_DA_LIDER)
            self.assertEqual(esperado, len(fecho) - 1, forma)
        self.assertIn("são 33 dependências na cópia sem canal, 34 na da coluna e na da rota, 37 na do Lender e 39",
                      paragrafo)

    def test_a_troca_que_o_lender_recusa_desfazer_tem_saida_com_mecanismo(self):
        """A saída da troca que o Lender recusa desfazer é uma correção à mão de `quantidade` e `valor` do 08 no
        rascunho, com o motivo na trilha de correções: o razão guarda a liberação e gerar de novo dá o mesmo 08."""
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        inicio = texto.index("A troca que o Lender recusa desfazer")
        trecho = texto[inicio:texto.index("### A folha de correções do 08", inicio)]
        for parte in ("correção à mão", "`quantidade` e `valor` do 08", "(`corrections`)", "O que se corrige no rascunho",
                      "lista de retificação"):
            self.assertIn(parte, trecho)
        self.assertNotIn("a saída é retificar o trimestre da liberação", trecho)
        self.assertIn("## O que se corrige no rascunho", texto)

    def test_a_saida_de_reserva_mantem_uma_guarda_de_perna_sem_rota(self):
        """A saída de reserva não pede mais uma conferência à mão na prévia (nenhuma consulta mantida mostra uma perna
        sem rota): ela manda manter `lancamentos_sem_rota` junta a `uso_com_rota` por `{mes: mes}`."""
        paragrafo = self.paragrafo_da_saida_de_reserva()
        self.assertNotIn("Confira por conta própria", paragrafo)
        self.assertNotIn("faz do pagador debitado um usuário", paragrafo)
        self.assertIn("saem as 10 do TRANSOPA e das guardas", paragrafo)
        saem = paragrafo.split("saem as 10", 1)[1].split("Na cópia do metadado", 1)[0]
        for nome in SAEM_NA_SAIDA_DE_RESERVA:
            self.assertIn("`%s`" % nome, saem)
        self.assertNotIn("`lancamentos_sem_rota`", saem)
        self.assertNotIn("`pernas_externas_sem_rota`", saem)
        self.assertIn("`uso_com_rota`", paragrafo)
        self.assertIn("`uso_por_mes`", paragrafo)
        self.assertIn("`pernas_externas_sem_rota`", paragrafo)
        self.assertIn("nenhuma das duas guardas entra nessa conta", paragrafo)
        for ausente in ("Procure esse caso", "não é esse caso", "Fica aberta"):
            self.assertNotIn(ausente, paragrafo)
        self.assertIn("{mes: mes}", paragrafo)
        self.assertNotIn("a devolução intrabancária simples do BTG, por exemplo", paragrafo)

    def test_a_instrucao_de_scheme_nomeia_as_leituras_que_leem_a_coluna(self):
        """A instrução `sub_type` -> `scheme` de todo bloco que a leva nomeia exatamente as consultas do bloco que leem
        `sub_type` (a do comentário e as que a frase lista): a leitura por transação dos blocos de devolução de Pix e a metadata da liberação na forma do Lender
        mudam a lista do bloco `canal-coluna`."""
        vistos = 0
        for nome in gerador.BLOCOS:
            texto = gerador.bloco(nome)
            if "troque `sub_type` por `scheme`" not in texto:
                continue
            vistos += 1
            plano = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*#", "", texto))
            clausula = plano.split("troque `sub_type` por `scheme` aqui, em ", 1)[1]
            clausula = re.split(r" \(|, e no bloco|\. ", clausula, 1)[0]
            nomeadas = set(re.findall(r"`(\w+)`", clausula))
            # o comentário fica em cima da consulta a que o "aqui" se refere
            nomeadas.add(re.search(r"^  - name: (\S+)", texto[texto.index("troque `sub_type`"):], re.M).group(1))
            consultas = {q["name"]: q for q in yaml.safe_load(texto)["queries"]}
            leem = {n for n, q in consultas.items() if re.search(r"\bsub_type\b", yaml.dump(q))}
            self.assertEqual(leem, nomeadas, nome)
        self.assertGreaterEqual(vistos, 7)

    def test_a_instrucao_de_scheme_da_montagem_nomeia_leituras_e_cases_reais(self):
        """Em toda montagem (`montar`) com `canal-coluna`, a instrução `sub_type` -> `scheme` nomeia as consultas que
        leem `sub_type` e, na lista de maiúsculas, exatamente os `case` do canal cru que a montagem tem: o
        `canal-do-03` troca `operacoes_por_mes` por `operacoes_com_canal`, e a forma do Lender lê a metadata na
        liberação (esses `case` valem os valores da metadata e não entram na lista de maiúsculas)."""
        import itertools

        def casos(o, achados):
            if isinstance(o, dict):
                if isinstance(o.get("case"), dict):
                    achados.add(o["case"].get("column"))
                for v in o.values():
                    casos(v, achados)
            elif isinstance(o, list):
                for v in o:
                    casos(v, achados)

        referencia = REFERENCIA.read_text(encoding="utf-8")
        pix = [None] + [n for n in gerador.BLOCOS if n.startswith("devolucao-pix-") and not n.endswith("-metadado")]
        for lender, devolucao, do_03 in itertools.product([False, True], pix, [False, True]):
            combo = ["canal-coluna"] + (["canal-lender"] if lender else []) + ([devolucao] if devolucao else []) + (
                ["canal-do-03"] if do_03 else [])
            texto = gerador.montar(referencia, combo)
            plano = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*#", "", texto))
            inicio = plano.index("troque `sub_type` por `scheme` aqui, em ")
            instrucao = plano[inicio:plano.index("O razão leva", inicio)]
            consultas = {q["name"]: q for q in yaml.safe_load(texto)["queries"]}
            leem = {n for n, q in consultas.items() if re.search(r"\bsub_type\b", yaml.dump(q))}
            troca = re.split(r"\. Escreva| e escreva", re.sub(r" \([^)]*\)", "", instrucao), 1)[0]
            nomeadas = set(re.findall(r"`(\w+)`", troca)) - {"sub_type", "scheme"}
            nomeadas.add(re.search(r"^  - name: (\S+)", texto[texto.index("troque `sub_type`"):], re.M).group(1))
            self.assertEqual(leem, nomeadas, combo)
            depois = re.split(r"[Ee]screva os valores em maiúscula", instrucao, 1)[1]
            lista = re.split(r"No de|valem os valores da metadata", depois, 1)[0]
            em_maiuscula = set(re.findall(r"`(\w+)`", lista)) - {"canal-coluna", "case"}
            existentes = set()
            for nome, consulta in consultas.items():
                achados = set()
                casos(consulta, achados)
                if achados & {"canalBruto", "canalCru"}:
                    existentes.add(nome)
            metadata = {"liberacoes_lidas", "liberacoes_trimestre", "uso_de_liberacoes"} if lender else set()
            self.assertEqual(existentes - metadata, em_maiuscula, combo)
            self.assertFalse(em_maiuscula & metadata, combo)

    def test_a_frase_do_que_a_copia_muda_cobre_toda_consulta_que_muda(self):
        """Toda consulta que um bloco `conglomerado-canal-*` muda em relação ao `conglomerado` é nomeada pela frase do
        manual sobre o que as cópias mudam (os nomes ou os prefixos que ela lista)."""
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        frase = texto[texto.index("Eles se diferenciam nas consultas"):texto.index("As outras consultas são as mesmas.")]
        nomes = set(re.findall(r"`(\w+)(\*)?`", frase))
        base = {q["name"]: q for q in yaml.safe_load(gerador.bloco("conglomerado"))["queries"]}
        mudadas = set()
        for nome in gerador.BLOCOS:
            if not nome.startswith("conglomerado-canal-"):
                continue
            for q in yaml.safe_load(gerador.bloco(nome))["queries"]:
                if q["name"] in base and q != base[q["name"]]:
                    mudadas.add(q["name"])
        for consulta in sorted(mudadas):
            sem_sufixo = consulta[:-2]
            # "as leituras dos lançamentos e das liberações" é prosa; o resto a frase lista entre crases
            cobre = sem_sufixo.startswith(("lancamentos", "liberacoes")) or any(
                sem_sufixo == n or (estrela and sem_sufixo.startswith(n)) for n, estrela in nomes)
            self.assertTrue(cobre, consulta)
        self.assertIn(("pernas_classificadas", ""), nomes)
        self.assertIn(("contas_ativas", ""), nomes)

    def test_blocos_do_manual_iguais_ao_gerador(self):
        texto = MANUAL.read_text(encoding="utf-8")
        achados = self.blocos_do_manual(texto)
        for nome, corpo in achados:
            self.assertEqual(gerador.bloco(nome), corpo, nome)
        # nenhuma linha `# bloco` fora de um bloco bem formado
        marcas = [l for l in texto.split("\n") if l.startswith("# bloco")]
        self.assertEqual(len(achados), len(marcas), "linha `# bloco` mal formada no manual")

    def test_manual_diz_o_efeito_da_devolucao_de_pix_no_usuremot(self):
        # os blocos de devolução de Pix tiram a perna do USUREMOT como a tiram do 09: o texto da pré-condição do Pix BTG
        # e o da seção da devolução dizem isso, e dizem que a rota própria faz o mesmo por conta do produto dela
        texto = self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8"))
        base = texto[texto.index("### Pix BTG: o que a rota precisa ter"):]
        base = corrido(base[:base.index("\n### ", 10)])
        self.assertIn("USUREMOT", base)
        self.assertIn("usuário", base)
        secao = texto[texto.index("### A devolução de Pix enviada"):]
        secao = corrido(secao[:secao.index("\n### ", 10)])
        self.assertIn("USUREMOT", secao)

    def test_manual_diz_do_saque_com_cartao_e_do_acesso_atm(self):
        """O saque em rede de outro dono sai do 01 (FAQ 6.4.21); o canal 06 é só a rede da instituição; o saque sobre o
        limite de crédito vai ao 08 (FAQ 6.4.6 e 6.4.7) e fica fora da função S (FAQ 5.1.1); o acesso ATM sai da
        consulta, e o valor de fábrica do 06 tem o nome que o gerador escreve."""
        texto = self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8"))

        def secao(titulo):
            base = texto[texto.index(titulo):]
            return re.sub(r"\s+", " ", base[:base.index("\n#", 10)])
        tabela = secao("### A tabela de classificação")
        self.assertIn("| Saque em espécie na rede da instituição | `01` | `fora` |", tabela)
        self.assertIn("| Saque com cartão em rede de outro dono ou internacional | `fora` | `fora` |", tabela)
        for citacao in ("FAQ 6.4.21", "FAQ 6.4.12", "FAQ 5.1.7", "FAQ 5.1.3", "FAQ 6.4.6 e 6.4.7", "FAQ 5.1.1",
                        "Banco24Horas", "Saque e Pague", "Rede 24h", "Plus e Cirrus"):
            self.assertIn(citacao, tabela, citacao)
        canal = secao("## Canal")
        self.assertIn("notas 4 e 5", canal)
        self.assertIn("FAQ 6.4.12", canal)
        self.assertIn("FAQ 6.4.21", canal)
        self.assertIn("`caixasEletronicos`", canal)
        self.assertIn(gerador.ACESSO_ATM_A_DECLARAR, canal)
        self.assertIn("`operacoes_trimestre`", canal)
        rotativo = secao("### O crédito rotativo e o Lender")
        for citacao in ("FAQ 6.4.6 e 6.4.7", "FAQ 6.4.12", "FAQ 5.1.1", "leitura nossa"):
            self.assertIn(citacao, rotativo, citacao)
        conta = secao("## Como o Reporter conta")
        self.assertIn("TRANSOPA 08 de um saque sobre o limite de crédito com cartão", conta)

    def test_manual_diz_como_escolher_o_canal_e_quando_vale_o_99(self):
        """Vermelho antes da correção: o manual não citava a FAQ 6.4.22, não dizia o que é 01, 03, 08, 04 e 02, não tinha
        a linha da Obs. da M p.17, a da operação agendada, a do terminal de retaguarda nem a rotina automática pela
        rota; e não dizia que a geração recusa o 99 com data de geração anterior a 01/04/2027 (M p.16, nota 1)."""
        texto = self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8"))

        def secao(titulo):
            base = texto[texto.index(titulo):]
            return re.sub(r"\s+", " ", base[:base.index("\n#", 10)])
        canal = secao("## Canal")
        for citacao in ("FAQ 6.4.22", "M p.33", "aplicativo", "navegador", "BaaS", "Open Finance", "M p.14",
                        "ASPB009", "M p.16", "nota 1", "recusa o 99", "01/04/2027", "31/03/2027", "pede o 05"):
            self.assertIn(citacao, canal, citacao)
        tabela = secao("### Que canal vale para cada fato")
        for linha in ("| O cliente usa o aplicativo da instituição | `01` |",
                      "| O cliente usa o site da instituição no navegador | `03` |",
                      "| API de parceiro: BaaS, iniciador, Open Finance | `08` |",
                      "| Correspondente que usa API | `04` |",
                      "| Operador da central de atendimento | `02` |",
                      "| Instituição sem canal de atendimento convencional | `99` |",
                      "| Operação agendada | o canal em que o cliente agendou |",
                      "| Rotina automática, como o envio de extrato | fora do TRANSOPA, pela rota |"):
            self.assertIn(linha, tabela, linha)
        for citacao in ("FAQ 6.4.22", "Obs. da M p.17", "IN 793", "rotinas sistêmicas", "terminal de retaguarda",
                        "M p.14", "FAQ 6.4.13", "FAQ 6.4.19", "produto `fora`", "Até 31/03/2027",
                        "recusa o 99", "nota 1"):
            self.assertIn(citacao, tabela, citacao)
        # O débito automático conta na OPEINTRA 08: `fora` nas três chaves o tiraria do arquivo sem recusa.
        self.assertNotIn("`fora` nas três chaves", tabela)
        self.assertIn("`08` para o débito automático", tabela)
        repasse = secao("### O canal do 03 da TED que libera um empréstimo")
        for citacao in ("forma do repasse", "o bloco não age nela", "FAQ 6.4.22", "leitura nossa"):
            self.assertIn(citacao, repasse, citacao)

    def test_o_comentario_do_canal_metadado_conta_linhas_por_grupo_de_perna(self):
        """Vermelho antes da correção: o comentário da leitura `lancamentos_por_transacao` dizia "Uma linha por
        transação" e o cabeçalho "até cerca de um milhão de transações", contra o texto do manual (uma linha por grupo
        de perna, no mínimo duas por transação, e o teto conta essas linhas)."""
        for nome in ("canal-metadado", "conglomerado-canal-metadado"):
            texto = corrido(gerador.bloco(nome) if nome == "canal-metadado" else gerador.bloco(nome))
            self.assertNotIn("Uma linha por transação: a metadata", texto, nome)
            self.assertNotIn("cerca de um milhão de transações", texto, nome)
            self.assertIn("grupo de perna", texto, nome)
            self.assertIn("75.000", texto, nome)

    def test_o_comentario_do_canal_da_transacao_nao_dimensiona_o_que_o_bloco_nao_le(self):
        """Vermelho antes da correção: a leitura `canal_da_transacao`, comum às quatro formas, dizia "no mínimo duas por
        transação" e "75.000 transações de duas pernas". Nos blocos do Lender `lancamentos` fica na forma da coluna e
        a leitura não tem esse grão, e ela é do Mongo: traz um documento por transação lida."""
        for nome in ("canal-lender", "conglomerado-canal-lender"):
            texto = corrido(gerador.bloco(nome))
            self.assertNotIn("75.000", texto, nome)
            self.assertNotIn("duas por transação", texto, nome)
        for nome in ("canal-metadado", "conglomerado-canal-metadado", "canal-lender", "conglomerado-canal-lender"):
            texto = corrido(gerador.bloco(nome))
            self.assertIn("Ela traz um documento por transação lida, e o teto de `midaz_transaction_mongodb` conta "
                          "esses documentos.", texto, nome)

    def test_a_instrucao_de_scheme_nao_nomeia_a_consulta_que_ela_comenta(self):
        """Vermelho antes da correção: a instrução, posta sobre a leitura da coluna, dizia "aqui, em `lancamentos`" e
        nomeava a mesma consulta duas vezes (o "aqui" e o nome)."""
        for nome in gerador.BLOCOS:
            texto = corrido(gerador.bloco(nome))
            self.assertIsNone(re.search(r"`scheme` aqui, em `lancamentos\w*`", texto), nome)

    def test_manual_diz_quem_entra_no_conglomerado_e_quem_envia(self):
        """Vermelho antes da correção: o manual dizia "todas as instituições do conglomerado" e "cada outra empresa",
        não dizia que só a líder envia nem que o CONGLOME só com o declarante é recusado, não tinha a lista "Antes
        do primeiro envio" e o mapeamento de referência falava de empresa. A rotina e a retificação não mandam o
        cliente rodar o conferidor da Lerian, que é ferramenta do pipeline do catálogo: o manual não o nomeia."""
        texto = self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8"))

        def secao(titulo):
            base = texto[texto.index(titulo):]
            return re.sub(r"\s+", " ", base[:base.index("\n## ", 10)])
        cong = secao("## Conglomerado")
        for citacao in ("autorizadas a funcionar pelo Banco Central", "M p.6, nota 2",
                        "não entra em `participantes` e não ganha cópia das consultas", "Só a líder envia",
                        "M p.25, item 4", "não assinam nem enviam o 6209", "operador do STA é representante da líder",
                        "item 5", "Fora de conglomerado, declare `participantes` vazio", "M p.6, nota 1",
                        "as instituições listadas em `participantes`", "quem aprova", "`origem`"):
            self.assertIn(citacao, cong, citacao)
        self.assertNotIn("todas as instituições do conglomerado", cong)
        self.assertNotIn("cada outra empresa", cong)
        rotina = secao("### A rotina de cada trimestre")
        for citacao in ("3. Gere. O identificador é o da própria instituição autorizada, nunca o do liquidante",
                        "Escreva em `dataGeracao` a data do envio: os oito cabeçalhos a levam",
                        "confira se as rotas e as fontes cobrem o que a instituição opera"):
            self.assertIn(citacao, rotina, citacao)
        for citacao in ("A cópia a enviar é o `BACEN.ZIP` inteiro", "O CONTATOS leva os contatos de hoje",
                        "já com a correção que a retificação faz", "M p.26, 4.1"):
            self.assertIn(citacao, secao("## Retificação"), citacao)
        inteiro = texto.lower()
        for ausente in ("conferidor", "bcb6209_conferencia", "onde obter"):
            self.assertNotIn(ausente, inteiro, ausente)
        antes = secao("### Antes do primeiro envio")
        for citacao in ("M p.25, item 5", "Sisbacen", "VCRD3001", "M p.27", "M p.28", "M p.37",
                        "estatisticas.spb@bcb.gov.br", "suporte.ti@bcb.gov.br", "não envie o 6209"):
            self.assertIn(citacao, antes, citacao)

    def secao_do_manual(self, titulo, nivel="## "):
        texto = self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8"))
        base = texto[texto.index(titulo):]
        return re.sub(r"\s+", " ", base[:base.index("\n" + nivel, 10)])

    def test_a_retificacao_ensina_o_que_a_base_de_hoje_nao_devolve(self):
        """Vermelho antes da correção: a linha aceita que sumiu do rascunho não tinha caminho (a correção do rascunho
        não cria linha), o desfazimento entre o fim do trimestre e a geração era tratado como linha a repor, e o
        mapeamento que se edita se chamava de cópia guardada."""
        retificacao = self.secao_do_manual("## Retificação")
        bullet = retificacao[retificacao.index("**Gerar de novo lê a base de hoje.**"):
                             retificacao.index("**Reclassificar uma rota**")]
        for parte in ("sumiu do rascunho", "a correção do rascunho não a cria", "`operacoesDeclaradas`",
                      "`intrabancariasDeclaradas`", "`usuariosDeclarados`", "só na chave que a base não lê mais",
                      "o declarado se soma"):
            self.assertIn(parte, bullet, parte)
        self.assertNotIn("a cópia guardada do mapeamento, escreva", bullet)
        self.assertNotIn("entre o fim do trimestre e a geração (leitura nossa)", retificacao)
        for parte in ("antes da entrega tira a transação do trimestre", "consulta de lançamentos tardios",
                      "gere de novo antes de enviar", "o número aceito fica"):
            self.assertIn(parte, bullet, parte)
        lista = self.secao_do_manual("### A lista de retificação", "### ")
        self.assertIn("sumiu do rascunho", lista)

    def test_a_variante_so_manda_copiar_do_arquivo_aceito_numa_retificacao(self):
        """Vermelho antes da correção: a variante mandava copiar o CONGLOME, o ESTATCRT e o ESTATATM do arquivo
        aceito em todo trimestre, e o 1T2027 (primeira entrega) não tem arquivo aceito."""
        variante = self.secao_do_manual("### A variante de tabela", "### ")
        for parte in ("Num trimestre que o Banco Central já aceitou (retificação), copie o CONGLOME",
                      "Num trimestre que vai pela primeira vez, como o 1T2027, esses conjuntos ficam como o "
                      "mapeamento os tem", "Em `contatos`, escreva os contatos atuais", "`institution` fica como o "
                      "mapeamento o tem"):
            self.assertIn(parte, variante, parte)
        self.assertNotIn("Em cada trimestre, copie o CONGLOME", variante)

    def test_o_1t2027_pergunta_desde_quando_o_razao_tem_tudo(self):
        """Vermelho antes da correção: a conferência lia o primeiro `created_at` de cada organização, que não vê um
        Lender que começa em fevereiro dentro de uma organização que já operava."""
        item = self.secao_do_manual("- **O 1T2027 leva janeiro, fevereiro e março**", "- **Lembrete:**")
        self.assertNotIn("primeiro `created_at` de cada organização", item)
        for parte in ("desde que dia toda operação da instituição, e a do Lender, está no Midaz",
                      "2027-02", "e nenhuma em janeiro",
                      "Se a instituição só começou a operar nessa data, o arquivo está certo"):
            self.assertIn(parte, item, parte)

    def test_a_conferencia_de_janeiro_agrupa_pela_rota_de_transacao(self):
        """Vermelho antes da correção: a conferência copiava `lancamentos_de_tarifa` agrupada por [mes, route_id], e
        esse `route_id` é a rota de OPERAÇÃO, que vários produtos dividem: um produto que operou em janeiro fora do
        Midaz passava, porque outro produto usou a mesma rota de operação em janeiro. O produto fica na rota de
        transação, que `lancamentos` (ou `lancamentos_por_transacao`) traz como `rotaTransacao`."""
        item = self.secao_do_manual("- **O 1T2027 leva janeiro, fevereiro e março**", "- **Lembrete:**")
        self.assertNotIn("[mes, route_id]", item)
        self.assertNotIn("lancamentos_de_tarifa", item)
        for parte in ("[mes, rotaTransacao]", "`lancamentos_por_transacao`", "faz de `lancamentos` uma composição",
                      "rota de transação", "2027-02"):
            self.assertIn(parte, item, parte)
        # a leitura que ela manda copiar existe, lê uma tabela e traz o mês e a rota de transação, em toda variante
        for nome, v in VARIANTES.items():
            consultas = {q["name"]: q for q in yaml.safe_load(gerador.montar(ler_referencia(), v["blocos"],
                                                                             v["respostas"]))["queries"]}
            leitura = PreviaDoCliente.leitura_dos_lancamentos(consultas)
            self.assertIn(leitura, consultas, nome)
            self.assertTrue(PreviaDoCliente.le_uma_tabela(consultas[leitura]), nome)
            agrupa = consultas[leitura]["aggregate"]["groupBy"]
            self.assertIn("mes", agrupa, nome)
            self.assertIn("rotaTransacao", agrupa, nome)

    def test_o_mapeamento_e_os_blocos_dizem_instituicao_autorizada(self):
        """Vermelho antes da correção: o comentário dos blocos da cópia dizia "outra empresa do conglomerado"."""
        for nome in gerador.BLOCOS:
            if nome.startswith("conglomerado"):
                texto = corrido(gerador.bloco(nome))
                self.assertNotIn("outra empresa do conglomerado", texto, nome)
                self.assertIn("instituição autorizada do conglomerado, listada em `participantes`", texto, nome)

    def test_manual_nao_promete_pergunta_aberta_e_cobre_o_operador_sta_e_o_envio(self):
        """Vermelho antes da correção: o manual dizia que a dúvida do cartão pré-pago estava aberta com o Banco
        Central (nenhum e-mail a fez), não trazia o cadastro do operador na PSTA300 nem a janela de manutenção do STA,
        e não dizia que aprovar não envia, nem que o trimestre só é entregue com o resultado importado."""
        cartoes = self.secao_do_manual("### ESTATCRT: o que se conta", "### ")
        self.assertNotIn("aberta com o Banco Central", cartoes)
        self.assertIn("não tem regra a mais sobre esse cartão", cartoes)
        antes = self.secao_do_manual("### Antes do primeiro envio", "## ")
        for parte in ("PSTA300", "janela de manutenção", "máster", "Não deixe o envio para essas horas"):
            self.assertIn(parte, antes, parte)
        prazos = self.secao_do_manual("## Quem entrega e quando")
        for parte in ("Aprovar não envia", "ASPB009", "não quer dizer enviado", "sem erro"):
            self.assertIn(parte, prazos, parte)
        self.assertIn("Lei 13.506/2017", prazos)
        self.assertIn("art. 3º, IV e V", prazos)
        self.assertIn("art. 5º", prazos)
        self.assertNotIn("e este texto não afirma nenhuma", prazos)

    def test_manual_nao_manda_o_resultado_do_6209_para_a_rota_de_resultados(self):
        """Vermelho antes da correção: o manual mandava importar o resultado do Banco Central em
        `POST /v1/regulatory/results`, rota que casa cada linha por um id de evento gerado; o 6209 não gera id, e toda
        linha voltaria como desconhecida. O envio é pelo STA; o resultado do Banco Central se registra no filing aprovado pela ação por filing."""
        texto = MANUAL.read_text(encoding="utf-8")
        plano = re.sub(r"\s+", " ", self.PADRAO.sub("", texto))
        for proibido in ("regulatory/results", "rota de resultado do regulador", "importa esse resultado",
                         "importe o resultado"):
            self.assertNotIn(proibido, plano, proibido)
        prazos = self.secao_do_manual("## Quem entrega e quando")
        item = prazos[prazos.index("**Aprovar não envia.**"):]
        item = item[:item.index("- **", 10)]
        for parte in ("pelo STA", "fora do Reporter", "Registrar o resultado do regulador",
                      "protocolo do STA", "arquivo de resposta", "sem erro", PRAZO_DO_TRIMESTRE, "guarda o arquivo de resposta com a aprovação",
                      "único controle"):
            self.assertIn(parte, item, parte)
        # o `filing` em inglês sai da prosa, e o "único controle" vem depois da conferência a que se refere
        self.assertNotIn("filing", item)
        self.assertGreater(item.index("único controle"), item.index("arquivo de resposta do Banco Central"))
        self.assertGreater(item.index("único controle"), item.index("Registrar o resultado do regulador"))
        passo = plano[plano.index("Aprove, baixe e envie o `BACEN.ZIP`"):]
        passo = passo[:passo.index(" ## ")]
        self.assertIn("arquivo de resposta", passo)
        self.assertIn(PRAZO_DO_TRIMESTRE, passo)
        self.assertIn("Registrar o resultado do regulador", passo)
        self.assertNotIn("não grava esse resultado", plano)
        self.assertNotIn("não grava o resultado do Banco Central", plano)
        retif = plano[plano.index("O envio é pelo STA, fora do Reporter. O resultado"):][:850]
        self.assertIn("Registrar o resultado do regulador", retif)

    def test_manual_nao_crava_30_04_nas_instrucoes_gerais(self):
        """Vermelho antes da correção: três instruções gerais diziam "até 30/04", mas o prazo é o último dia útil do
        mês seguinte ao trimestre (30/04/2027 só no 1T2027), e a retificação de 2023 a 2026 corre até 30/07/2027."""
        plano = re.sub(r"\s+", " ", self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8")))
        self.assertEqual([], re.findall(r"até 30/04(?!/2027)", plano))
        self.assertEqual(2, plano.count(PRAZO_DO_TRIMESTRE))

    def test_manual_manda_registrar_a_recusa_antes_de_gerar_de_novo(self):
        """Vermelho antes da correção: "Quando o Banco Central recusa" mandava gerar o mesmo trimestre de novo sem
        registrar a recusa. O aviso `trimestre-ja-entregue` lê `result: accepted, fallback: approved`; o recuo para
        aprovado vale só quando nenhuma entrega ao alcance tem resultado registrado
        (`regulatory-filing-facts.go`, `answer.WithResult`). Sem a recusa registrada, a geração nova mostra "Já existe
        uma entrega deste trimestre" e o passo 4 manda seguir só numa retificação."""
        secao = self.secao_do_manual("### Quando o Banco Central recusa", nivel="## ")
        # ler o status e o arquivo de resposta, registrar, corrigir, gerar de novo, nessa ordem
        ordem = ["1. **Leia o status do envio e o arquivo de resposta do STA.**", "2. **Registre a recusa antes de gerar de novo.**",
                 "3. **Corrija a base ou o mapeamento.**", "4. **Gere de novo o mesmo trimestre.**"]
        posicoes = [secao.index(o) for o in ordem]
        passos = secao[posicoes[1]:posicoes[2]]
        for parte in ("Registrar o resultado do regulador", 'registre "recusado" (sem recibo)', "antes de gerar de novo",
                      "Guarde a recusa com a aprovação", "da entrega recusada"):
            self.assertIn(parte, passos, parte)
        leitura = secao[posicoes[0]:posicoes[1]]
        self.assertIn("antes de corrigir a base ou o mapeamento", leitura)
        # M p.25-26: o problema do arquivo mostra o status e tem a razão no CRD; o conteúdo vem na resposta
        self.assertIn('Um problema do arquivo mostra o status "arquivo rejeitado" no STA, e a razão está no CRD '
                      "(Documentos > Processamento, com o protocolo do envio; M p.25).", leitura)
        self.assertIn("As validações de conteúdo vêm no arquivo de resposta do STA", leitura)
        self.assertIn("considera as informações como não recebidas (M p.26)", leitura)
        self.assertNotIn("só se sabe por ele", secao)
        # o passo 3 cobre a razão do CRD e a célula que veio de uma correção à mão
        corrige = secao[posicoes[2]:posicoes[3]]
        self.assertIn("Corrija o que o relatório de erros aponta, na base da instituição ou no mapeamento", corrige)
        # o CRD aponta quatro tipos de razão: o problema do arquivo não se corrige na base nem no mapeamento; só o
        # identificador de outra empresa (VCRD3001, causa 5) se corrige no mapeamento ou na base; as causas 3 e 4 não;
        # e o formato ou a data-base do DATABASE.TXT não vêm da geração (leitura nossa)
        self.assertIn("Um problema do arquivo que o CRD aponta (pasta, nome, codificação, zip; M p.25) não se corrige "
                      'na base nem no mapeamento: veja "Os erros do zip (M p.28)"', corrige)
        flat = " ".join(corrige.split())
        self.assertIn("A recusa VCRD3001 por identificador de outra empresa (causa 5; M p.28) se corrige no mapeamento "
                      "(o `ispb`) ou na base (o CNPJ): veja o item \"O identificador\"", flat)
        self.assertIn("(causas 3 e 4; M p.27-28) não se corrigem no mapeamento nem na base", flat)
        self.assertIn("Uma recusa do DATABASE.TXT por formato ou por data-base (VCRD0010, VCRD0029 e VCRD3001, causas 1 "
                      "e 2; M p.24 e p.27-28) não vem da geração, que escreve um identificador de 8 caracteres e só "
                      "aceita data-base de março, junho, setembro ou dezembro dos últimos 60 meses", flat)
        self.assertIn("baixe de novo o `BACEN.ZIP` da entrega aprovada e envie-o sem abrir nem salvar os TXT. "
                      "Isto é uma leitura nossa, e não uma regra do manual", flat)
        self.assertNotIn('se corrige no mapeamento ou na base: veja "Antes do primeiro envio"', secao)
        self.assertNotIn("A razão do CRD é um problema do arquivo", secao)
        self.assertIn("a correção certa se faz à mão no rascunho novo", corrige)
        # o passo 4: a geração nova perde as correções à mão do rascunho recusado
        gerar = secao[posicoes[3]:]
        self.assertIn("a data do dia em `dataGeracao`", gerar)
        self.assertIn('Use "Gerar este período de novo"', gerar)
        self.assertIn("Só a geração mais nova do trimestre pode ser aprovada, e o `BACEN.ZIP` leva sempre os oito "
                      "arquivos", gerar)
        self.assertIn("aprova refaz no rascunho novo toda correção dele que ainda vale, como a trilha de correções "
                      "(`corrections`) a lista, por exemplo a devolução de TED, o `USUREMOT`, a liberação tirada do 08, "
                      "a quantidade e o valor postos de volta numa retificação e o `telefone` ou o `email` do passo 3",
                      gerar)
        self.assertIn("O trimestre recusado não bloqueia a geração nova", secao[:posicoes[0]])
        self.assertIn("Já existe uma entrega deste trimestre", secao)
        # a ordem se lê uma vez: quatro passos numerados, sem a lista de um passo e sem o passo repetido na abertura
        self.assertEqual(["1.", "2.", "3.", "4."], re.findall(r" (\d\.) \*\*", secao))
        self.assertNotIn("Registre a recusa, guarde-a", secao)
        # com a recusa registrada o aviso ainda conta outra entrega aceita do trimestre (`countInReach`)
        self.assertIn("a menos que outra entrega do mesmo trimestre tenha o resultado \"aceito\" registrado", secao)
        # os dois cuidados no envio (M p.26): o trimestre errado não dá erro, e a entrega aceita se compara
        cuidados = secao[secao.index("Dois cuidados no envio"):]
        self.assertIn("**Um trimestre enviado errado não dá erro de validação.** O Banco Central o acha depois, e um "
                      "envio novo sobrescreve os dados já validados do trimestre que o arquivo traz. Se o trimestre "
                      "errado já tinha dados validados, reenvie os dois trimestres (M p.26).", cuidados)
        self.assertIn("compare o arquivo novo com ela antes de enviar", cuidados)
        # o resultado volta no status do STA e na resposta; o "arquivo rejeitado" vale para toda validação malsucedida
        # (M p.26 item 8), e a razão de um problema do arquivo está no CRD (M p.25)
        plano = re.sub(r"\s+", " ", self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8")))
        self.assertIn("O resultado volta no status do envio no STA, com a razão de um problema do arquivo no CRD, e as "
                      "validações de conteúdo voltam no arquivo de resposta do STA,", plano)
        self.assertIn('vem como "arquivo rejeitado" quando a validação falha, de arquivo ou de conteúdo (M p.26)', plano)
        self.assertNotIn("e não do conteúdo", plano)
        # o bullet "O primeiro envio": a razão de um problema do arquivo está no CRD, com o protocolo do envio
        self.assertIn("A razão de um problema do arquivo está no CRD, no menu Documentos > Processamento, com o "
                      "protocolo de recebimento do envio (M p.25)", plano)
        # o bullet "Os erros do zip": o alvo do ponteiro do passo 3 de "Quando o Banco Central recusa" (M p.28)
        zip_erros = plano[plano.index("**Os erros do zip (M p.28).**"):][:260]
        self.assertIn('**Os erros do zip (M p.28).** "ECAR001 – Erro: lista de arquivos dentro do zip incorreta" diz '
                      "que faltam arquivos, que um nome está errado", zip_erros)

    def test_manual_retificacao_confere_a_resposta_quando_ela_chega(self):
        """Vermelho antes da correção: o parágrafo que fecha a lista de retificação mandava conferir o arquivo de
        resposta do STA "até o prazo do trimestre (30/04/2027 no 1T2027)", mas a retificação de um trimestre de 2027
        em diante acontece depois do envio, muitas vezes depois desse prazo."""
        plano = re.sub(r"\s+", " ", self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8")))
        retif = plano[plano.index("O envio é pelo STA, fora do Reporter. O resultado"):][:850]
        self.assertNotIn("até o prazo do trimestre", retif)
        # o prazo limita a entrega (o envio sem erro, o reenvio depois de uma recusa incluído, M p.26), e a
        # conferência da retificação de um trimestre aceito vem na chegada: nenhum prazo entra antes do ponto
        self.assertIn("logo que o arquivo de resposta chega. O prazo do trimestre (30/04/2027 no 1T2027) limita a "
                      "entrega daquele trimestre: o envio que volta sem erro, inclusive o reenvio depois de uma "
                      "recusa (M p.26);", retif)
        self.assertNotIn("vale para um envio feito dentro dele", retif)
        # a retificação tardia: o exemplo de junho de 2027 e a conferência na chegada, mesmo depois do prazo
        self.assertIn("um fato do 1T2027 achado em junho de 2027, tem a resposta conferida quando o arquivo chega", retif)
        self.assertIn("mesmo depois desse prazo", retif)
        self.assertIn("até 30/07/2027 (IN BCB 793, art. 3)", retif)

    def test_manual_traz_todo_bloco(self):
        texto = MANUAL.read_text(encoding="utf-8")
        nomes = [n for n, _ in self.blocos_do_manual(texto)]
        for nome in gerador.BLOCOS:
            self.assertEqual(1, nomes.count(nome), "o bloco `%s` tem de estar no manual uma vez" % nome)

    def test_manual_diz_quantas_consultas_tem_a_copia(self):
        # o custo de uma cópia do conglomerado é o número do gerador, por forma de canal (sem canal, coluna, metadado,
        # rota e Lender): o manual o escreve e o teste o confere
        texto = self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8"))
        ditos = re.findall(r"são (\d+)\s+consultas por empresa", texto)
        esperados = [str(gerador.quantas_consultas(gerador.bloco(n)))
                     for n in ("conglomerado", "conglomerado-canal-coluna", "conglomerado-canal-metadado",
                               "conglomerado-canal-rota", "conglomerado-canal-lender")]
        self.assertEqual(esperados, ditos)

    def test_prosa_do_manual_cabe_em_cem_bytes(self):
        longas = [(n, len(l.encode("utf-8"))) for n, l in
                  enumerate(MANUAL.read_text(encoding="utf-8").split("\n"), 1) if len(l.encode("utf-8")) > 100]
        self.assertEqual([], longas)

    def test_bloco_do_manual_cabe_em_cem_bytes(self):
        for nome in gerador.BLOCOS:
            linhas = gerador.bloco(nome).split("\n")
            longas = [l for l in linhas if len(l.encode("utf-8")) > 100]
            self.assertEqual([], longas, nome)
            # só a primeira linha abre com `# bloco`: o teste de deriva toma uma outra por cabeçalho torto
            self.assertEqual(["# bloco %s" % nome], [l for l in linhas if l.startswith("# bloco")], nome)

    def test_conferencia_acusa_bloco_desconhecido_ou_torto(self):
        amostra = "texto\n\n```yaml\n# bloco nao-existe\nqueries:\n```\n"
        achados = self.blocos_do_manual(amostra)
        self.assertEqual(["nao-existe"], [n for n, _ in achados])
        with self.assertRaises(KeyError):
            gerador.bloco(achados[0][0])
        torta = "```yaml\n# bloco\nqueries:\n```\n"
        self.assertEqual([], self.blocos_do_manual(torta))
        self.assertEqual(1, len([l for l in torta.split("\n") if l.startswith("# bloco")]))

    def test_conferencia_acusa_deriva(self):
        bloco = BlocoDeTeste(self)
        bloco.registrar("deriva", "queries:\n")
        amostra = "```yaml\n# bloco deriva\nqueries:\n  - name: a\n```\n"
        (nome, corpo), = self.blocos_do_manual(amostra)
        self.assertNotEqual(gerador.bloco(nome), corpo)

    def test_o_paragrafo_da_lider_lista_toda_opcao_que_muda_a_copia(self):
        """Vermelho antes da correção: o parágrafo da líder com opção do Pix listava só as opções de coluna e não as
        quatro do Pix na forma do metadado (nem a da TED JD), e o bloco impresso de cópia servia sem aviso."""
        texto = MANUAL.read_text(encoding="utf-8")
        inicio = texto.index("**A líder com opção do Pix ou com `canal-do-03`.**")
        paragrafo = texto[inicio:texto.index("\n\n", inicio)]
        for nome in OPCOES_QUE_MUDAM_A_COPIA + OPCOES_NA_FORMA_DO_METADADO:
            self.assertIn("`%s`" % nome, paragrafo, nome)

    def test_a_referencia_nao_diz_que_as_tres_consultas_da_ponte_nao_devolvem_linha(self):
        """Vermelho antes da correção: o comentário dizia que as três consultas não devolvem linha, mas
        `rotas_de_ponte_sem_papel_principal` devolve a rota da ponte num ledger que valida rotas."""
        referencia = REFERENCIA.read_text(encoding="utf-8")
        self.assertNotIn("estas três consultas", re.sub(r"\s+", " ", referencia.replace("#", " ")))
        self.assertIn("esta devolve a rota da ponte", re.sub(r"\s+", " ", referencia.replace("#", " ")))

    def test_a_desistencia_do_tomador_leva_a_rota_do_emprestimo_fora(self):
        """Vermelho antes da correção: a instrução da desistência como transação própria não dizia qual
        classificação de rota usar, e numa rota `bruto` ou `liquido` o 08 a contaria como outra liberação."""
        secao = self.secao_do_manual("### Liberações fora da regra do 08", "### ")
        self.assertIn("desistência", secao)
        self.assertIn("`cadoc6209Emprestimo` `fora`", secao)

    def test_o_manual_nao_trata_o_08_dos_usuarios_nem_o_uso_do_limite_como_fato(self):
        """Vermelho antes da correção: a seção do canal remoto dava o 08 em `fora` sem a marca de leitura nossa, e
        a lista de lacunas ainda dizia que o uso do limite não é lançamento do ledger."""
        remoto = self.secao_do_manual("### O canal remoto dos usuários", "### ")
        self.assertIn("é leitura nossa", remoto)
        self.assertIn("`usuariosDeclarados`", remoto)
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        self.assertNotIn("tipos de boleto e uso do limite", texto)

    def test_a_cobranca_com_duas_pernas_de_tarifa_tem_contagem_na_previa(self):
        """Vermelho antes da correção: o manual mandava conferir a prévia de `lancamentos_de_tarifa`, que não
        mostra a transação, e corrigir a quantidade da 09 sem um número que a prévia desse."""
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        bullet = texto[texto.index("**Uma cobrança com duas pernas de tarifa.**"):]
        bullet = bullet[:bullet.index(" - O mês e o trimestre")]
        for parte in ("countDistinct", "`cobrancas`", "transaction_id"):
            self.assertIn(parte, bullet, parte)
        self.assertNotIn("Quem aprova confere a prévia de `lancamentos_de_tarifa` e corrige", bullet)

    def test_o_debito_automatico_do_canal_diz_o_que_a_tabela_diz(self):
        """Vermelho antes da correção: a seção do canal mandava `08` para todo débito automático, e a tabela dá
        `fora` ao débito de produto próprio ou do conglomerado."""
        texto = self.PADRAO.sub("", MANUAL.read_text(encoding="utf-8"))
        base = texto[texto.index("## Canal"):]
        canal = re.sub(r"\s+", " ", base[:base.index("\n## ", 10)])
        self.assertIn("débito de produto próprio ou do conglomerado", canal)
        self.assertNotIn("`fora` nas três chaves", canal)


class Rotulos(unittest.TestCase):
    def test_blocos_sem_rotulo_do_plano(self):
        for nome in gerador.BLOCOS:
            self.assertEqual([], gerador.rotulos_do_plano(gerador.bloco(nome)), nome)

    def test_auxiliar_acha_o_rotulo(self):
        self.assertEqual(["FC8"], gerador.rotulos_do_plano("# ver FC8\n"))
        self.assertEqual(["risco 9"], gerador.rotulos_do_plano("texto com risco 9 no meio"))
        self.assertEqual([], gerador.rotulos_do_plano("# o canal sai da coluna sub_type; use 01 ou 02\n"))


class LinhaDeComando(unittest.TestCase):
    def executar(self, *args):
        ambiente = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, str(TOOLS / "bcb6209_blocos.py"), *args], cwd=str(ROOT), env=ambiente,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def test_linha_de_comando(self):
        lista = self.executar("lista")
        self.assertEqual(0, lista.returncode, lista.stderr)
        self.assertEqual(sorted(gerador.BLOCOS), lista.stdout.split())
        self.assertIn("canal-coluna", lista.stdout.split())
        bloco = self.executar("bloco", "canal-coluna")
        self.assertEqual(0, bloco.returncode, bloco.stderr)
        self.assertEqual(gerador.bloco("canal-coluna"), bloco.stdout)
        erro = self.executar("bloco", "nao-existe")
        self.assertEqual(2, erro.returncode)
        self.assertIn("nao-existe", erro.stderr)
        self.assertEqual("", erro.stdout)
        self.assertEqual(2, self.executar().returncode)

    def lider_em_arquivo(self, texto):
        pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, pasta, True)
        caminho = Path(pasta) / "lider.yaml"
        caminho.write_text(texto, encoding="utf-8")
        return str(caminho)

    def test_linha_de_comando_da_copia_le_o_mapeamento_da_lider(self):
        """A cópia sai do mapeamento montado da líder, valor por valor: o código do canal do 03 que a líder editou
        (`99` para `05`) vai à cópia, e a saída é a de `conglomerado` sobre esse texto, no formato dos blocos."""
        lider = gerador.montar(ler_referencia(), ["canal-coluna", "canal-do-03"], RESPOSTAS_DO_CONGLOMERADO)
        self.assertEqual(1, lider.count('bruto: {constant: "99"}'))
        editada = lider.replace('bruto: {constant: "99"}', 'bruto: {constant: "05"}')
        pronta = self.executar("conglomerado", self.lider_em_arquivo(editada), ORGANIZACAO_B, "_c")
        self.assertEqual(0, pronta.returncode, pronta.stderr)
        copia = gerador.conglomerado(editada, ORGANIZACAO_B, "_c")
        self.assertEqual(copia, pronta.stdout)
        self.assertEqual(yaml.safe_load(copia), yaml.safe_load(pronta.stdout))
        self.assertIn('bruto: {constant: "05"}', pronta.stdout)

    def test_linha_de_comando_da_copia_aceita_descricao_longa_com_dois_pontos(self):
        """Verde com o código novo: a saída é a de `conglomerado`, sem rebater a largura; uma descrição entre aspas
        com mais de cem bytes e `: ` no meio (YAML válido) já fez a linha de comando sair com 2."""
        lider = ler_referencia()
        antes = "    description: As rotas de operação das pernas de ponte (conta externa de um grupo) do trimestre.\n"
        descricao = '"Nota: ' + "uma descrição longa que passa de cem bytes e leva dois pontos: " * 3 + '"'
        editada = lider.replace(antes, "    description: %s\n" % descricao, 1)
        self.assertNotEqual(lider, editada)
        self.assertTrue(any(len(l.encode("utf-8")) > 100 and ": " in l for l in editada.split("\n")
                            if l.startswith("    description: \"Nota")))
        pronta = self.executar("conglomerado", self.lider_em_arquivo(editada), ORGANIZACAO_B, "_c")
        self.assertEqual(0, pronta.returncode, pronta.stderr)
        self.assertEqual(gerador.conglomerado(editada, ORGANIZACAO_B, "_c"), pronta.stdout)

    def test_linha_de_comando_da_copia_nao_muda_as_chaves_de_um_when_em_fluxo_longo(self):
        """As chaves `NO`, `1.10` e `012` de um `when` em fluxo com mais de cem bytes saem como a líder as escreveu
        (o YAML 1.1 as leria como booleano e número, e o rebate da largura as regravava)."""
        lider = gerador.montar(ler_referencia(), ["canal-coluna"], RESPOSTAS_DO_CONGLOMERADO)
        antigo = 'when: {NOTED: {constant: "0"}}'
        self.assertIn(antigo, lider)
        longo = ('when: {NO: {constant: "0"}, 1.10: {constant: "0"}, 012: {constant: "0"}, NOTED: {constant: "0"}, '
                 'FROZEN: {constant: "0"}, OUTRO: {constant: "0"}}')
        editada = lider.replace(antigo, longo, 1)
        self.assertTrue(any(len(l.encode("utf-8")) > 100 and longo in l for l in editada.split("\n")))
        pronta = self.executar("conglomerado", self.lider_em_arquivo(editada), ORGANIZACAO_B, "_c")
        self.assertEqual(0, pronta.returncode, pronta.stderr)
        self.assertEqual(gerador.conglomerado(editada, ORGANIZACAO_B, "_c"), pronta.stdout)
        self.assertIn(longo, pronta.stdout)

    def test_linha_de_comando_da_copia_serve_lider_de_canal_rota_com_ajuste_a_mao(self):
        """Uma líder de rota em que a mudança do Pix foi escrita à mão (nenhum bloco monta o par rota e Pix): as
        consultas que a opção traz na forma da coluna entram na líder, e `operacoes_por_perna` passa a ler
        `pix_lerian_classificado`. A cópia pelo próprio mapeamento leva a mudança; o caminho antigo, que remontava
        a líder dos blocos, recusava esse par com saída 2."""
        rota = gerador.montar(ler_referencia(), ["canal-rota"], RESPOSTAS_DO_CONGLOMERADO)
        pix = gerador.consultas_do_texto(
            gerador.montar(ler_referencia(), ["canal-coluna", "devolucao-pix-lerian"], RESPOSTAS_DO_CONGLOMERADO))
        trazidas = ["marca_da_transacao", "lancamentos_por_transacao", "lancamentos_com_marca",
                    "lancamentos_marcados", "pix_lerian_do_09", "pix_lerian_classificado", "uso_marcado",
                    "uso_pix_lerian_do_09", "uso_pix_lerian_classificado"]
        enxerto = "\n".join(pix[n].rstrip("\n") + "\n" for n in trazidas)
        editada = rota.replace("\ndatasets:\n", "\n" + enxerto + "\ndatasets:\n", 1)
        antigo = "  - name: operacoes_por_perna\n    from: partes_por_produto\n"
        self.assertEqual(1, editada.count(antigo))
        editada = editada.replace(antigo, antigo.replace("partes_por_produto", "pix_lerian_classificado"))
        self.assertEqual(set(trazidas), set(gerador.consultas_do_texto(editada)) & set(trazidas))
        pronta = self.executar("conglomerado", self.lider_em_arquivo(editada), ORGANIZACAO_B, "_c")
        self.assertEqual(0, pronta.returncode, pronta.stderr)
        self.assertEqual(gerador.conglomerado(editada, ORGANIZACAO_B, "_c"), pronta.stdout)
        self.assertIn("pix_lerian_do_09_c", pronta.stdout)
        self.assertIn("pix_lerian_classificado_c", pronta.stdout)
        simples = self.executar("conglomerado", self.lider_em_arquivo(rota), ORGANIZACAO_B, "_c")
        self.assertEqual(0, simples.returncode, simples.stderr)
        self.assertNotIn("pix_lerian_do_09_c", simples.stdout)
        self.assertNotEqual(simples.stdout, pronta.stdout)

    def test_linha_de_comando_da_copia_recusa_com_saida_2(self):
        lider = self.lider_em_arquivo(gerador.montar(ler_referencia(), ["canal-coluna"], RESPOSTAS_DO_CONGLOMERADO))
        for args in (("conglomerado",), ("conglomerado", lider, ORGANIZACAO_B),
                     ("conglomerado", lider, "nao-e-uuid", "_c"), ("conglomerado", lider, ORGANIZACAO_B, "c"),
                     ("conglomerado", str(ROOT / "nao-existe.yaml"), ORGANIZACAO_B, "_c"),
                     ("conglomerado", lider, ORGANIZACAO_B, "_c", "canal-coluna")):
            erro = self.executar(*args)
            self.assertEqual(2, erro.returncode, args)
            self.assertEqual("", erro.stdout, args)
            self.assertTrue(erro.stderr, args)
        # a líder que já tem uma cópia com o mesmo sufixo recusa
        com_copia = self.lider_em_arquivo(gerador.montar(ler_referencia(), ["canal-coluna", "conglomerado"],
                                                         RESPOSTAS_DO_CONGLOMERADO))
        repetido = self.executar("conglomerado", com_copia, ORGANIZACAO_B, gerador.SUFIXO_DE_EXEMPLO)
        self.assertEqual(2, repetido.returncode)
        self.assertIn("sufixo", repetido.stderr)


CHECKOUT = os.environ.get("REPORTER_CHECKOUT", "")
PACOTE = "./pkg/reporter/binding/"
RECUSA_DO_MOTOR = re.compile(r"(RPT-\d+ - .*|Should be empty, but was .*)")


@unittest.skipUnless(CHECKOUT, "REPORTER_CHECKOUT não aponta um checkout do Reporter")
class Motor(unittest.TestCase):
    """A referência e cada variante montada carregam e planejam no Reporter de integração (o carregador real do
    mapeamento recusa `running` fora do último `groupBy` e a abertura sem par)."""

    @classmethod
    def setUpClass(cls):
        checkout = Path(CHECKOUT).expanduser()
        if not (checkout / "pkg" / "reporter" / "binding").is_dir():
            raise unittest.SkipTest("REPORTER_CHECKOUT=%s não é um checkout do Reporter" % CHECKOUT)
        if shutil.which("go") is None:
            raise unittest.SkipTest("go não está no PATH; a prova compila o teste de conformidade do Reporter")
        cls._tmp = tempfile.mkdtemp(prefix="bcb6209-motor-")
        cls._binario = str(Path(cls._tmp) / "binding.test")
        cls._cwd = str(checkout / "pkg" / "reporter" / "binding")
        feito = subprocess.run(["go", "test", "-c", "-o", cls._binario, PACOTE], cwd=str(checkout),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        if feito.returncode != 0:
            shutil.rmtree(cls._tmp, ignore_errors=True)
            raise RuntimeError("go test -c falhou em %s:\n%s%s" % (checkout, feito.stdout, feito.stderr))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._tmp, ignore_errors=True)

    def test_a_referencia_e_cada_variante_carregam_e_planejam(self):
        ref = ler_referencia()
        raiz = Path(self._tmp) / "catalog"
        pasta = raiz / "br" / "bcb" / "cadoc-6209"
        pasta.mkdir(parents=True)
        (pasta / "contract.yaml").write_text((DOC / "contract.yaml").read_text(encoding="utf-8"), encoding="utf-8")
        (pasta / "template.tpl").write_text((DOC / "template.tpl").read_text(encoding="utf-8"), encoding="utf-8")
        arquivos = ["binding.example.yaml"]
        (pasta / "binding.example.yaml").write_text(ref, encoding="utf-8")
        for nome, v in VARIANTES.items():
            arquivo = "binding.%s.example.yaml" % nome
            (pasta / arquivo).write_text(gerador.montar(ref, v["blocos"], v["respostas"]), encoding="utf-8")
            arquivos.append(arquivo)
        ambiente = dict(os.environ, REGULATORY_CATALOG_CONFORMANCE_DIR=str(raiz),
                        REGULATORY_CATALOG_CONFORMANCE_EXPECT="br.bcb.cadoc-6209")
        proc = subprocess.run([self._binario, "-test.run", "^TestCatalogConformance$", "-test.v", "-test.count=1"],
                              cwd=self._cwd, env=ambiente, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, timeout=300)
        saida = proc.stdout
        recusas = "\n".join(m.group(1) for m in RECUSA_DO_MOTOR.finditer(saida))
        self.assertEqual(0, proc.returncode, "o motor recusou:\n%s\n%s" % (recusas, saida[-3000:]))
        for arquivo in arquivos:
            self.assertIn("--- PASS: TestCatalogConformance/br.bcb.cadoc-6209/%s" % arquivo, saida)

    def test_a_copia_da_saida_de_reserva_carrega_e_planeja(self):
        """Verde desde o começo (a prova do manual): a cópia editada como a saída de reserva manda, com
        `lancamentos_sem_rota` junta a `uso_com_rota`, em cada forma do canal, carrega e planeja no motor."""
        ref = ler_referencia()
        raiz = Path(self._tmp) / "catalog-reserva"
        pasta = raiz / "br" / "bcb" / "cadoc-6209"
        pasta.mkdir(parents=True)
        (pasta / "contract.yaml").write_text((DOC / "contract.yaml").read_text(encoding="utf-8"), encoding="utf-8")
        (pasta / "template.tpl").write_text((DOC / "template.tpl").read_text(encoding="utf-8"), encoding="utf-8")
        (pasta / "binding.example.yaml").write_text(ref, encoding="utf-8")
        arquivos = ["binding.example.yaml"]
        for forma in FORMAS_DA_SAIDA_DE_RESERVA:
            arquivo = "binding.reserva-%s.example.yaml" % forma
            (pasta / arquivo).write_text(copia_da_saida_de_reserva(forma), encoding="utf-8")
            arquivos.append(arquivo)
        ambiente = dict(os.environ, REGULATORY_CATALOG_CONFORMANCE_DIR=str(raiz),
                        REGULATORY_CATALOG_CONFORMANCE_EXPECT="br.bcb.cadoc-6209")
        proc = subprocess.run([self._binario, "-test.run", "^TestCatalogConformance$", "-test.v", "-test.count=1"],
                              cwd=self._cwd, env=ambiente, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, timeout=300)
        recusas = "\n".join(m.group(1) for m in RECUSA_DO_MOTOR.finditer(proc.stdout))
        self.assertEqual(0, proc.returncode, "o motor recusou:\n%s\n%s" % (recusas, proc.stdout[-3000:]))
        for arquivo in arquivos:
            self.assertIn("--- PASS: TestCatalogConformance/br.bcb.cadoc-6209/%s" % arquivo, proc.stdout)

LEDGER = ROOT / "tools" / "homologation" / "cadoc6209-ledger"
ENTRADAS = ("CONGLOME", "USUREMOT", "ESTATCRT", "ESTATATM", "TRANSOPA", "OPEINTRA", "CONTATOS", "DATABASE")
TAMANHO_DO_REGISTRO = {"TRANSOPA": 38, "OPEINTRA": 34, "USUREMOT": 59}

# O que cada cenário de ledger conta, por rodada: TRANSOPA por produto e OPEINTRA por operação, como
# (quantidade, "valor"), e `USUREMOT` pelo número de registros do arquivo. Copiado da tabela dos casos de ledger; o teste
# nunca lê fora do repositório.
NUMEROS = {
    "referencia": {
        "2027-03-tipos": {
            "TRANSOPA": {"03": (1, "1000.00"), "09": (1, "100.00")},
            "OPEINTRA": {"09": (1, "2.00")},
            "USUREMOT": 1,
        },
    },
    "canal-atm": {
        "2027-03": {
            "TRANSOPA": {"03": (1, "1000.00"), "09": (1, "100.00")},
            "OPEINTRA": {"09": (1, "2.00")},
            "USUREMOT": 1,
        },
    },
    "titular-comum": {
        "2027-03": {
            "TRANSOPA": {"03": (2, "140.00")},
            "OPEINTRA": {"03": (2, "140.00")},
            "USUREMOT": 1,
        },
    },
    "t-pix-ted": {
        "2027-03": {
            "TRANSOPA": {"03": (4, "3990.00"), "09": (5, "205.00"), "10": (1, "200.00")},
            "OPEINTRA": {"09": (3, "12.00")},
            "USUREMOT": 1,
        },
        "2026-12": {"TRANSOPA": {"09": (1, "8.00")}, "OPEINTRA": {}, "USUREMOT": 1},
        "2027-06": {"TRANSOPA": {"03": (1, "500.00"), "09": (1, "2.00")}, "OPEINTRA": {}, "USUREMOT": 1},
    },
    "t-contas": {
        "2027-03": {
            "TRANSOPA": {"01": (1, "300.00"), "02": (2, "650.00"), "03": (7, "3755.00"), "04": (5, "375.00"),
                         "06": (4, "7100.00"), "09": (1, "80.00")},
            "OPEINTRA": {"01": (1, "150.00"), "02": (2, "135.00"), "03": (5, "1155.00"), "04": (2, "1300.00"),
                         "05": (4, "5300.00"), "06": (1, "45.00"), "07": (1, "75.00"), "08": (1, "66.00"),
                         "09": (1, "1.00"), "10": (1, "3000.00")},
            "USUREMOT": 1,
        },
    },
    "t-tarifas-emprestimos": {
        "2027-03": {
            "TRANSOPA": {"02": (1, "500.00"), "03": (1, "5000.00"), "08": (3, "20200.00"), "09": (1, "10.00")},
            "OPEINTRA": {"09": (4, "15.34"), "10": (2, "14900.00")},
            "USUREMOT": 1,
        },
        # sem registro de USUREMOT: a resposta à mão de FC10 (ver o ledger.yaml da rodada)
        "2026-12": {"TRANSOPA": {}, "OPEINTRA": {"09": (1, "15.00")}, "USUREMOT": 0},
    },
    "t25b-bruto": {
        "2027-03": {"TRANSOPA": {"08": (1, "5000.00")}, "OPEINTRA": {"10": (1, "4900.00")}, "USUREMOT": 1},
    },
    "usuremot-ponte": {
        "2027-03": {"TRANSOPA": {"03": (1, "100.00")}, "OPEINTRA": {"03": (1, "100.00")}, "USUREMOT": 1},
    },
    # a TED com documento (1.000,00) e a sem (200,00) contam; o chargeback (50,00) sai do 03, e a tarifa dele fica na 09
    "ted-devolucao": {
        "2027-03": {"TRANSOPA": {"03": (2, "1200.00")}, "OPEINTRA": {"09": (1, "1.00")}, "USUREMOT": 1},
    },
}

# Os totais do trimestre inteiro (casos de ledger do protótipo): quantidade e valor por código.
ESPERADO = {
    "2027-03": {
        "TRANSOPA": {"01": (1, "300"), "02": (3, "1150"), "03": (22, "13344"), "04": (5, "375"), "06": (4, "7100"),
                     "08": (3, "20200"), "09": (7, "295"), "10": (1, "200")},
        "OPEINTRA": {"01": (1, "150"), "02": (2, "135"), "03": (9, "1205"), "04": (2, "1300"), "05": (4, "5300"),
                     "06": (1, "45"), "07": (1, "75"), "08": (1, "66"), "09": (9, "29.34"), "10": (3, "17900")},
    },
    "2026-12": {"TRANSOPA": {"09": (1, "8")}, "OPEINTRA": {"09": (1, "15")}},
    "2027-06": {"TRANSOPA": {"03": (1, "500"), "09": (1, "2")}, "OPEINTRA": {}},
}

# O que os casos de mesma titularidade (adiados) somam em 2027-03.
MESMA_TITULARIDADE = {
    "2027-03": {"TRANSOPA": {"03": (10, "599.00")}, "OPEINTRA": {"03": (4, "50.00"), "09": (1, "1.00")}},
}

# Cenários que esta entrega já traz: a pasta tem de existir com todos os gabaritos.
ENTREGUES = ("referencia",)


def ler_cenario(pasta):
    return yaml.safe_load((pasta / "ledger.yaml").read_text(encoding="utf-8"))


def rodada_do_cenario(pasta, nome):
    for r in ler_cenario(pasta)["runs"]:
        if r["name"] == nome:
            return r
    raise AssertionError("%s: o ledger.yaml não tem a rodada %s" % (pasta.name, nome))


def gabaritos_do_ledger():
    return sorted(LEDGER.glob("*/expected/*/"))


def ler_entrada(pasta, entrada):
    bruto = (pasta / (entrada + ".TXT")).read_bytes()
    return bruto.decode("iso-8859-1").split("\r\n")


def contar_registros(pasta, entrada, de, ate):
    """Lê os registros de TRANSOPA ou OPEINTRA e devolve {código: (quantidade, valor)}."""
    contados = {}
    for reg in ler_entrada(pasta, entrada)[1:]:
        codigo = reg[de:ate]
        assert codigo not in contados, "%s: %s repete o código %s" % (pasta, entrada, codigo)
        valor = Decimal(int(reg[-15:])) / 100
        quantidade = int(reg[-27:-15])
        contados[codigo] = (quantidade, valor)
    return contados


def numeros_da_rodada(pasta):
    return {
        "TRANSOPA": contar_registros(pasta, "TRANSOPA", 7, 9),
        "OPEINTRA": contar_registros(pasta, "OPEINTRA", 5, 7),
    }


def como_decimal(tabela):
    return {c: (q, Decimal(v)) for c, (q, v) in tabela.items()}


class GuardaDoArquivo(unittest.TestCase):
    """A guarda do trimestre arquivado: com `partition_config.retain` o Midaz apaga partições antigas e a leitura
    de um trimestre apagado sai vazia, sem erro; a guarda recusa a geração. Sem o motor: a prova da recusa é um
    avaliador pequeno sobre o filtro e o `case` lidos do mapeamento."""

    GUARDA = "trimestre_arquivado"
    DATA_BASE = "2027-03"
    INICIO_DO_TRIMESTRE = "2027-01-01T00:00:00-03:00"

    def valor(self, v):
        """Resolve um valor de filtro: só o início do trimestre da `dataBase`; outra forma falha o teste."""
        self.assertEqual({"parameter": "dataBase", "at": "start", "of": "quarter"}, v, "forma de valor desconhecida")
        return datetime.fromisoformat(self.INICIO_DO_TRIMESTRE)

    def mantida(self, linha, filtros):
        for f in filtros:
            operador = f["operator"]
            if operador == "in":
                if linha[f["field"]] not in f["values"]:
                    return False
            elif operador == "gt":
                if not datetime.fromisoformat(linha[f["field"]]) > self.valor(f["values"][0]):
                    return False
            else:
                self.fail("operador desconhecido: %s" % operador)
        return True

    def juncoes_por_mes(self, consultas):
        """Cada composição com mais de uma junção de consulta por `{mes: mes}`."""
        return [q["name"] for q in consultas.values()
                if len([j for j in q.get("join") or [] if "query" in j and j.get("match") == {"mes": "mes"}]) > 1]

    def confere_texto(self, texto, nome, onde):
        linhas = texto.split("\n")
        self.assertEqual(1, linhas.count("  - name: %s" % nome), onde)
        juncao = "      - query: %s" % nome
        self.assertEqual(1, linhas.count(juncao), onde)
        self.assertEqual("        match: {mes: mesArquivado}", linhas[linhas.index(juncao) + 1], onde)

    def test_guarda_do_arquivo(self):
        ref = ler_referencia()
        consultas = {q["name"]: q for q in yaml.safe_load(ref)["queries"]}
        g = consultas[self.GUARDA]
        self.assertEqual("midaz_transaction", g["dataSource"])
        self.assertEqual("partition_archive_unit", g["table"])
        filtros = g["filters"]
        self.assertEqual([{"field": "state", "operator": "in", "values": ["sealed", "dropped", "done"]},
                          {"field": "unit_hi", "operator": "gt",
                           "values": [{"parameter": "dataBase", "at": "start", "of": "quarter"}]}], filtros)
        self.assertEqual([{"as": "mesArquivado", "from": "unit_hi", "apply": "month"}], g["derive"])
        self.assertNotIn("mes", [d["as"] for d in g["derive"]])
        caso = g["compute"][0]["case"]
        self.assertEqual("refuse", caso["otherwise"])
        self.assertEqual("state", caso["column"])
        self.assertEqual(set(), set(caso["when"]) & {"sealed", "dropped", "done"})
        self.assertEqual(["mesArquivado"], g["aggregate"]["groupBy"])
        # a junção: uma só, na composição que alimenta todos os produtos
        self.confere_texto(ref, self.GUARDA, "referência")
        self.assertEqual({"mes": "mesArquivado"}, [j for j in consultas["lancamentos_classificados"]["join"]
                                                   if j.get("query") == self.GUARDA][0]["match"])
        quem = [n for n, q in consultas.items() if self.GUARDA in [j.get("query") for j in q.get("join") or []]]
        self.assertEqual(["lancamentos_classificados"], quem)
        self.assertEqual([], self.juncoes_por_mes(consultas))
        # cada variante montada leva a guarda e a junção uma vez cada; a cópia do conglomerado não leva a dela (lê a
        # mesma tabela sem organização, e a da líder já recusa)
        for nome, v in VARIANTES.items():
            texto = gerador.montar(ref, v["blocos"], v["respostas"])
            self.confere_texto(texto, self.GUARDA, nome)
            if any(b.startswith("conglomerado") for b in v["blocos"]):
                self.assertNotIn(self.GUARDA + SUFIXO_DA_COPIA, texto, nome)
            self.assertEqual([], self.juncoes_por_mes({q["name"]: q for q in yaml.safe_load(texto)["queries"]}), nome)
        # a recusa. O Midaz grava `state` em sete valores (`frozen`, `anchored`, `exported`, `verified`, `sealed`,
        # `dropped`, `done`; migração 000062) e só esses. O filtro mantém `sealed`, `dropped` e `done` depois do início
        # do trimestre; `verified` (a unidade selada para exportação, ainda com as linhas nas tabelas quentes) fica de
        # fora, e `sealed` (o passo em que o Midaz solta as linhas) entra: a fronteira é `verified` | `sealed`.
        estados = ("frozen", "anchored", "exported", "verified", "sealed", "dropped", "done")
        mantidos = ("sealed", "dropped", "done")
        depois, antes, no_inicio = "2027-02-01T00:00:00-03:00", "2026-12-01T00:00:00-03:00", self.INICIO_DO_TRIMESTRE
        for estado in estados:
            for unidade, quando in ((depois, "depois"), (antes, "antes"), (no_inicio, "no início")):
                linha = {"state": estado, "unit_hi": unidade}
                esperado = estado in mantidos and quando == "depois"
                self.assertEqual(esperado, self.mantida(linha, filtros), (estado, quando))
                decisao = self.decide(linha, filtros, g["compute"][0])
                self.assertEqual("refuse" if esperado else "passa", decisao, (estado, quando))
        # uma unidade posterior ao trimestre (o apagamento de um trimestre mais novo) também recusa
        self.assertEqual("refuse", self.decide({"state": "done", "unit_hi": "2027-04-01T00:00:00-03:00"},
                                               filtros, g["compute"][0]))
        # a fronteira que a correção do `sealed` fixou: tirar `sealed` do filtro deixa passar a unidade selada
        sem_sealed = [dict(f, values=[v for v in f["values"] if v != "sealed"]) if f["field"] == "state" else f
                      for f in filtros]
        self.assertFalse(self.mantida({"state": "sealed", "unit_hi": depois}, sem_sealed))
        self.assertTrue(self.mantida({"state": "sealed", "unit_hi": depois}, filtros))
        # o `case` não lista nenhum estado que o filtro mantém
        self.assertEqual(set(), set(caso["when"]) & set(mantidos))

    def decide(self, linha, filtros, calculo):
        """O que o motor faz com a linha: fora do filtro ela passa sem o `case`; dentro dele o `case` decide, e um
        valor que o `when` não lista cai no `otherwise`."""
        if not self.mantida(linha, filtros):
            return "passa"
        caso = calculo["case"]
        return "passa" if linha[caso["column"]] in caso["when"] else caso["otherwise"]


class GuardaDePernaExterna(unittest.TestCase):
    """A guarda `pernas_externas_sem_rota` protege o TRANSOPA (o crédito da conta externa sem rota é o `principal` de
    um Pix enviado): ela fica no caminho que o TRANSOPA lê, e não na cadeia da tarifa do OPEINTRA. Sem o motor: a
    prova de que ela é LIDA é a caminhada pelo fecho das fontes dos conjuntos, como o planejador a faz (o que
    nenhum conjunto lê, o motor não extrai e não avisa)."""

    GUARDA = "pernas_externas_sem_rota"
    ABERTURA = re.compile(r", opening: \{query: tarifas_trimestre, match: \{operacao: cobranca\}, column: \w+\}")

    def fecho_dos_conjuntos(self, texto):
        dados = yaml.safe_load(texto)
        consultas = {q["name"]: q for q in dados["queries"]}
        raizes = []
        for conjunto in (dados.get("datasets") or {}).values():
            raizes += [conjunto["from"]["query"]] if "query" in (conjunto.get("from") or {}) else []
            raizes += [a["from"]["query"] for a in conjunto.get("also") or []]
        lidas, pilha = set(), list(raizes)
        while pilha:
            nome = pilha.pop()
            if nome in lidas:
                continue
            lidas.add(nome)
            pilha += referencias_de_consulta(consultas[nome])
        return consultas, lidas

    def test_a_guarda_fica_no_caminho_do_transopa(self):
        ref = ler_referencia()
        consultas, lidas = self.fecho_dos_conjuntos(ref)
        quem = [n for n, q in consultas.items() if self.GUARDA in [j.get("query") for j in q.get("join") or []]]
        self.assertEqual(["partes_da_rota"], quem)
        junta = [j for j in consultas["partes_da_rota"]["join"] if j.get("query") == self.GUARDA]
        self.assertEqual([{"query": self.GUARDA, "match": {"mes": "mes"}}], junta)
        self.assertNotIn(self.GUARDA, [j.get("query") for j in consultas["tarifas_com_papel"]["join"]])
        self.assertIn(self.GUARDA, lidas)

    def test_a_guarda_e_lida_sem_a_leitura_da_09(self):
        """O remédio do estorno maior que a tarifa tira as duas aberturas de `tarifas_trimestre`: a guarda segue lida."""
        ref = ler_referencia()
        sem_09 = self.ABERTURA.sub("", ref)
        self.assertEqual(2, len(self.ABERTURA.findall(ref)))
        self.assertNotIn("tarifas_trimestre", self.fecho_dos_conjuntos(sem_09)[1])
        self.assertIn(self.GUARDA, self.fecho_dos_conjuntos(sem_09)[1])

    def test_toda_variante_le_a_guarda_e_a_da_copia(self):
        ref = ler_referencia()
        for nome, v in VARIANTES.items():
            if nome == "variante-tabela":
                continue
            _, lidas = self.fecho_dos_conjuntos(gerador.montar(ref, v["blocos"], v["respostas"]))
            self.assertIn(self.GUARDA, lidas, nome)
            if any(b.startswith("conglomerado") for b in v["blocos"]):
                self.assertIn(self.GUARDA + SUFIXO_DA_COPIA, lidas, nome)


class PreviaDoCliente(unittest.TestCase):
    """A prévia do Reporter lê só consulta que lê UMA tabela: recusa (RPT-0143) a composição ("lê as linhas de outra
    consulta") e a consulta filtrada pelos valores de outra consulta. O manual e o mapeamento só mandam o cliente
    abrir a prévia de consulta que o motor lê (sem o motor: a prova é a forma da consulta, lida do YAML)."""

    # as consultas que o manual manda abrir; o teste confere que o conjunto não esvazia sem aviso
    ESPERADAS = {"rotas_do_trimestre", "rotas_de_operacao_do_trimestre", "lancamentos_de_tarifa",
                 "lancamentos_sem_rota", "tipos_de_conta", "contas_sem_titular"}

    @staticmethod
    def le_uma_tabela(consulta):
        if "table" not in consulta or "from" in consulta:
            return False
        if consulta.get("dataSource") == "plugin_crm":
            return False
        if any("query" in j for j in consulta.get("join") or []):
            return False
        for f in consulta.get("filters") or []:
            for v in f.get("values") or []:
                if isinstance(v, dict) and "query" in v:
                    return False
        return True

    @staticmethod
    def frases_da_previa(texto):
        plano = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*#", " ", texto))
        return [f for f in re.split(r"(?<=\.) ", plano) if re.search(r"\bpr[\u00e9e]vias?\b", f)]

    def nomes_da_previa(self, texto, consultas):
        achados = set()
        for frase in self.frases_da_previa(texto):
            achados |= {n for n in re.findall(r"`(\w+)`", frase) if n in consultas}
        return achados - {"contas_ativas"}  # onde o cliente escreve os tipos que a prévia mostra, não o que se abre

    def consultas_citadas(self, texto):
        """Os nomes de consulta que as frases da prévia citam: `lancamentos` e toda palavra com sublinhado.
        Não depende de a variante ter a consulta."""
        citadas = set()
        for frase in self.frases_da_previa(texto):
            citadas |= {n for n in re.findall(r"`(\w+)`", frase) if n == "lancamentos" or re.fullmatch(r"[a-z]+(_[a-z]+)+", n)}
        return citadas - {"contas_ativas"}

    def test_toda_consulta_que_o_manual_manda_abrir_le_uma_tabela(self):
        ref = ler_referencia()
        consultas = {q["name"]: q for q in yaml.safe_load(ref)["queries"]}
        nomes = self.nomes_da_previa(MANUAL.read_text(encoding="utf-8"), consultas)
        nomes |= self.nomes_da_previa(ref, consultas)
        self.assertLessEqual(self.ESPERADAS, nomes)
        for nome in sorted(nomes):
            if nome == "lancamentos":
                continue  # lê a tabela na referência; as formas da metadata têm o teste abaixo
            self.assertTrue(self.le_uma_tabela(consultas[nome]), "a prévia recusa `%s`" % nome)

    def test_o_manual_nao_manda_abrir_a_composicao_do_lancamentos(self):
        ref = ler_referencia()
        consultas = {q["name"]: q for q in yaml.safe_load(ref)["queries"]}
        for frase in self.frases_da_previa(MANUAL.read_text(encoding="utf-8")):
            if "`lancamentos`" in frase:
                self.assertIn("`lancamentos_por_transacao`", frase, frase)
        self.assertNotIn("tarifas_trimestre", self.nomes_da_previa(MANUAL.read_text(encoding="utf-8"), consultas))

    @staticmethod
    def leitura_dos_lancamentos(consultas):
        """A leitura de tabela que o cliente abre no lugar dos lançamentos: `lancamentos` quando ela lê a tabela, e
        `lancamentos_por_transacao` quando o bloco do canal ou da devolução a faz composição."""
        if PreviaDoCliente.le_uma_tabela(consultas["lancamentos"]):
            return "lancamentos"
        return "lancamentos_por_transacao"

    def test_a_condicao_do_manual_vale_para_toda_variante_montada(self):
        """Vermelho antes da correção: o manual dizia `lancamentos_por_transacao` "quando o canal vem da metadata", e
        os blocos de devolução da coluna do canal (devolucao-pix-btg-fora e os outros) também fazem de `lancamentos`
        uma composição (`lancamentos_marcados`): o cliente abria `lancamentos` e a prévia recusava (RPT-0143)."""
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        self.assertNotIn("`lancamentos_por_transacao` quando o canal vem da metadata", texto)
        self.assertGreaterEqual(texto.count("quando o bloco do canal ou da devolução faz de `lancamentos` uma "
                                            "composição (o cabeçalho do bloco diz)"), 2)
        ref = ler_referencia()
        for nome, v in VARIANTES.items():
            consultas = {q["name"]: q for q in yaml.safe_load(gerador.montar(ref, v["blocos"], v["respostas"]))["queries"]}
            composicao = "from" in consultas["lancamentos"]
            a_abrir = {"lancamentos"} if not composicao else {"lancamentos_por_transacao"}
            # o que o manual manda abrir (as frases com "prévia": a conferência da implantação, a do 6209 por mês, a
            # correção à mão da TED): cada consulta que a variante tem é leitura de tabela nela. `lancamentos` sai só
            # onde é composição, e a frase então nomeia `lancamentos_por_transacao` (o teste acima do manual a exige)
            do_manual = self.nomes_da_previa(MANUAL.read_text(encoding="utf-8"), consultas)
            self.assertLessEqual(self.ESPERADAS & set(consultas), do_manual, nome)
            # toda consulta que o manual manda abrir existe na forma de que ele fala: `lancamentos_por_transacao` onde
            # `lancamentos` é composição (a frase a nomeia só para essa forma), as outras em toda variante. Sem isto o
            # nome que a variante não tem some do conjunto acima e a frase do manual segue sem consulta (o defeito da
            # rodada 5)
            for citada in self.consultas_citadas(MANUAL.read_text(encoding="utf-8")):
                if citada == "lancamentos_por_transacao" and not composicao:
                    continue
                self.assertIn(citada, consultas, "%s: o manual manda abrir `%s`, que a variante não tem" % (nome, citada))
            a_abrir |= do_manual - ({"lancamentos"} if composicao else set())
            # o que o cabeçalho de cada bloco da variante manda abrir
            for bloco_nome in v["blocos"]:
                cabecalho = gerador.bloco(bloco_nome).split("\nqueries:\n", 1)[0]
                a_abrir |= self.nomes_da_previa(cabecalho, consultas)
            for n in sorted(a_abrir):
                self.assertTrue(self.le_uma_tabela(consultas[n]), "%s: a prévia recusa `%s`" % (nome, n))
            self.assertEqual(self.leitura_dos_lancamentos(consultas),
                             "lancamentos_por_transacao" if composicao else "lancamentos", nome)

    def test_o_bloco_que_compoe_o_lancamentos_nomeia_a_leitura_de_tabela(self):
        ref = ler_referencia()
        visto = 0
        for nome, reg in gerador.BLOCOS.items():
            if reg["derivado"]:
                continue
            texto = gerador.bloco(nome)
            propria = {q["name"]: q for q in (yaml.safe_load(texto) or {}).get("queries") or []}
            if "from" not in propria.get("lancamentos", {}):
                continue
            visto += 1
            cadeia = [nome]
            while gerador.BLOCOS[cadeia[0]]["base"]:
                cadeia.insert(0, gerador.BLOCOS[cadeia[0]]["base"])
            montado = {q["name"]: q for q in yaml.safe_load(gerador.montar(ref, cadeia, None))["queries"]}
            cabecalho = texto.split("\nqueries:\n", 1)[0]
            nomes = self.nomes_da_previa(cabecalho, montado)
            self.assertIn("lancamentos_por_transacao", nomes, nome)
            for n in nomes:
                self.assertTrue(self.le_uma_tabela(montado[n]), "%s: a prévia recusa `%s`" % (nome, n))
        self.assertGreaterEqual(visto, 8)

    def test_o_conjunto_lido_de_tabela_vazio_recusa_e_o_do_razao_vazio_sai_so_com_o_cabecalho(self):
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        # `operacoes`, `intrabancarias` e `usuarios` lidos do razão, sem movimento: só o cabeçalho (M p.8, M p.20)
        self.assertIn("sem movimento no trimestre dão um arquivo só com o cabeçalho", texto)
        self.assertNotIn("E um conjunto lido de uma tabela com zero linhas no trimestre recusa a geração", texto)
        self.assertIn("(RPT-0195)", texto)


class Gabaritos(unittest.TestCase):
    def test_gabaritos_tem_o_leiaute(self):
        for pasta in gabaritos_do_ledger():
            cenario = pasta.parent.parent
            with self.subTest(pasta=str(pasta.relative_to(LEDGER))):
                rodada = rodada_do_cenario(cenario, pasta.name)
                parametros = rodada["parameters"]
                self.assertIn("dataGeracao", parametros, "a rodada de gabarito diz a data de geração")
                geracao = parametros["dataGeracao"].replace("-", "")
                base = parametros["dataBase"]
                tri = "%s%d" % (base[:4], int(base[5:]) // 3)
                # os nomes inteiros, com a extensão e a caixa: no macOS, que não distingue a caixa, o nome errado
                # abriria do mesmo jeito, e só o Linux do CI o recusaria
                self.assertEqual(sorted(e + ".TXT" for e in ENTRADAS), sorted(p.name for p in pasta.iterdir()))
                for entrada in ENTRADAS:
                    arquivo = pasta / (entrada + ".TXT")
                    bruto = arquivo.read_bytes()
                    texto = bruto.decode("iso-8859-1")
                    self.assertFalse(texto.endswith("\r\n"), "%s termina com CR LF" % arquivo)
                    partes = texto.split("\r\n")
                    cabecalho, registros = partes[0], partes[1:]
                    self.assertEqual(30 if entrada == "DATABASE" else 32, len(cabecalho), arquivo.name)
                    self.assertTrue(cabecalho.startswith(entrada + geracao + "12345678"), cabecalho)
                    if entrada == "DATABASE":
                        self.assertEqual([], registros)
                        self.assertTrue(cabecalho.endswith(base.replace("-", "")), cabecalho)
                        continue
                    self.assertEqual(len(registros), int(cabecalho[24:32]), arquivo.name)
                    for reg in registros:
                        self.assertTrue(reg.startswith(tri), "%s: %r" % (arquivo.name, reg))
                        if entrada in TAMANHO_DO_REGISTRO:
                            self.assertEqual(TAMANHO_DO_REGISTRO[entrada], len(reg), "%s: %r" % (arquivo.name, reg))
                    if entrada not in ("TRANSOPA", "OPEINTRA", "USUREMOT"):
                        self.assertEqual([], registros, "%s: o conjunto é vazio nesta rodada" % arquivo.name)

    def test_o_livro_do_canal_atm_mostra_o_canal_e_o_acesso_de_cada_linha(self):
        """O livro `canal-atm` roda no motor a cadeia do canal (da coluna `sub_type` à TRANSOPA): a Pix enviada do
        canal `app` sai no canal 01 com o acesso 04, e a TED enviada do canal `caixa` sai no canal 06 com o acesso
        de ATM que a instituição escreveu (02). A ordem do TRANSOPA é canal, produto, acesso (M p.19)."""
        pasta = LEDGER / "canal-atm" / "expected" / "2027-03"
        registros = ler_entrada(pasta, "TRANSOPA")[1:]
        self.assertEqual([("01", "09", "04"), ("06", "03", "02")], [(r[5:7], r[7:9], r[9:11]) for r in registros])
        livro = ler_cenario(LEDGER / "canal-atm")
        # o mutante que tira o 04 de fora do caixa morre na regra do contrato, nos dois modos
        morte = [m["dies"] for m in livro["mutants"] if m["name"] == "acesso fora do caixa"][0]
        self.assertEqual("RPT-0138", morte["refused"]["code"])

    def test_toda_edicao_de_livro_acha_o_texto_no_mapeamento(self):
        """Cada livro de `cadoc6209-ledger` troca texto do mapeamento (`edits` do livro, das rodadas e dos mutantes) e o
        motor recusa a troca cujo texto não está lá, ou está um número de vezes diferente de `count`: o livro inteiro
        para antes de rodar. Aqui cada troca se aplica na ordem do motor (livro, depois rodada ou mutante), com a
        mesma regra de contagem, para que mudar o texto do mapeamento sem mudar o livro fique vermelho no teste
        local. Vermelho antes da correção: o livro `canal-atm` citava o texto antigo do `acessoAtm`."""
        def aplicar(texto, trocas, onde):
            for i, troca in enumerate(trocas or []):
                achou = texto.count(troca["old"])
                self.assertEqual(troca.get("count", 1), achou, "%s: troca %d acha %d vez(es)" % (onde, i + 1, achou))
                texto = texto.replace(troca["old"], troca["new"])
            return texto
        for arquivo in sorted(LEDGER.glob("*/ledger.yaml")):
            livro = yaml.safe_load(arquivo.read_text(encoding="utf-8"))
            nome = arquivo.parent.name
            mapeamento = (ROOT / livro["document"] / livro["mapping"]).resolve().read_text(encoding="utf-8")
            base = aplicar(mapeamento, livro.get("edits"), nome)
            for rodada in livro.get("runs", []):
                aplicar(base, rodada.get("edits"), "%s/%s" % (nome, rodada["name"]))
            for mutante in livro.get("mutants", []):
                aplicar(base, mutante.get("edits"), "%s/mutante %s" % (nome, mutante["name"]))

    def test_a_contagem_da_09_por_transacao_conta_cada_pagamento_diferido(self):
        """Um depósito paga várias tarifas diferidas na mesma transação (`FEE_SETTLEMENT`, uma perna por dívida): a
        referência conta cada pagamento. A cópia por transação agrupa por `type` e soma `cobrancas` só nas linhas a
        crédito; o manual não diz que o pagamento é transação própria."""
        texto = re.sub(r"\s+", " ", MANUAL.read_text(encoding="utf-8"))
        bullet = texto[texto.index("**Uma cobrança com duas pernas de tarifa.**"):]
        bullet = bullet[:bullet.index(" - O mês e o trimestre")]
        self.assertNotIn("é transação própria", bullet)
        self.assertIn("Agrupe por `mes` e `type`", bullet)
        self.assertIn("`CREDIT`", bullet)
        self.assertIn("cada pagamento de tarifa diferida conta um", bullet)

    def test_gabaritos_conferem_com_a_tabela(self):
        for cenario in ENTREGUES:
            self.assertIn(cenario, NUMEROS)
            self.assertTrue((LEDGER / cenario / "expected").is_dir(), "falta a pasta de gabaritos de %s" % cenario)
        # todo gabarito tem a linha dele em NUMEROS: a rodada que entra sem linha escaparia da tabela e da soma
        for pasta in gabaritos_do_ledger():
            cenario = pasta.parent.parent.name
            with self.subTest(gabarito="%s/%s" % (cenario, pasta.name)):
                self.assertIn(cenario, NUMEROS, "o cenário %s tem gabaritos e nenhuma linha em NUMEROS" % cenario)
                self.assertIn(pasta.name, NUMEROS[cenario], "o gabarito %s/%s não tem linha em NUMEROS"
                              % (cenario, pasta.name))
        for cenario, rodadas in NUMEROS.items():
            # a pasta que sumiu falha: pular o cenário esconderia a tabela sem gabarito
            self.assertTrue((LEDGER / cenario).is_dir(), "NUMEROS traz o cenário %s e a pasta dele não existe" % cenario)
            for rodada, numeros in rodadas.items():
                with self.subTest(cenario=cenario, rodada=rodada):
                    pasta = LEDGER / cenario / "expected" / rodada
                    self.assertTrue(pasta.is_dir(), "falta o gabarito de %s/%s" % (cenario, rodada))
                    lido = numeros_da_rodada(pasta)
                    for entrada in ("TRANSOPA", "OPEINTRA"):
                        self.assertEqual(como_decimal(numeros[entrada]), lido[entrada], "%s/%s %s"
                                         % (cenario, rodada, entrada))
                    self.assertEqual(numeros["USUREMOT"], len(ler_entrada(pasta, "USUREMOT")) - 1,
                                     "%s/%s: registros do USUREMOT" % (cenario, rodada))

    def test_o_usuremot_da_ponte_conta_so_ana_nos_dois_modos(self):
        # O livro `usuremot-ponte` escreve o canal (um canal só) e prova três casos nos dois modos do ledger: o pagador
        # da ponte conta (PF internet 1, ana), a devolução de Pix numa rota própria de papel `fora` não faz ninguém
        # usuário (bia, PJ) e a devolução na rota da ponte também não (cia, PF). Os dois modos têm o mesmo gabarito.
        pasta = LEDGER / "usuremot-ponte"
        livro = ler_cenario(pasta)
        self.assertEqual(["validateRoutes", "noRoutes"], livro["ledger"]["modes"])
        self.assertEqual(["2027-03"], [r["name"] for r in livro["runs"]])
        registro = ler_entrada(pasta / "expected" / "2027-03", "USUREMOT")[1]
        # tri (5) e seis contadores de nove dígitos: internet PF, internet PJ, home PF, office PJ, mobile PF, mobile PJ
        contadores = [int(registro[5 + 9 * i:14 + 9 * i]) for i in range(6)]
        self.assertEqual([1, 0, 0, 0, 0, 0], contadores)
        # cada defeito do mapeamento tem um mutante que o USUREMOT acusa; o da rota da ponte só no modo que valida rotas
        mortes = {m["name"]: m["dies"] for m in livro["mutants"]}
        self.assertEqual({"perna alheia na rota da ponte", "ponte na lista do papel fora", "so conta perna com rota"},
                         set(mortes))
        for nome, morte in mortes.items():
            self.assertEqual("USUREMOT.TXT", morte["entry"], nome)
        self.assertEqual(["validateRoutes"], mortes["perna alheia na rota da ponte"]["modes"])
        self.assertEqual(["validateRoutes"], mortes["ponte na lista do papel fora"]["modes"])

    def test_cenarios_t_completos(self):
        # As pastas de caso da família: as que não são nem a referência, nem a mesma titularidade comum, nem as
        # guardas, nem a da perna de ponte do USUREMOT nem a do canal da TRANSOPA (que escrevem o canal e não somam no
        # quadro dos casos). A mesma titularidade (adiada) só entra quando a pasta existe.
        fora_dos_casos = {"referencia", "titular-comum", "guardas-emprestimo", "usuremot-ponte", "canal-atm",
                          "ted-devolucao"}
        esperadas = {"t-pix-ted", "t-contas", "t-tarifas-emprestimos", "t25b-bruto"}
        if (LEDGER / "t-mesma-titularidade").is_dir():
            esperadas.add("t-mesma-titularidade")
        achadas = {p.name for p in LEDGER.iterdir() if p.is_dir() and p.name not in fora_dos_casos}
        self.assertEqual(esperadas, achadas)
        for nome in sorted(esperadas):
            with self.subTest(cenario=nome):
                self.assertTrue((LEDGER / nome / "ledger.yaml").is_file())
                self.assertTrue((LEDGER / nome / "expected").is_dir(), "falta a pasta de gabaritos de %s" % nome)
                self.assertIn(nome, NUMEROS)

    def test_tabela_soma_o_esperado(self):
        soma = {}
        for cenario, rodadas in NUMEROS.items():
            if not cenario.startswith("t-"):
                continue
            for rodada, numeros in rodadas.items():
                for entrada in ("TRANSOPA", "OPEINTRA"):
                    for codigo, (q, v) in numeros[entrada].items():
                        antes = soma.setdefault(rodada, {}).setdefault(entrada, {}).get(codigo, (0, Decimal(0)))
                        soma[rodada][entrada][codigo] = (antes[0] + q, antes[1] + Decimal(v))
        esperado = {}
        for rodada, entradas in ESPERADO.items():
            for entrada, tabela in entradas.items():
                for codigo, (q, v) in tabela.items():
                    esperado.setdefault(rodada, {}).setdefault(entrada, {})[codigo] = (q, Decimal(v))
        if "t-mesma-titularidade" not in NUMEROS:
            for rodada, entradas in MESMA_TITULARIDADE.items():
                for entrada, tabela in entradas.items():
                    for codigo, (q, v) in tabela.items():
                        antes = esperado[rodada][entrada][codigo]
                        esperado[rodada][entrada][codigo] = (antes[0] - q, antes[1] - Decimal(v))
        self.assertEqual(esperado, soma)


if __name__ == "__main__":
    unittest.main()
