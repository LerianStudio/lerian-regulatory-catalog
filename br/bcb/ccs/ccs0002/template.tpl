{# reporter:output-encoding=utf-16be #}<?xml version="1.0"?>
{%- comment %}
CCS0002 - Participante informa detalhamento de relacionamento de pessoa (resposta por pessoa ao CCS0001;
o ACCS005 é a forma arquivo, o mesmo corpo neste mesmo modelo de conjuntos).
Leiaute: Catálogo de Mensagens do CCS v5.13, Vol. III (CCS0002, obs 1-7) e CCS0002.xsd. Portado de
br-ccs reporter-templates/ccs0002.tpl para os conjuntos do contrato: alvo, cabecalho, liminares, contas e
partes. As regras de período (DR-22), liminar (obs 3 e 4), titular x vinculado (obs 1 e 2) e campos de
conta (obs 5-7) são as de hoje.

O QUE MUDOU DE NATUREZA: `contas` e `partes` chegam SEM filtro de período (o br-ccs lê as linhas e
decide). Então:
  - as recusas de dado (tipo de conta, agência/conta, papel, pessoa consultada repetida) valem só para o
    BDV que este arquivo IMPRIME, isto é, no período;
  - nenhum BDV no período não recusa mais: o arquivo sai com a situação 02 (ou 01 se a pessoa consultada
    está sob liminar), a mesma forma do emissor negativo do br-ccs, para que a geração termine e as
    linhas existam. Quem decide se a resposta é essa é o br-ccs (negative.Decide + espelho, c4).
Datas chegam como AAAA-MM-DD e se comparam como inteiros AAAAMMDD. `abertura` é texto livre no Midaz:
vale o dia escrito, que o `|date` lê (como hoje); texto que não é data recusa a geração.
{% endcomment -%}
{%- if not alvo or not alvo.attemptId %}{% fail "queried party not captured for this attempt" %}{% endif -%}
{%- if not alvo.documentoConsultado %}{% fail "queried party not captured for this attempt" %}{% endif -%}
{%- if not alvo.dataMovimento %}{% fail "movement date not captured for this attempt" %}{% endif -%}
{%- if not cabecalho %}{% fail "detail request header not captured" %}{% endif -%}
{%- comment %}DR-19: NumCtrlIF por pedido, lido só aqui; vazio recusa (o CCS0002R1/CCS0002E se atribui por ele).{% endcomment -%}
{%- if not cabecalho.numCtrlIF %}{% fail "NumCtrlIF not stamped on this detail request" %}{% endif -%}
{%- if not cabecalho.nuop %}{% fail "answer NUOp not stamped for this detail request" %}{% endif -%}
{%- if not cabecalho.inicioPeriodo or not cabecalho.fimPeriodo %}{% fail "requested period missing for this detail request" %}{% endif -%}
{%- comment %}Retrato de liminares: nenhuma linha = não capturado; hash sem documento legível = bloqueio que não se atravessa.{% endcomment -%}
{%- if not liminares %}{% fail "injunction portrait not captured for this attempt" %}{% endif -%}
{%- for i in liminares %}{% if i.hashDocumento and not i.documento %}{% fail "injunction portrait has a BLOCK with no readable document" %}{% endif %}{% endfor -%}
{%- set cd = alvo.documentoConsultado -%}
{%- set from = cabecalho.inicioPeriodo|cut:"-"|integer -%}
{%- set ref = cabecalho.fimPeriodo|cut:"-"|integer -%}
{%- macro digits(x) -%}{{ x|cut:"."|cut:"/"|cut:"-"|cut:" " }}{%- endmacro -%}
{%- macro under_injunction(doc) -%}
{%- for i in liminares %}{% if doc and i.documento == doc %}s{% endif %}{% endfor -%}
{%- endmacro -%}
{%- comment %}A agência de `contas` e de `partes` é obrigatória, e a conta de pagamento não tem agência, então o binding escreve o marcador `-` (`whenBlank`) no lugar do vazio. O marcador nunca vai ao arquivo: `branch(c)` devolve a agência de verdade ou nada. A agência não liga a parte à conta: é o id do instrumento.{% endcomment -%}
{%- macro branch(c) -%}
{%- if c.agencia != "-" %}{{ c.agencia }}{% endif -%}
{%- endmacro -%}
{%- macro tp_bdv(c) -%}
{%- set t = c.tipoConta|upper -%}
{%- if t == "DEPOSIT" %}1{% elif t == "SAVINGS" %}2{% elif t == "INVESTMENT" %}3{% elif t == "OTHER_FINANCIAL_INVESTMENTS" %}4{% elif t == "NON_RESIDENT" %}5{% elif t == "PAYMENT" %}6{% endif -%}
{%- endmacro -%}
{%- comment %}TpVinc pelo papel da parte (Dicionário de Domínios do BCB: 1 Titular, 2 Co-Titular, 3 Outros). PRIMARY_HOLDER numa parte é o cotitular (2): o titular do instrumento vem de `titularDocumento` e sai com 1 pelo próprio documento, fora desta tradução e da lista de partes impressas (`pd != hd`).{% endcomment -%}{%- macro tp_vinc(p) -%}
{%- if p.papel == "PRIMARY_HOLDER" %}2{% elif p.papel == "RESPONSIBLE_PARTY" or p.papel == "LEGAL_REPRESENTATIVE" %}3{% endif -%}
{%- endmacro -%}
{%- macro party_in_period(p, from, ref) -%}
{%- if p.inicio and p.inicio|cut:"-"|integer <= ref and (not p.fim or p.fim|cut:"-"|integer >= from) %}s{% endif -%}
{%- endmacro -%}
{%- comment %}As linhas de `partes` que são da pessoa consultada na conta `c` (as linhas do mesmo instrumento e da mesma fonte, pelo `instrumentoId` da chave de `contas` e por `fonte`). Na conta da fonte que guarda o titular com datas próprias (`fonte` `base-externa`, que guarda uma linha por vínculo com as datas dele; o `titularInicio` pode vir vazio e não muda a fonte), contam só as linhas no período: o representante com um vínculo antigo e um vigente tem um vínculo no pedido que cobre só o vigente. Na conta do Midaz contam todas as linhas, como no template de hoje, que recusa a pessoa repetida seja qual for o período.{% endcomment -%}
{%- macro party_of(p, c, cd, from, ref) -%}
{%- if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and cd and p.documento == cd and (c.fonte != "base-externa" or party_in_period(p, from, ref)|length != 0) %}s{% endif -%}
{%- endmacro -%}
{%- comment %}As partes de uma conta: as linhas de `partes` do mesmo instrumento e da mesma fonte (`instrumentoId`, a chave de `contas`, e `fonte`: o id de uma fonte pode ser o mesmo texto que o de outra, e a parte de uma fonte não é da conta da outra; a agência e o número da conta não ligam a parte à conta, e duas contas de mesmo número têm as suas partes).{% endcomment -%}
{%- macro party_hits(c, cd, from, ref) -%}
{%- for p in partes %}{% if party_of(p, c, cd, from, ref)|length != 0 %}s{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro party_name(c, cd, from, ref) -%}
{%- for p in partes %}{% if party_of(p, c, cd, from, ref)|length != 0 %}{{ p.nome }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro party_tp(c, cd, from, ref) -%}
{%- for p in partes %}{% if party_of(p, c, cd, from, ref)|length != 0 %}{{ tp_vinc(p) }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro party_start(c, cd, from, ref) -%}
{%- for p in partes %}{% if party_of(p, c, cd, from, ref)|length != 0 %}{{ p.inicio }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro party_end(c, cd, from, ref) -%}
{%- for p in partes %}{% if party_of(p, c, cd, from, ref)|length != 0 and p.fim and p.fim|cut:"-"|integer <= ref %}{{ p.fim }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro start_day(c) -%}
{%- if c.abertura %}{{ c.aberturaDia|date:"2006-01-02" }}{% else %}{{ c.criacao }}{% endif -%}
{%- endmacro -%}
{%- comment %}Vínculo do titular: o início é o próprio (`titularInicio`) ou, sem ele, a abertura da conta (ou a criação); o fim é o próprio (`titularFim`) ou, sem ele, o encerramento da conta, e se a conta encerrou antes do fim do vínculo, o encerramento (o que vier primeiro); vazio é aberto. Cada data se trata por si: só uma informada vale como a da conta na outra. Com `titularInicio` ou `titularFim`, o início que o arquivo imprime (`holder_start`) depois do fim é a recusa de dado abaixo (as datas próprias do vínculo só existem no mapeamento da base externa).{% endcomment -%}
{%- macro holder_start(c) -%}
{%- if c.titularInicio %}{{ c.titularInicio }}{% else %}{{ start_day(c) }}{% endif -%}
{%- endmacro -%}
{%- macro holder_end(c) -%}
{%- if c.titularFim and c.encerramento and c.encerramento|cut:"-"|integer < c.titularFim|cut:"-"|integer %}{{ c.encerramento }}{% elif c.titularFim %}{{ c.titularFim }}{% elif c.encerramento %}{{ c.encerramento }}{% endif -%}
{%- endmacro -%}
{%- comment %}DR-22 regra 1: um vínculo entra só se [início, fim] cruza [from, ref]; fim ausente é aberto. O titular entra pela mesma regra, com as datas do próprio vínculo quando a fonte as tem.{% endcomment -%}
{%- macro holder_in_period(c, from, ref) -%}
{%- if holder_start(c)|length != 0 and holder_start(c)|cut:"-"|integer <= ref and (holder_end(c)|length == 0 or holder_end(c)|cut:"-"|integer >= from) %}s{% endif -%}
{%- endmacro -%}
{%- macro party_cd_in_period(c, cd, from, ref) -%}
{%- for p in partes %}{% if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and cd and p.documento == cd %}{{ party_in_period(p, from, ref) }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- comment %}A pessoa consultada que é o titular da conta é julgada pelo vínculo de titular. Na conta da fonte que guarda o titular com datas próprias (`fonte` `base-externa`; decide a fonte, e não haver data no vínculo, porque o `titularInicio` pode vir vazio), o titular que terminou antes do período e que é hoje parte da mesma conta (o ex-titular que ficou como representante, sem sucessor) é julgado pelo vínculo que cai no período, o de parte: sem isso a resposta sairia 02 com um vínculo dela no período. Na conta do Midaz vale sempre o vínculo de titular, como hoje.{% endcomment -%}
{%- macro as_holder(c, hd, cd, from, ref) -%}
{%- if cd and hd == cd and (c.fonte != "base-externa" or holder_in_period(c, from, ref)|length != 0) %}s{% endif -%}
{%- endmacro -%}
{%- macro bdv_in_period(c, hd, cd, from, ref) -%}
{%- if as_holder(c, hd, cd, from, ref)|length != 0 %}{{ holder_in_period(c, from, ref) }}{% else %}{{ party_cd_in_period(c, cd, from, ref) }}{% endif -%}
{%- endmacro -%}
{%- comment %}Vínculo de titular ENCERRADO (`titularesEncerrados`, que só o mapeamento da base externa preenche): o de cada conta da base externa que a resposta pode trazer, isto é, as contas que a pessoa consultada alcança (como titular vigente ou como parte) e aquelas em que ela só foi titular por um vínculo encerrado. `contas` guarda um titular por conta (o vigente ou, sem vigente, o encerrado), e a leitura por CPF/CNPJ só acha o titular vigente e as partes: a pessoa que foi titular só por um vínculo encerrado não chega a `contas`, e a resposta sairia 02 (relacionamento inexistente) ainda que o vínculo caia no período pedido; e a conta que trocou de titular sai sem o titular da época. O catálogo ainda não responde esses casos (falta o histórico de titulares): recusa a geração em vez de responder errado. Recusa o vínculo que cruza [from, ref], com o fim do próprio vínculo ou o encerramento da conta, o que vier primeiro (`former_end`, a regra de `holder_end`), e que `contas` não traz como o titular dele (mesma conta, mesmo documento, mesmo início), em dois casos: o vínculo é da pessoa consultada, ou a conta está na resposta, isto é, o BDV dela sai (`bdv_in_period`) e sairia sem o titular que terminou no período. Fora do período não recusa, e a conta que a resposta não imprime não recusa. A pessoa sob liminar também não recusa: o BDV dela leva só a situação 01 (obs 3) e nenhuma informação da pessoa sai, com ou sem a conta do vínculo encerrado. O que muda com a conta é a contagem de grupos: o arquivo traz um grupo 01 por BDV do período, então sem essa conta há um grupo 01 a menos (a pessoa sem outro BDV sai com um grupo 01 só, com ou sem a conta, pelo ramo sem BDV); quantos grupos 01 o regulador espera é sem fonte. Sem linha em `titularesEncerrados` (o Midaz), nada muda.{% endcomment -%}
{%- macro former_end(v) -%}
{%- if v.fim and v.encerramento and v.encerramento|cut:"-"|integer < v.fim|cut:"-"|integer %}{{ v.encerramento }}{% else %}{{ v.fim }}{% endif -%}
{%- endmacro -%}
{%- macro former_holder_answered(v) -%}
{%- for c in contas %}{% if c.fonte == v.fonte and c.instrumentoId == v.instrumentoId and c.titularDocumento == v.documento and c.titularInicio == v.inicio %}s{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro former_holder_account_printed(v, cd, from, ref) -%}
{%- for c in contas %}{% if c.fonte == v.fonte and c.instrumentoId == v.instrumentoId %}{{ bdv_in_period(c, c.titularDocumento, cd, from, ref) }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- comment %}A agência e o número de duas fontes são o mesmo valor como a consolidação de `contas` os junta com `equal`: o mesmo texto (o vazio dos dois é o mesmo texto), ou os dois lidos como número e iguais. Então `0001` e `1`, `0123456` e `123456`, `1.00` e `1`, `00` e `0` são o mesmo valor, e `12345-6` e `123456` não são (o hífen não se lê como número; com as duas linhas de `contas` a consolidação recusa, RPT-0143). O valor que a limpeza de zeros do motor reescreveria (`1.00`) chega cercado por um marcador, que `bare` tira antes de ler o número (o texto igual se compara como chegou, e dois iguais chegam cercados do mesmo jeito). O `|float` lê o que a consolidação lê como número (sinal, ponto, expoente, algarismos; o espaço e a tabulação de fora do número são tirados) e aproxima: dois números de mais de 15 algarismos que só diferem depois deles contam como iguais (a recusa a mais), e o zero escrito com expoente (`0e5`) ou cercado de outro espaço em branco que não o espaço e a tabulação (a quebra de linha, o espaço sem quebra) não é lido como igual a `0`. Um valor que não se lê como número (sem algarismo, ou com letra ou hífen no meio) só é o mesmo se for o mesmo texto. Uma macro não liga o resultado de outra a um nome (`set` ou `with`): o valor passa de uma macro à outra como argumento.{% endcomment -%}
{%- macro bare(v) -%}{%- set p = v|split:"#(" -%}{%- if p|length == 2 %}{{ p|last|split:")#"|first|cut:" "|cut:"	" }}{% else %}{{ v|cut:" "|cut:"	" }}{% endif -%}{%- endmacro -%}
{%- macro nondigits(x) -%}{{ x|cut:"0"|cut:"1"|cut:"2"|cut:"3"|cut:"4"|cut:"5"|cut:"6"|cut:"7"|cut:"8"|cut:"9" }}{%- endmacro -%}
{%- macro reads_as_number(w) -%}{%- if w|length != 0 and nondigits(w)|length != w|length and nondigits(w|cut:"."|cut:"+"|cut:"-"|cut:"e"|cut:"E")|length == 0 %}s{% endif -%}{%- endmacro -%}
{%- macro zero_value(w) -%}{%- if w|cut:"1"|cut:"2"|cut:"3"|cut:"4"|cut:"5"|cut:"6"|cut:"7"|cut:"8"|cut:"9"|cut:"e"|cut:"E"|length == w|length %}s{% endif -%}{%- endmacro -%}
{%- macro same_number(wa, wb) -%}{%- if reads_as_number(wa)|length != 0 and reads_as_number(wb)|length != 0 and wa|float == wb|float and (wa|float > 0 or wa|float < 0 or (zero_value(wa)|length != 0 and zero_value(wb)|length != 0)) %}s{% endif -%}{%- endmacro -%}
{%- macro same_value(a, b) -%}{%- if a == b %}s{% elif same_number(bare(a), bare(b))|length != 0 %}s{% endif -%}{%- endmacro -%}
{%- macro same_account(c, x) -%}{% if same_value(c.agencia, x.agencia)|length != 0 and same_value(c.conta, x.conta)|length != 0 %}s{% endif %}{%- endmacro -%}
{%- comment %}A mesma conta nas duas bases: a premissa é que uma conta vive numa base só, e `contas` une pelo id do instrumento, então com o mesmo id nas duas fontes a conta é uma só e vale a da primeira (a do Midaz). Uma linha de `partes` ou de `titularesEncerrados` de uma fonte que tem o id, a agência e o número de uma conta que ficou com a outra fonte é um vínculo da mesma conta que o BDV dela não traz. A geração recusa só quando essa linha SAIRIA da resposta se não fosse descartada: a pessoa consultada não está sob liminar, a linha cai no período pedido (a parte pelas datas dela, como `party_in_period`; o vínculo de titular encerrado pelas condições da recusa do vínculo encerrado logo abaixo, `former_end`) e o corpo do template imprimiria a linha na cópia da conta da outra fonte. O vínculo de titular encerrado conta quando o BDV da conta sai (`bdv_in_period`, a conta da outra fonte: `bdv_of_the_same_account_in_other_source`). A parte conta pelo que a cópia imprime para ela (`printed_party_of_the_same_account_in_other_source`: o que o corpo imprime para a linha na cópia e, onde a cópia não imprime BDV nenhum, a linha do próprio titular que a resposta deixaria de fora): no caso titular (a pessoa consultada é o titular da cópia, `as_holder`) o Grupo Vinculado imprime a parte de um terceiro quando o BDV da cópia sai, e a linha do próprio titular nunca é impressa ali (o filtro `pd != hd` do laço de partes): com o BDV da cópia saindo ele é impresso uma vez, como titular, e com o BDV da cópia não saindo (o vínculo de titular da cópia fora do período) nada dele sai da cópia, e a linha dele é o vínculo no período que a resposta deixaria de fora: descartada, a resposta diria 02, sem relacionamento, para quem tem um vínculo no período; no caso vinculado só a linha da própria pessoa consultada sai (o vínculo dela no BDV), e é a que faria o BDV sair: descartada, a resposta diria 02, sem relacionamento, para quem tem um vínculo no período. Fora disso a resposta sai como saía sem esta recusa: a linha fora do período nunca é impressa, a resposta sob liminar leva só a situação 01, a conta cujo BDV não sai não leva a linha de um terceiro, e no caso vinculado a linha de um terceiro não é impressa (o Grupo Vinculado leva só o titular). A agência e o número só dizem aqui que é a mesma conta, comparados como a consolidação de `contas` compara o `equal` (`same_account`: o mesmo texto, ou os dois lidos como número e iguais, como `0001` e `1`), e não ligam a linha à conta, que é o id e a fonte: o mesmo id com a agência ou o número de outra conta é outra conta de uma fonte que o BDV não traz, e a linha segue com a conta da fonte dela. O caminho só com uma fonte não muda: toda linha é da fonte da conta.{% endcomment -%}
{%- macro bdv_of_the_same_account_in_other_source(x, cd, from, ref) -%}
{%- for c in contas %}{% if c.fonte != x.fonte and c.instrumentoId == x.instrumentoId and same_account(c, x)|length != 0 %}{{ bdv_in_period(c, c.titularDocumento, cd, from, ref) }}{% endif %}{% endfor -%}
{%- endmacro -%}{%- macro printed_party_of_the_same_account_in_other_source(x, cd, from, ref) -%}{%- for c in contas %}{% if c.fonte != x.fonte and c.instrumentoId == x.instrumentoId and same_account(c, x)|length != 0 %}{% if as_holder(c, c.titularDocumento, cd, from, ref)|length != 0 %}{% if bdv_in_period(c, c.titularDocumento, cd, from, ref)|length != 0 %}{% if x.documento != c.titularDocumento %}s{% endif %}{% elif x.documento == c.titularDocumento %}s{% endif %}{% elif x.documento == cd %}s{% endif %}{% endif %}{% endfor -%}{%- endmacro -%}
{%- for p in partes %}{% if under_injunction(cd)|length == 0 and party_in_period(p, from, ref)|length != 0 and printed_party_of_the_same_account_in_other_source(p, cd, from, ref)|length != 0 %}{% fail "the same account appears in both account bases, and a party of one of them in the requested period would be left out of the answer" %}{% endif %}{% endfor -%}
{%- for v in titularesEncerrados %}{% if under_injunction(cd)|length == 0 and (v.inicio|length == 0 or v.inicio|cut:"-"|integer <= ref) and (former_end(v)|length == 0 or former_end(v)|cut:"-"|integer >= from) and bdv_of_the_same_account_in_other_source(v, cd, from, ref)|length != 0 %}{% fail "the same account appears in both account bases, and a holder link of one of them in the requested period would be left out of the answer" %}{% endif %}{% endfor -%}
{%- for v in titularesEncerrados %}
{%- if cd and under_injunction(cd)|length == 0 and (v.inicio|length == 0 or v.inicio|cut:"-"|integer <= ref) and (former_end(v)|length == 0 or former_end(v)|cut:"-"|integer >= from) and former_holder_answered(v)|length == 0 %}
{%- if v.documento == cd %}{% fail "consulted person was the holder through a holder link that ended in the requested period, which this answer does not carry" %}{% endif %}
{%- if former_holder_account_printed(v, cd, from, ref)|length != 0 %}{% fail "the account had a holder link that ended in the requested period, which this answer does not carry" %}{% endif %}
{%- endif %}
{%- endfor -%}
{%- comment %}O titular sem data de início: o vínculo dele não traz início (`data_inicio` vazio) e a conta não traz abertura nem criação para valer por ele. Sem início não se sabe se o vínculo está no período, e a resposta o deixaria de fora (a pessoa consultada que é o titular sairia 02; o titular vinculado de uma parte sairia sem o Grupo Vinculado). Recusa, como o CCS0004. Vale para a conta que a resposta traz (a pessoa consultada é o titular, ou parte dela no período) e para o vínculo que não terminou antes do período. A pessoa consultada sob liminar não recusa: nenhuma informação dela sai. No Midaz o início existe sempre (a criação do instrumento), e nada muda.{% endcomment -%}
{%- for c in contas %}
{%- set hd = c.titularDocumento %}
{%- if cd and under_injunction(cd)|length == 0 and holder_start(c)|length == 0 and not (holder_end(c)|length != 0 and holder_end(c)|cut:"-"|integer < from) and (hd == cd or party_cd_in_period(c, cd, from, ref)|length != 0) %}{% fail "holder link without a start date" %}{% endif %}
{%- endfor -%}
{%- comment %}As recusas de dado, só para o BDV que sai (no período). Fora do período a conta é linha para o br-ccs, não BDV.{% endcomment -%}
{%- for c in contas %}
{%- set hd = c.titularDocumento %}
{%- if bdv_in_period(c, hd, cd, from, ref)|length != 0 %}
{%- if tp_bdv(c)|length == 0 %}{% fail "relationship instrument with an unmapped account type" %}{% endif %}
{%- if not c.titularNome %}{% fail "relationship instrument without the holder's name" %}{% endif %}{%- if (c.titularInicio or c.titularFim) and holder_in_period(c, from, ref)|length != 0 and under_injunction(cd)|length == 0 and under_injunction(hd)|length == 0 and holder_end(c)|length != 0 and holder_start(c)|cut:"-"|integer > holder_end(c)|cut:"-"|integer %}{% fail "holder link starts after its end or after the account closing" %}{% endif %}
{%- if tp_bdv(c) == "1" or tp_bdv(c) == "2" or tp_bdv(c) == "3" or tp_bdv(c) == "5" %}{% if branch(c)|length == 0 or not c.conta %}{% fail "relationship instrument missing the account fields its BDV type requires" %}{% endif %}{% endif %}
{%- if tp_bdv(c) == "6" and not c.conta %}{% fail "relationship instrument missing the account fields its BDV type requires" %}{% endif %}
{%- for p in partes %}{% if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and p.papel and tp_vinc(p)|length == 0 %}{% fail "related party with an unmapped role" %}{% endif %}{% endfor %}{% if as_holder(c, hd, cd, from, ref)|length != 0 and under_injunction(cd)|length == 0 %}{% for p in partes %}{% if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and p.documento|length == 0 and party_in_period(p, from, ref)|length != 0 %}{% fail "linked person without a document in the requested period" %}{% endif %}{% endfor %}{% endif %}
{%- if as_holder(c, hd, cd, from, ref)|length == 0 %}
{%- if party_hits(c, cd, from, ref)|length > 1 %}{% fail "consulted person listed more than once in a relationship instrument" %}{% endif %}
{%- if party_tp(c, cd, from, ref)|length == 0 %}{% fail "related party with an unmapped role" %}{% endif %}
{%- endif %}
{%- endif %}
{%- endfor -%}
{%- macro bdvs_in_window(cd, from, ref) -%}
{%- for c in contas %}{{ bdv_in_period(c, c.titularDocumento, cd, from, ref) }}{% endfor -%}
{%- endmacro -%}
<DOC xmlns="http://www.bcb.gov.br/MES/CCS0002.xsd">
  <BCMSG>
    <IdentdEmissor>{{ cabecalho.cnpjBaseEmissor }}</IdentdEmissor>
    <IdentdDestinatario>{{ cabecalho.cnpjBaseDestinatario }}</IdentdDestinatario>
    <DomSist>MES01</DomSist>
    <NUOp>{{ cabecalho.nuop }}</NUOp>
  </BCMSG>
  <SISMSG>
    <CCS0002>
      <CodMsg>CCS0002</CodMsg>
      <NumCtrlIF>{{ cabecalho.numCtrlIF }}</NumCtrlIF>
      <CNPJBaseEntRespons>{{ cabecalho.cnpjBaseEmissor }}</CNPJBaseEntRespons>
      <NumCtrlCCSOr>{{ cabecalho.numCtrlCCSOr }}</NumCtrlCCSOr>
{%- if bdvs_in_window(cd, from, ref)|length == 0 %}
{%- comment %}Nenhum BDV no período: a forma do emissor negativo (obs 3: 01 sob liminar; senão 02). O br-ccs decide se é a resposta.{% endcomment %}
      <Grupo_CCS0002_BDV>
        <SitInfDettPessoa>{% if under_injunction(cd)|length != 0 %}01{% else %}02{% endif %}</SitInfDettPessoa>
      </Grupo_CCS0002_BDV>
{%- endif %}
{%- for c in contas %}
{%- set hd = c.titularDocumento %}
{%- if bdv_in_period(c, hd, cd, from, ref)|length != 0 %}
      <Grupo_CCS0002_BDV>
{%- if under_injunction(cd)|length != 0 %}
{%- comment %}Obs 3: pessoa consultada sob liminar => SitInfDettPessoa 01 e o Grupo Participante omitido, nos dois casos.{% endcomment %}
        <SitInfDettPessoa>01</SitInfDettPessoa>
{%- else %}
        <Grupo_CCS0002_Part>
          <CNPJBasePart>{{ digits(c.cnpjParticipante)|slice:":8" }}</CNPJBasePart>
          <TpBDV>{{ tp_bdv(c) }}</TpBDV>
{%- if branch(c)|length != 0 %}
          <AgIF>{{ branch(c) }}</AgIF>
{%- endif %}
{%- if c.conta %}
{%- if tp_bdv(c) == "6" %}
          <CtPgto>{{ c.conta|cut:"-" }}</CtPgto>
{%- else %}
          <CtCli>{{ c.conta|cut:"-" }}</CtCli>
{%- endif %}
{%- endif %}
{%- if as_holder(c, hd, cd, from, ref)|length != 0 %}
{%- comment %}Caso titular (obs 2): o Grupo Vinculado lista toda pessoa vinculada no período, menos o próprio titular.{% endcomment %}
          <TpVincBDV>1</TpVincBDV>
          <NomPessoa>{{ c.titularNome }}</NomPessoa>
          <DtIni>{{ holder_start(c) }}</DtIni>
{%- if holder_end(c)|length != 0 and holder_end(c)|cut:"-"|integer <= ref %}
          <DtFim>{{ holder_end(c) }}</DtFim>
{%- endif %}
{%- for p in partes %}
{%- set pd = p.documento %}
{%- if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and pd != hd and party_in_period(p, from, ref)|length != 0 %}
          <Grupo_CCS0002_Vincd>
{%- if under_injunction(pd)|length != 0 %}
{%- comment %}Obs 4: vinculado sob liminar => SitInfDettVincd 01 e o Grupo Pessoa Vinculada omitido.{% endcomment %}
            <SitInfDettVincd>01</SitInfDettVincd>
{%- else %}
            <Grupo_CCS0002_PessoaVincd>
              <TpVinc>{{ tp_vinc(p) }}</TpVinc>
              <CNPJ_CPFPessoaVincd>{{ pd }}</CNPJ_CPFPessoaVincd>
              <NomPessoaVincd>{{ p.nome }}</NomPessoaVincd>
              <DtIniVinc>{{ p.inicio }}</DtIniVinc>
{%- if p.fim and p.fim|cut:"-"|integer <= ref %}
              <DtFimVinc>{{ p.fim }}</DtFimVinc>
{%- endif %}
            </Grupo_CCS0002_PessoaVincd>
{%- endif %}
          </Grupo_CCS0002_Vincd>
{%- endif %}
{%- endfor %}
{%- else %}
{%- comment %}Caso vinculado (obs 1): o BDV leva o vínculo da própria pessoa consultada; o Grupo Vinculado só o titular, TpVinc 1.{% endcomment %}
          <TpVincBDV>{{ party_tp(c, cd, from, ref) }}</TpVincBDV>
          <NomPessoa>{{ party_name(c, cd, from, ref) }}</NomPessoa>
          <DtIni>{{ party_start(c, cd, from, ref) }}</DtIni>
{%- if party_end(c, cd, from, ref)|length != 0 %}
          <DtFim>{{ party_end(c, cd, from, ref) }}</DtFim>
{%- endif %}
{%- if holder_in_period(c, from, ref)|length != 0 %}
          <Grupo_CCS0002_Vincd>
{%- if under_injunction(hd)|length != 0 %}
            <SitInfDettVincd>01</SitInfDettVincd>
{%- else %}
            <Grupo_CCS0002_PessoaVincd>
              <TpVinc>1</TpVinc>
              <CNPJ_CPFPessoaVincd>{{ hd }}</CNPJ_CPFPessoaVincd>
              <NomPessoaVincd>{{ c.titularNome }}</NomPessoaVincd>
              <DtIniVinc>{{ holder_start(c) }}</DtIniVinc>
{%- if holder_end(c)|length != 0 and holder_end(c)|cut:"-"|integer <= ref %}
              <DtFimVinc>{{ holder_end(c) }}</DtFimVinc>
{%- endif %}
            </Grupo_CCS0002_PessoaVincd>
{%- endif %}
          </Grupo_CCS0002_Vincd>
{%- endif %}
{%- endif %}
        </Grupo_CCS0002_Part>
{%- endif %}
      </Grupo_CCS0002_BDV>
{%- endif %}
{%- endfor %}
      <DtMovto>{{ alvo.dataMovimento }}</DtMovto>
    </CCS0002>
  </SISMSG>
</DOC>
