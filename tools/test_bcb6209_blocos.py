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
from pathlib import Path

import yaml

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import bcb6209_blocos as gerador  # noqa: E402

DOC = ROOT / "br" / "bcb" / "cadoc-6209"
REFERENCIA = DOC / "binding.example.yaml"
MANUAL = DOC / "manual.md"

# As respostas do cliente que não são do canal: o que a implantação escreve de uma vez (síntese, sem pessoa real).
RESPOSTAS = {
    "conferidoEm": "2027-03",
    "ispb": None,
    "acessoAtm": "04",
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

# As doze lacunas da referência e o texto de cada uma (a referência é o árbitro dos textos).
LACUNAS_DA_REFERENCIA = {
    "caixasEletronicos": "Escreva os caixas eletrônicos no último dia do trimestre; ou declare que não há",
    "cartoes": "Escreva os cartões por função e bandeira no último dia do trimestre; ou declare que não há",
    "contatos": "Escreva os quatro contatos: D (diretor), T1 e T2 (técnicos) e I (e-mail institucional)",
    "institution.conferidoEm": "Escreva o trimestre (AAAA-MM) dos dados preenchidos à mão, depois de conferir todos eles",
    "institution.ispb": "Escreva o ISPB da instituição. Se ela não tem ISPB, apague este campo: o arquivo leva a raiz do CNPJ",
    "intrabancariasDeclaradas": (
        "Escreva o crédito rotativo (10, cada acréscimo do saldo usado) e o que a base não guarda; os juros (09) só "
        "quando o razão não os grava; inclua as operações das outras empresas do conglomerado; ou declare que não há"
    ),
    "operacoes.acessoAtm": (
        "Depende do canal: 04 fora do caixa eletrônico; 01, 02 ou 03 no canal 06. Se o canal 06 tem mais de um tipo "
        "de acesso, declare essas operações em `operacoesDeclaradas`"
    ),
    "operacoes.canal": (
        "O Midaz não guarda o canal. Diga de onde ele sai: a coluna `sub_type` ou `scheme` da transação, a metadata "
        "que a instituição preenche, ou a rota (só se as rotas forem por canal). Valor fixo só para instituição com "
        "um canal só"
    ),
    "operacoesDeclaradas": (
        "Escreva as consultas de saldo e extrato (05), as outras operações não financeiras (07) e o que a base não "
        "guarda; declare o TRANSOPA de outra empresa do conglomerado só se nenhuma fonte adicional o lê; ou declare "
        "que não há"
    ),
    "participantes": "Escreva as instituições do conglomerado, a líder inclusive; ou declare que não há",
    "usuarios.canalRemoto": "O Midaz não guarda o canal. Diga de onde ele sai: internet, home, office ou mobile",
    "usuariosDeclarados": (
        "Escreva os usuários que a base não mostra: quem só consulta ou só recebe alerta por SMS, e todo usuário de "
        "home e office banking; declare outra empresa do conglomerado só no que nenhuma fonte adicional lê; os "
        "tomadores sem uso no canal de toda empresa, da lista dos tomadores sem uso que a implantação entrega, "
        "entram aqui, salvo se quem aprova adotar a leitura literal (`manual.md`); em `cotitulares`, escreva os "
        "cotitulares que usaram o canal (por conta usada no canal, os titulares que movimentaram essa conta no "
        "canal, menos um, que o padrão já contou), só de contas que `usuarios` contou na mesma chave; o cotitular "
        "de conta que só existe aqui (só consulta, SMS, home, office, outra empresa) vai em `quantidade`, com "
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
}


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

    def registrar(self, nome, texto, base=None):
        gerador.registrar(nome, lambda pares=None, _t=texto: _t, base=base)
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
        saida = gerador.montar(ref, [], RESPOSTAS)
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
        self.assertTrue(gerador.consultas_do_texto(saida)["tipos_de_conta"].count(" c") >= 1)
        with self.assertRaises(ValueError):
            gerador.montar(ref, ["teste-c", "teste-a"], None)
        with self.assertRaises(ValueError):
            gerador.montar(ref, ["teste-b", "teste-c"], None)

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

    def test_variantes_tem_as_lacunas_esperadas(self):
        ref = ler_referencia()
        for nome, v in VARIANTES.items():
            self.assertEqual(v["lacunas"], gerador.lacunas(gerador.montar(ref, v["blocos"], v["respostas"])), nome)

    def test_variantes_guardam_o_canal(self):
        ref = ler_referencia()
        feitas = 0
        for nome, v in VARIANTES.items():
            if not any(gerador.BLOCOS[b]["canal"] for b in v["blocos"]):
                continue
            feitas += 1
            dados = yaml.safe_load(gerador.montar(ref, v["blocos"], v["respostas"]))
            q = {x["name"]: x for x in dados["queries"]}

            def agrupa(n):
                return q[n]["aggregate"]["groupBy"]

            for n in ("operacoes_por_mes", "liberacoes_trimestre", "operacoes_com_liberacoes", "operacoes_trimestre",
                      "uso_por_mes", "uso_de_liberacoes", "uso_com_liberacoes", "uso_por_conta"):
                self.assertIn("canal", agrupa(n), "%s: %s" % (nome, n))
            for n in ("operacoes_por_mes", "operacoes_com_liberacoes", "uso_por_mes", "uso_com_liberacoes"):
                self.assertEqual("mes", agrupa(n)[-1], "%s: %s" % (nome, n))
            for n in ("operacoes_com_liberacoes", "uso_com_liberacoes"):
                for correndo in q[n]["aggregate"]["running"]:
                    self.assertEqual("canal", correndo["opening"]["match"]["canal"], "%s: %s" % (nome, n))
            for n, consulta in q.items():
                computa = [c for c in consulta.get("compute") or [] if c.get("as") == "canal"]
                if not computa:
                    continue
                # o `case` que leva ao código fica numa composição, nunca numa leitura de tabela
                self.assertIn("from", consulta, "%s: %s calcula o canal numa leitura de tabela" % (nome, n))
                self.assertNotIn("table", consulta, "%s: %s" % (nome, n))
                if n in ("liberacoes_trimestre", "uso_de_liberacoes"):
                    continue
                cadeia, atual = [consulta], consulta
                while atual.get("from") in q:
                    atual = q[atual["from"]]
                    cadeia.append(atual)
                filtro = {"field": "produto", "operator": "nin", "values": ["fora"]}
                self.assertTrue(any(filtro in (c.get("filters") or []) for c in cadeia), "%s: %s" % (nome, n))
                # o `case` vem depois do filtro: a própria consulta o traz, ou uma da cadeia que a alimenta
                self.assertTrue(any(c.get("filters") and filtro in c["filters"] for c in cadeia), "%s: %s" % (nome, n))
        self.assertGreaterEqual(feitas, 1)

    def test_canal_metadado(self):
        texto = gerador.bloco("canal-metadado")
        self.assertTrue(texto.startswith("# bloco canal-metadado\n"))
        self.assertTrue(gerador.BLOCOS["canal-metadado"]["canal"])
        self.assertIsNone(gerador.BLOCOS["canal-metadado"]["base"])
        q = {x["name"]: x for x in yaml.safe_load(texto)["queries"]}
        # três consultas por leitura: a leitura por transação, o canal da transação e a composição que junta
        for leitura, nome_da_leitura in (("lancamentos", "lancamentos_por_transacao"),
                                         ("liberacoes_lidas", "liberacoes_por_transacao"),
                                         ("uso_lido", "uso_por_transacao")):
            por_transacao = q[nome_da_leitura]
            self.assertIn("table", por_transacao)
            composicao = q[leitura]
            self.assertEqual(por_transacao["name"], composicao["from"])
            self.assertEqual([{"query": "canal_da_transacao", "match": {"transaction_id": "transacaoDoCanal"}}],
                             composicao["join"])
            self.assertNotIn("table", composicao)
            self.assertNotIn("compute", composicao)
        canal = q["canal_da_transacao"]
        self.assertEqual("midaz_transaction_mongodb", canal["dataSource"])
        self.assertEqual("transaction", canal["table"])
        entradas = canal["filters"][0]["values"]
        self.assertEqual(["lancamentos_por_transacao", "liberacoes_por_transacao", "uso_por_transacao"],
                         [v["query"] for v in entradas])
        self.assertEqual({"transaction_id"}, set(v["column"] for v in entradas))
        # a leitura traz o valor cru e nenhum `case` de código: o documento ausente não recusa aqui
        copia = {c["as"]: c["case"] for c in canal["compute"]}
        self.assertEqual(["canalBruto", "transacaoDoCanal"], sorted(copia))
        for caso in copia.values():
            self.assertEqual(caso["column"], caso["otherwise"]["column"])
        self.assertEqual("metadata.canal", copia["canalBruto"]["column"])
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
        self.assertIn("rotas por fluxo", texto)
        self.assertIn("rotas por canal", texto)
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
        # as liberações leem o canal da metadata; o resto fica no texto do bloco da base
        # as três consultas das liberações, a cadeia do 08 da base e as leituras de conta que filtravam por
        # `liberacoes_lidas` (uma leitura de tabela só se filtra por outra leitura de tabela)
        self.assertEqual({"liberacoes_por_transacao", "liberacoes_lidas", "canal_da_transacao", "liberacoes_trimestre",
                          "operacoes_com_liberacoes", "uso_de_liberacoes", "uso_com_liberacoes", "contas_ativas",
                          "tipos_de_conta", "contas_sem_titular"}, set(q))
        for n in ("contas_ativas", "tipos_de_conta", "contas_sem_titular"):
            self.assertNotIn("{query: liberacoes_lidas,", gerador.consultas_do_texto(texto)[n], n)
        for n in ("liberacoes_trimestre", "operacoes_com_liberacoes", "uso_de_liberacoes", "uso_com_liberacoes"):
            self.assertEqual(coluna[n], q[n], n)
        self.assertEqual([{"query": "liberacoes_por_transacao", "column": "transaction_id"}],
                         q["canal_da_transacao"]["filters"][0]["values"])
        self.assertNotIn("canalBruto", yaml.safe_dump(q["liberacoes_por_transacao"]))
        self.assertEqual("liberacoes_por_transacao", q["liberacoes_lidas"]["from"])
        self.assertIn("PATCH", texto)
        # sem o bloco da base antes, a montagem recusa
        with self.assertRaises(ValueError):
            gerador.montar(ler_referencia(), ["canal-lender", "canal-coluna"], None)
        with self.assertRaises(ValueError):
            gerador.montar(ler_referencia(), ["canal-metadado", "canal-lender"], None)

    def test_o_case_do_canal_nunca_esta_numa_leitura_de_tabela(self):
        ref = ler_referencia()
        for nome, v in VARIANTES.items():
            dados = yaml.safe_load(gerador.montar(ref, v["blocos"], v["respostas"]))
            for q in dados["queries"]:
                for c in q.get("compute") or []:
                    quando = (c.get("case") or {}).get("when") or {}
                    codigos = [x for x in quando.values() if isinstance(x, dict) and "constant" in x]
                    if c["as"] in ("canal", "canalRemoto", "canalConjunto"):
                        self.assertIn("from", q, "%s: %s" % (nome, q["name"]))
                        self.assertNotIn("table", q, "%s: %s" % (nome, q["name"]))
                    if "table" in q and codigos and (c.get("case") or {}).get("column") in ("canalBruto", "rotaTransacao"):
                        self.fail("%s: %s mapeia o canal numa leitura de tabela" % (nome, q["name"]))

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
        # montar com o bloco e as respostas fecha as lacunas; sem o bloco, ficam as duas do canal
        self.assertEqual([], gerador.lacunas(gerador.montar(ref, ["canal-coluna"], RESPOSTAS)))
        self.assertEqual(["operacoes.canal", "usuarios.canalRemoto"], gerador.lacunas(gerador.montar(ref, [], RESPOSTAS)))


class Manual(unittest.TestCase):
    PADRAO = re.compile(r"^```yaml\n(# bloco (\S+)\n.*?)^```$", re.DOTALL | re.MULTILINE)

    def blocos_do_manual(self, texto):
        return [(m.group(2), m.group(1)) for m in self.PADRAO.finditer(texto)]

    def test_blocos_do_manual_iguais_ao_gerador(self):
        texto = MANUAL.read_text(encoding="utf-8")
        achados = self.blocos_do_manual(texto)
        for nome, corpo in achados:
            self.assertEqual(gerador.bloco(nome), corpo, nome)
        # nenhuma linha `# bloco` fora de um bloco bem formado
        marcas = [l for l in texto.split("\n") if l.startswith("# bloco")]
        self.assertEqual(len(achados), len(marcas), "linha `# bloco` mal formada no manual")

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
        self.assertNotIn("--- SKIP", saida)


if __name__ == "__main__":
    unittest.main()
