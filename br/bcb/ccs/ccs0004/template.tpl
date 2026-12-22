{# reporter:output-encoding=utf-16be #}<?xml version="1.0"?>
{%- comment %}
CCS0004 — o participante informa as pessoas vinculadas a uma conta (resposta ao CCS0003). Porte de
br-ccs reporter-templates/ccs0004.tpl (sha256 3ddbf22b…) para os conjuntos do contrato.
Estrutura: CCS0004.xsd v5.13 (DOC/BCMSG/SISMSG; obs. 1-4). SitCt: 1 Ativa, 2 Inexistente, 3 Encerrada, 4 Sob Liminar.
O template responde SÓ a agência consultada; os conjuntos (as linhas) levam todas as agências para o br-ccs.
Agência canônica (sameBranch do br-ccs): sem espaços, só dígitos, comparada como número ("0001" é "1");
instrumento sem agência ou com agência não numérica nunca casa (DR-33; a AgIF do BCB é numérica).
Referência (CCS0004 obs. 3): a data fim do pedido, ou a data de movimento da tentativa sem período
(CCS0003 obs. 1, "data corrente"). Período: [data início, referência]; sem período, [referência, referência].
Precedência (negative.Decide do br-ccs): 2 (nenhum instrumento na agência, ou toda abertura informada
posterior à referência) > 4 (todo vínculo do período sob liminar) > 3/1. Sem vínculo no período e não
encerrada até a referência é a divergência c4: recusa. 1 e 3 exigem um instrumento só na agência.
DR-11: a pessoa sob liminar é omitida. DtFimVinc só quando o fim é até a referência.
Titular: com `titularInicio` (a fonte guarda o vínculo dele com datas próprias) o vínculo é o dele, com o mesmo
corte de período das partes (CCS0004 obs. 4: relacionamentos ativos ou encerrados no período pesquisado); sem ele
(o Midaz) o titular vale pela vida da conta, do dia de início da conta (a abertura ou, sem abertura, a criação do
instrumento) ao encerramento: o mesmo dia corta o período e sai como `DtIniVinc`, e o titular de uma conta sem
abertura criada depois da referência não entra no período, como no arquivo de hoje do br-ccs. O que decide a
resposta (SitCt 2, 4 ou a divergência c4) conta esse titular desde sempre, como o `Decide` do br-ccs (`holder_counted`):
a criação só escolhe quem o arquivo imprime.
{% endcomment -%}
{%- if alvo.tipo != "by_account" %}{% fail "CCS0004 answers only a by-account detail request" %}{% endif -%}
{%- set nci = cabecalho.numCtrlIF -%}
{%- if not nci %}{% fail "NumCtrlIF not stamped on this detail request" %}{% endif -%}
{%- set nuop = cabecalho.nuop -%}
{%- if not nuop %}{% fail "answer NUOp not stamped for this detail request" %}{% endif -%}
{%- if not alvo.dataMovimento %}{% fail "movement date not captured for this attempt" %}{% endif -%}
{%- set ps = alvo.dataInicio -%}
{%- set pe = alvo.dataFim -%}
{%- if (ps and not pe) or (pe and not ps) %}{% fail "requested period is incomplete for this detail request" %}{% endif -%}
{%- if pe %}{% set ref = pe|cut:"-"|integer %}{% else %}{% set ref = alvo.dataMovimento|cut:"-"|integer %}{% endif -%}
{%- if ps %}{% set from = ps|cut:"-"|integer %}{% else %}{% set from = ref %}{% endif -%}
{%- comment %}Retrato de liminares: nenhuma linha é captura que não rodou; hash sem documento é BLOCK ilegível.{% endcomment -%}
{%- if not liminares %}{% fail "injunction portrait not captured for this attempt" %}{% endif -%}
{%- for i in liminares %}{% if i.documentoHash and not i.documento %}{% fail "injunction portrait has a BLOCK with no readable document" %}{% endif %}{% endfor -%}
{%- set ag = alvo.agencia|integer -%}
{%- macro nondigits(x) -%}{{ x|cut:"0"|cut:"1"|cut:"2"|cut:"3"|cut:"4"|cut:"5"|cut:"6"|cut:"7"|cut:"8"|cut:"9" }}{%- endmacro -%}
{%- macro in_branch(c, ag) -%}
{%- if c.agencia %}{% set b = c.agencia|cut:" " %}{% if b and nondigits(b)|length == 0 and b|integer == ag %}s{% endif %}{% endif -%}
{%- endmacro -%}
{%- macro under_injunction(doc) -%}
{%- set d = doc|cut:"."|cut:"/"|cut:"-"|cut:" " -%}
{%- for i in liminares %}{% if d and i.documento == d %}s{% endif %}{% endfor -%}
{%- endmacro -%}
{%- comment %}Fim do vínculo do titular: o do próprio vínculo (`titularFim`) ou, sem ele, o encerramento da conta; se a conta encerrou antes do fim do vínculo, o encerramento (o que vier primeiro); vazio é aberto.{% endcomment -%}
{%- macro holder_end(c) -%}
{%- if c.titularFim and c.encerramento and c.encerramento|cut:"-"|integer < c.titularFim|cut:"-"|integer %}{{ c.encerramento }}{% elif c.titularFim %}{{ c.titularFim }}{% elif c.encerramento %}{{ c.encerramento }}{% endif -%}
{%- endmacro -%}
{%- comment %}Dia de início da conta: a abertura ou, sem abertura, a criação do instrumento (dia UTC). É a data que o `DtIniVinc` imprime e a que corta o período do titular que não traz `titularInicio`.{% endcomment -%}
{%- macro start_day(a) -%}
{%- if a.abertura %}{{ a.aberturaDia|date:"2006-01-02" }}{% else %}{{ a.criadoEm }}{% endif -%}
{%- endmacro -%}
{%- comment %}Vínculo do titular, intervalo fechado. O início é o próprio (`titularInicio`) ou, sem ele, o dia de início da conta (`start_day`: a abertura ou, sem abertura, a criação do instrumento), o mesmo que o `DtIniVinc` imprime. O fim é `holder_end`: o do vínculo ou o encerramento da conta, o que vier primeiro. Cada data se trata por si: só uma informada vale como a da conta na outra. Sem início (base externa sem abertura, sem criação e sem `titularInicio`: o vínculo conta como do período e a recusa de dado o barra) ou com `titularInicio` depois do fim, a recusa de dado em `conta` (o `titularInicio` só existe no mapeamento da base externa).{% endcomment -%}
{%- macro holder_link(c, from, ref) -%}
{%- if c.titularInicio %}
{%- if c.titularInicio|cut:"-"|integer <= ref and (holder_end(c)|length == 0 or holder_end(c)|cut:"-"|integer >= from) %}s{% endif -%}
{%- elif (start_day(c)|length == 0 or start_day(c)|cut:"-"|integer <= ref) and (holder_end(c)|length == 0 or holder_end(c)|cut:"-"|integer >= from) %}s{% endif -%}
{%- endmacro -%}
{%- comment %}Vínculo do titular que o br-ccs conta para decidir a resposta (SitCt 2, 4 ou a divergência c4), `Link` do `crmscope` do br-ccs: o início é o próprio (`titularInicio`) ou a abertura informada; sem nenhum dos dois o vínculo vale desde sempre, e a criação do instrumento não entra. É `holder_link` sem o corte pelo dia de criação, que só decide quem o arquivo imprime.{% endcomment -%}
{%- macro holder_counted(c, from, ref) -%}
{%- if c.titularInicio %}
{%- if c.titularInicio|cut:"-"|integer <= ref and (holder_end(c)|length == 0 or holder_end(c)|cut:"-"|integer >= from) %}s{% endif -%}
{%- elif (not c.abertura or c.aberturaDia|date:"20060102"|integer <= ref) and (holder_end(c)|length == 0 or holder_end(c)|cut:"-"|integer >= from) %}s{% endif -%}
{%- endmacro -%}
{%- macro party_link(p, from, ref) -%}
{%- if p.inicio|cut:"-"|integer <= ref and (not p.fim or p.fim|cut:"-"|integer >= from) %}s{% endif -%}
{%- endmacro -%}
{%- macro n_branch(ag) -%}{% for c in contas %}{{ in_branch(c, ag) }}{% endfor %}{%- endmacro -%}
{%- macro stated_open(ag) -%}{% for c in contas %}{% if in_branch(c, ag)|length and c.abertura %}s{% endif %}{% endfor %}{%- endmacro -%}
{%- macro late_open(ag, ref) -%}{% for c in contas %}{% if in_branch(c, ag)|length and c.abertura and c.aberturaDia|date:"20060102"|integer > ref %}s{% endif %}{% endfor %}{%- endmacro -%}
{%- macro closed_by(ag, ref) -%}{% for c in contas %}{% if in_branch(c, ag)|length and c.encerramento and c.encerramento|cut:"-"|integer <= ref %}s{% endif %}{% endfor %}{%- endmacro -%}
{%- comment %}Nenhum `set x = macro(...)`: a conferência estrita do layout curado não toma esse nome como introduzido (RPT-0141). As contagens vão inline e o que depende do instrumento entra como parâmetro de macro.{% endcomment -%}
{%- comment %}Um "s" por vínculo do período (titular de cada instrumento da agência e todas as partes dele, como os Links do br-ccs) e outro por vínculo bloqueado.{% endcomment -%}
{%- macro reportable(ag, from, ref) -%}
{%- for c in contas %}{% if in_branch(c, ag)|length %}{{ holder_counted(c, from, ref) }}{% for p in partes %}{% if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId %}{{ party_link(p, from, ref) }}{% endif %}{% endfor %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro blocked(ag, from, ref) -%}
{%- for c in contas %}{% if in_branch(c, ag)|length %}{% if holder_counted(c, from, ref)|length and under_injunction(c.titularDocumento)|length %}s{% endif %}{% for p in partes %}{% if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and party_link(p, from, ref)|length and under_injunction(p.documento)|length %}s{% endif %}{% endfor %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro holder_doc(a) -%}
{%- for t in titulares %}{% if t.fonte == a.fonte and t.titularId == a.titularId %}{{ t.documento|cut:"."|cut:"/"|cut:"-"|cut:" " }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro holder_name(a) -%}
{%- for t in titulares %}{% if t.fonte == a.fonte and t.titularId == a.titularId %}{{ t.nome }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- comment %}TpBDV pelo tipo regulatório (mesma tabela do ACCS005); tipo sem mapa recusa.{% endcomment -%}
{%- macro tp_bdv(a) -%}
{%- set t = a.tipoConta|upper -%}
{%- if t == "DEPOSIT" %}1{% elif t == "SAVINGS" %}2{% elif t == "INVESTMENT" %}3{% elif t == "OTHER_FINANCIAL_INVESTMENTS" %}4{% elif t == "NON_RESIDENT" %}5{% elif t == "PAYMENT" %}6{% endif -%}
{%- endmacro -%}
{%- comment %}TpVinc pelo papel da parte (Dicionário de Domínios do BCB: 1 Titular, 2 Co-Titular, 3 Outros). PRIMARY_HOLDER numa parte é o cotitular (2): o titular do instrumento vem de `titulares.documento` (`holder_doc`) e sai com 1 pelo próprio documento, fora desta tradução e da lista de partes impressas (`pd != hd`).{% endcomment -%}{%- macro tp_vinc(p) -%}
{%- if p.papel == "PRIMARY_HOLDER" %}2{% elif p.papel == "RESPONSIBLE_PARTY" or p.papel == "LEGAL_REPRESENTATIVE" %}3{% endif -%}
{%- endmacro -%}
{%- macro holder_start(a) -%}
{%- if a.titularInicio %}{{ a.titularInicio }}{% else %}{{ start_day(a) }}{% endif -%}
{%- endmacro -%}
{%- macro tp_pessoa(d) -%}
{%- if d|length == 11 %}F{% elif d|length == 14 %}J{% endif -%}
{%- endmacro -%}
{%- comment %}Uma parte entra na lista das outras pessoas se não é o titular (`pd != hd`). A parte com o documento do titular, na conta da fonte que guarda o titular com datas próprias (`fonte` `base-externa`; decide a fonte, e não haver data no vínculo, porque o `titularInicio` pode vir vazio), entra também quando o vínculo de titular não está no período: o ex-titular que ficou como representante, sem sucessor, é listado pelo vínculo de parte que cai no período, e o titular vigente nunca some da lista. Com o vínculo de titular no período ele sai uma vez, como titular, como no cadastro do Midaz (que não tem datas próprias do titular: vale sempre `pd != hd`).{% endcomment -%}
{%- macro other_person(a, pd, hd, from, ref) -%}
{%- if pd != hd or (a.fonte == "base-externa" and holder_link(a, from, ref)|length == 0) %}s{% endif -%}
{%- endmacro -%}
{%- comment %}Pessoas que a resposta lista: o titular e cada outra parte, no período e fora de liminar.{% endcomment -%}
{%- macro visible_persons(a, hd, from, ref) -%}
{%- if holder_link(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 %}s{% endif -%}
{%- for p in partes %}{% if p.fonte == a.fonte and p.instrumentoId == a.instrumentoId %}{% set pd = p.documento|cut:"."|cut:"/"|cut:"-"|cut:" " %}{% if other_person(a, pd, hd, from, ref)|length != 0 and party_link(p, from, ref)|length != 0 and under_injunction(pd)|length == 0 %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- comment %}O Grupo_CCS0004_Conta de SitCt 1 ou 3 do instrumento a; hd e tp chegam como parâmetros.{% endcomment -%}
{%- macro conta(a, hd, tp, sit, from, ref) -%}
{%- if hd|length == 0 %}{% fail "relationship instrument without a referenced holder" %}{% endif -%}
{%- if tp|length == 0 %}{% fail "relationship instrument with an unmapped account type" %}{% endif -%}
{%- if sit == 1 and visible_persons(a, hd, from, ref)|length == 0 %}{% fail "by-account response would list no person" %}{% endif -%}
{%- if holder_link(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 and tp_pessoa(hd)|length == 0 %}{% fail "bound person document is neither a CPF nor a CNPJ" %}{% endif -%}{%- if holder_link(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 and holder_start(a)|length == 0 %}{% fail "holder link without a start date" %}{% endif -%}{%- if a.titularInicio and holder_link(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 and holder_end(a)|length != 0 and a.titularInicio|cut:"-"|integer > holder_end(a)|cut:"-"|integer %}{% fail "holder link starts after its end or after the account closing" %}{% endif -%}
{%- for p in partes %}{% if p.fonte == a.fonte and p.instrumentoId == a.instrumentoId %}{% set pd = p.documento|cut:"."|cut:"/"|cut:"-"|cut:" " %}{% if other_person(a, pd, hd, from, ref)|length != 0 and party_link(p, from, ref)|length != 0 and under_injunction(pd)|length == 0 %}{% if tp_vinc(p)|length == 0 %}{% fail "related party with an unmapped role" %}{% endif %}{% if tp_pessoa(pd)|length == 0 %}{% fail "bound person document is neither a CPF nor a CNPJ" %}{% endif %}{% endif %}{% endif %}{% endfor %}
      <CNPJBasePart>{{ a.documentoParticipante|cut:"."|cut:"/"|cut:"-"|cut:" "|slice:":8" }}</CNPJBasePart>
      <NumCtrlCCSOr>{{ cabecalho.numCtrlCCSOr }}</NumCtrlCCSOr>
      <Grupo_CCS0004_Conta>
        <SitCt>{{ sit }}</SitCt>
        <TpBDV>{{ tp }}</TpBDV>
{%- if holder_link(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 %}
        <Grupo_CCS0004_Pessoa>
          <TpPessoa>{{ tp_pessoa(hd) }}</TpPessoa>
          <CNPJ_CPFPessoa>{{ hd }}</CNPJ_CPFPessoa>
          <NomPessoa>{{ holder_name(a) }}</NomPessoa>
          <TpVincBDV>1</TpVincBDV>
          <DtIniVinc>{{ holder_start(a) }}</DtIniVinc>
{%- if holder_end(a)|length != 0 and holder_end(a)|cut:"-"|integer <= ref %}
          <DtFimVinc>{{ holder_end(a) }}</DtFimVinc>
{%- endif %}
        </Grupo_CCS0004_Pessoa>
{%- endif %}
{%- for p in partes %}{% if p.fonte == a.fonte and p.instrumentoId == a.instrumentoId %}
{%- set pd = p.documento|cut:"."|cut:"/"|cut:"-"|cut:" " %}
{%- if other_person(a, pd, hd, from, ref)|length != 0 and party_link(p, from, ref)|length != 0 and under_injunction(pd)|length == 0 %}
        <Grupo_CCS0004_Pessoa>
          <TpPessoa>{{ tp_pessoa(pd) }}</TpPessoa>
          <CNPJ_CPFPessoa>{{ pd }}</CNPJ_CPFPessoa>
          <NomPessoa>{{ p.nome }}</NomPessoa>
          <TpVincBDV>{{ tp_vinc(p) }}</TpVincBDV>
          <DtIniVinc>{{ p.inicio }}</DtIniVinc>
{%- if p.fim and p.fim|cut:"-"|integer <= ref %}
          <DtFimVinc>{{ p.fim }}</DtFimVinc>
{%- endif %}
        </Grupo_CCS0004_Pessoa>
{%- endif %}
{%- endif %}{% endfor %}
      </Grupo_CCS0004_Conta>
{%- endmacro -%}
{%- comment %}Titular ANTERIOR de uma conta que trocou de titular (`titularesAnteriores`, que só o mapeamento da base externa preenche): `contas` guarda um titular por instrumento (o vigente), e a observação 4 pede, para período passado, "todos os relacionamentos ativos ou encerrados no período pesquisado". O catálogo ainda não responde esse caso (falta o histórico de titulares): recusa a geração em vez de responder sem o titular da época. Recusa o vínculo que cruza [from, ref] numa conta da agência consultada, com o fim do próprio vínculo ou o encerramento da conta, o que vier primeiro (`former_end`, a regra de `holder_end`); fora do período não recusa. A conta sem titular vigente e com um só titular encerrado não está nesse conjunto: `contas` o traz. Sem isenção de liminar: o conjunto `titularesAnteriores` não traz o documento do titular anterior (`ext_titular_anterior` lê só id, conta, início e fim), e o template não sabe se ele está sob liminar. A recusa vem antes da decisão do `SitCt`, então recusa também quando o titular anterior está sob liminar e seria omitido do arquivo (DR-11), onde a resposta seria `SitCt` 4 (todo vínculo do período sob liminar), `SitCt` 3 (a conta está encerrada na referência) ou `SitCt` 1 sem ele (há outro vínculo livre e a conta segue aberta), na precedência das linhas abaixo. Sem linha em `titularesAnteriores` (o Midaz), nada muda.{% endcomment -%}
{%- macro former_end(v, c) -%}
{%- if v.fim and c.encerramento and c.encerramento|cut:"-"|integer < v.fim|cut:"-"|integer %}{{ c.encerramento }}{% else %}{{ v.fim }}{% endif -%}
{%- endmacro -%}
{%- macro former_holder_in_period(ag, from, ref) -%}
{%- for v in titularesAnteriores %}{% for c in contas %}{% if c.fonte == v.fonte and c.instrumentoId == v.instrumentoId and in_branch(c, ag)|length and (v.inicio|length == 0 or v.inicio|cut:"-"|integer <= ref) and (former_end(v, c)|length == 0 or former_end(v, c)|cut:"-"|integer >= from) %}s{% endif %}{% endfor %}{% endfor -%}
{%- endmacro -%}
{%- if former_holder_in_period(ag, from, ref)|length != 0 %}{% fail "the account had a holder link that ended in the requested period, which this answer does not carry" %}{% endif -%}
{%- if n_branch(ag)|length == 0 or (stated_open(ag)|length > 0 and late_open(ag, ref)|length == stated_open(ag)|length) %}{% set sit = 2 -%}
{%- elif reportable(ag, from, ref)|length > 0 and blocked(ag, from, ref)|length == reportable(ag, from, ref)|length %}{% set sit = 4 -%}
{%- elif reportable(ag, from, ref)|length == 0 and closed_by(ag, ref)|length != n_branch(ag)|length %}{% fail "by-account account with no link in the period and not closed by the reference (c4)" -%}
{%- elif n_branch(ag)|length != 1 %}{% fail "by-account request must resolve to exactly one instrument" -%}
{%- elif closed_by(ag, ref)|length == 1 %}{% set sit = 3 -%}
{%- else %}{% set sit = 1 %}{% endif -%}
<DOC xmlns="http://www.bcb.gov.br/MES/CCS0004.xsd">
  <BCMSG>
    <IdentdEmissor>{{ cabecalho.emissor }}</IdentdEmissor>
    <IdentdDestinatario>{{ cabecalho.destinatario }}</IdentdDestinatario>
    <DomSist>MES01</DomSist>
    <NUOp>{{ nuop }}</NUOp>
  </BCMSG>
  <SISMSG>
    <CCS0004>
      <CodMsg>CCS0004</CodMsg>
      <NumCtrlIF>{{ nci }}</NumCtrlIF>
      <CNPJBaseEntRespons>{{ cabecalho.emissor }}</CNPJBaseEntRespons>
{%- if sit == 2 or sit == 4 %}
      <CNPJBasePart>{{ alvo.cnpjBasePart }}</CNPJBasePart>
      <NumCtrlCCSOr>{{ cabecalho.numCtrlCCSOr }}</NumCtrlCCSOr>
      <Grupo_CCS0004_Conta>
        <SitCt>{{ sit }}</SitCt>
      </Grupo_CCS0004_Conta>
{%- else %}
{%- for a in contas %}{% if in_branch(a, ag)|length %}{{ conta(a, holder_doc(a), tp_bdv(a), sit, from, ref) }}{% endif %}{% endfor %}
{%- endif %}
      <DtMovto>{{ alvo.dataMovimento }}</DtMovto>
    </CCS0004>
  </SISMSG>
</DOC>
