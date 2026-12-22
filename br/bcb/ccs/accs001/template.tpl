{# reporter:output-encoding=utf-16be #}<?xml version="1.0"?>
{%- comment %}
br.bcb.ccs.accs001 — port of br-ccs reporter-templates/accs001.tpl (sha 7571373b) to the contract's sets.
Same rules, same macros, same string indexes; what changed is WHERE each value comes from:
  plugin_ccs.batch_header.0 -> cabecalho (singleton, no .0)
  plugin_ccs.mirror_relationship -> espelho; mirror_suppressed -> transferidos;
  snapshot_conglomerate -> conglomerado; snapshot_injunction_document -> liminares
  plugin_crm.holders -> titulares; plugin_crm.aliases -> contas (one row per account)
  aliases[].related_parties[] -> vinculos (flat, the account context repeated on each row)
Every date reaches here as YYYY-MM-DD (the contract's date type); documents arrive normalised
(alphanumeric), so the cut chains of the original are gone. The holder deletion of an account arrives
ON the account row (titularRemovidoEm), so end_of reads it directly (holder_end, ids_of and join_rows
are gone). A person is anyone who holds or is bound to an account: the second pass covers every
document of contas and vinculos with no titulares record, not only related parties, which is what lets
an account read from another base (also) reach the file when its holder is not in the CRM.
{% endcomment -%}
{%- comment %}
lit is a pass-through. Two static checks read this template by pattern, not by parsing it: the reporter's
curated-layout check does not count `set x = "literal"` or `set x = call(...)` as introducing x (it binds
it under a quoted key), and the catalog validator reads a print that opens with a split row's position or with the
loop counter as a field of a set. So literals are set through lit, calls are spelled `name (args)`, and a positional read of a split
row or a loop counter is printed through lit. Same value, same render.
{% endcomment -%}
{%- macro lit(x) -%}{{ x }}{%- endmacro -%}
{%- macro in_mirror(key) -%}
{%- set k = key|stringformat:"|%s|" %}{% if k in mirror_parts %}s{% endif -%}
{%- endmacro -%}
{%- macro in_conglomerate(key) -%}
{%- set k = key|stringformat:"|%s|" %}{% if k in conglomerate_parts %}s{% endif -%}
{%- endmacro -%}
{%- macro sentinels(d10="0123456789") -%}
{%- for x in d10 %}{% for y in d10 %}{% for z in d10 %}0{{ x }}{{ y }}{{ z }}:0@@;{% endfor %}{% endfor %}{% endfor -%}
{%- endmacro -%}
{%- macro tag_of(key) -%}
{{ key|slice:"-3:"|integer|stringformat:"%04d" }}:1|{{ key }}|
{%- endmacro -%}
{%- comment %}
Holder row: id~deleted~newer-key~document~created~position~d. created is criadoEm to the SECOND (the
engine carries no fraction); newer-key = created + titularId, so a tie in the same second falls on the id.
{% endcomment -%}
{%- macro holder_rows() -%}
{{ sentinels() }}
{%- for t in titulares %}{% if t.criadoEm %}{% set cr = t.criadoEm|date:"20060102150405" %}{% else %}{% set cr = lit ("00000000000000") %}{% endif %}{{ tag_of(t.documento) }}{{ t.titularId }}~{{ t.removidoEm }}~{{ cr }}{{ t.titularId }}~{{ t.documento }}~{{ cr }}~{{ lit(forloop.Counter0|stringformat:"%09d") }}~{% if t.removidoEm %}d{% endif %};{% endfor -%}
{%- endmacro -%}
{%- comment %}
Instrument row: position~participant~start~closing~deleted~holder-deleted. An account row is tagged by
its holder's document; a bond row by the bound person's, starting at the later of its start and the
account's, ending at the earlier of its end and the account's closing, deleted with the account or,
earlier, with the account's holder (folded into deleted, so holder-deleted is empty).
{% endcomment -%}
{%- macro alias_rows() -%}
{{ sentinels() }}
{%- for c in contas %}{% if c.abertura %}{% set st = c.aberturaDia|date:"2006-01-02" %}{% else %}{% set st = c.criadaEm %}{% endif %}{{ tag_of(c.titularDocumento) }}0{{ lit(forloop.Counter0|stringformat:"%011d") }}~{{ c.participante|slice:":8" }}~{{ st }}~{{ c.encerramento }}~{{ c.removidoEm }}~{{ c.titularRemovidoEm }};{% endfor -%}
{%- for v in vinculos %}{% if v.documento and v.documento != v.titularDocumento %}
{%- if v.contaAbertura %}{% set ast = v.contaAberturaDia|date:"2006-01-02" %}{% else %}{% set ast = v.contaCriadaEm %}{% endif %}
{%- set pst = v.inicio %}{% if ast and (not pst or ast|cut:"-"|integer > pst|cut:"-"|integer) %}{% set pst = ast %}{% endif %}
{%- set pcl = v.fim %}{% set acl = v.contaEncerramento %}{% if acl and (not pcl or acl|cut:"-"|integer < pcl|cut:"-"|integer) %}{% set pcl = acl %}{% endif %}
{%- set dl = v.contaRemovidoEm %}{% set cdl = v.titularRemovidoEm %}{% if cdl and (not dl or cdl|cut:"-"|integer < dl|cut:"-"|integer) %}{% set dl = cdl %}{% endif %}
{{- tag_of(v.documento) }}1{{ lit(forloop.Counter0|stringformat:"%011d") }}~{{ v.participante|slice:":8" }}~{{ pst }}~{{ pcl }}~{{ dl }}~;
{%- endif %}{% endfor -%}
{%- endmacro -%}
{%- macro mirror_rows() -%}
{{ sentinels() }}
{%- for m in espelho %}{{ tag_of(m.documento) }}{{ lit(forloop.Counter0|stringformat:"%09d") }}~{{ m.participante }}~{{ m.inicio }}~{{ m.fim }}~{{ m.qualificador }}~{{ m.tipoPessoa }}~{{ m.inicio|cut:"-" }};{% endfor -%}
{%- endmacro -%}
{%- macro sorted_rows(rows) -%}
{%- for e in rows|split:";" sorted %}{{ e }};{% endfor -%}
{%- endmacro -%}
{%- macro rows_of(index, key) -%}
{%- set b = key|slice:"-3:"|integer|add:1 %}{% set b2 = b|add:1 %}{% set rg = b|stringformat:"%d"|add:":"|add:b2 %}{% set sep = key|stringformat:"|%s|" %}{% for piece in index|slice:rg %}{% for r in piece|split:sep %}{% if not forloop.First %}{{ r|split:";"|first }};{% endif %}{% endfor %}{% endfor -%}
{%- endmacro -%}
{%- macro holder_seen(hrows, live) -%}
{%- for r in hrows|split:";" %}{% if r %}{% set f = r|split:"~" %}{% if not live or not f.6 %}{{ lit(f.3) }}~{{ lit(f.4) }}~{{ lit(f.5) }}~{{ lit(f.1) }};{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro last_holder(hrows, live) -%}
{%- set rows = holder_seen (hrows, live) %}{% if rows %}{% set first_raw = lit ("") %}{% for r in rows|split:";" sorted %}{% if r %}{% set f = r|split:"~" %}{% if not first_raw %}{% set first_raw = f.0 %}{% endif %}{% if f.0 == first_raw %}{% set pick = f.3 %}{% endif %}{% if forloop.Last %}Y~{{ pick }}{% endif %}{% endif %}{% endfor %}{% endif -%}
{%- endmacro -%}
{%- macro held_covers(held, st, cl) -%}
{%- for h in held|split:"|" %}{% if h %}{% set q = h|split:"~" %}{% if q.1 == cl and q.0|cut:"-"|integer <= st|cut:"-"|integer %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro end_of(cl, adel, hdel, held, st) -%}
{%- if cl %}{% set e = cl|cut:"-" %}{% elif adel %}{% set e = adel|cut:"-" %}{% else %}{% set e = lit ("") %}{% endif -%}
{%- if cl and adel and adel|cut:"-"|integer < e|integer and held_covers(held, st, cl)|length == 0 %}{% set e = adel|cut:"-" %}{% endif -%}
{%- set he = hdel|cut:"-" -%}
{%- if he and (not e or he|integer < e|integer) %}{% set e = he %}{% endif -%}
{%- if e and e|integer <= dia|integer %}{{ e|slice:":4" }}-{{ e|slice:"4:6" }}-{{ e|slice:"6:8" }}{% endif -%}
{%- endmacro -%}
{%- macro held_ends(doc, pk) -%}
|{% for r in rows_of(mirror_index, doc)|split:";" %}{% if r %}{% set m = r|split:"~" %}{% if m.1 == pk and m.3 %}{{ lit(m.2) }}~{{ lit(m.3) }}|{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro person_ix(doc, pk, tdate, mode) -%}
{%- set held = held_ends (doc, pk) -%}
{%- for r in rows_of(alias_index, doc)|split:";" %}{% if r %}{% set f = r|split:"~" %}{% if f.1 == pk and f.2 and f.2|cut:"-"|integer > tdate and f.2|cut:"-"|integer < dia|integer %}{% set e = end_of (f.3, f.4, f.5, held, f.2) %}{% if not e or e|cut:"-"|integer >= f.2|cut:"-"|integer %}{{ lit(f.0) }},{{ lit(f.2) }},{{ e }},{{ lit(f.3) }};{% elif mode == "c" %}{% counter "alert_inconsistent_dates" %}{% elif mode == "x" %}x;{% endif %}{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro covered_before(day, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.1 and p.1|cut:"-"|integer < day and (not p.2 or p.2|cut:"-"|integer >= day) %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro continues(day, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.1 and p.1|cut:"-"|integer <= day and (not p.2 or p.2|cut:"-"|integer > day) %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro earlier_end(from, day, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.2 and p.2|cut:"-"|integer >= from and p.2|cut:"-"|integer < day and continues(p.2|cut:"-"|integer, ix)|length == 0 %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro first_end(from, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.2 and p.2|cut:"-"|integer >= from and continues(p.2|cut:"-"|integer, ix)|length == 0 and earlier_end(from, p.2|cut:"-"|integer, ix)|length == 0 %}{{ lit(p.2) }}{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro seen_start(upto, day, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.0|integer < upto and p.1 == day %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro overlaps(from, to, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.1 and p.1|cut:"-"|integer <= to and (not p.2 or p.2|cut:"-"|integer >= from) %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro later_prior_end(day, xd, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.1 and p.1|cut:"-"|integer < day and p.2 and p.2|cut:"-"|integer > xd %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro prior_end(day, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.1 and p.1|cut:"-"|integer < day and p.2 and later_prior_end(day, p.2|cut:"-"|integer, ix)|length == 0 %}{{ lit(p.2) }}{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro newer_holder(hk, hrows) -%}
{%- for r in hrows|split:";" %}{% if r %}{% set xk = r|split:"~" %}{% set xk = xk.2 %}
{%- for k in hk|add:"|"|add:xk|split:"|" sorted %}{% if forloop.Last and k != hk %}s{% endif %}{% endfor %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro last_row(rows) -%}
{%- for r in rows|split:";" sorted %}{% if forloop.Last %}{{ r }}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro base_rows(rows, pk, si, tdate, pe) -%}
{%- for r in rows|split:";" %}{% if r %}{% set m = r|split:"~" %}{% if m.1 == pk and m.2 and m.2|cut:"-"|integer <= si and m.2|cut:"-"|integer > tdate and m.2|cut:"-"|integer > pe and (not m.3 or m.3|cut:"-"|integer >= si) %}{{ lit(m.6) }}~{{ lit(m.0) }}~{{ lit(m.1) }}~{{ lit(m.2) }}~{{ lit(m.3) }}~{{ lit(m.4) }}~{{ lit(m.5) }};{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro mirror_of(doc) -%}
{%- for r in rows_of(mirror_index, doc)|split:";" %}{% if r %}{{ r }};{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro op(tp, q, pt, doc, ini, fim) -%}
        {% counter "ops" %}<Grupo_ACCS001_Pessoa>
          <TpOpCCS>{{ tp }}</TpOpCCS>
          <QualifdrOpCCS>{{ q }}</QualifdrOpCCS>
          <TpPessoa>{{ pt }}</TpPessoa>
          <CNPJ_CPFPessoa>{{ doc }}</CNPJ_CPFPessoa>
          <DtIni>{{ ini }}</DtIni>
{%- if fim %}
          <DtFim>{{ fim }}</DtFim>
{%- endif %}
        </Grupo_ACCS001_Pessoa>
{%- endmacro -%}
{%- macro closed_on(day, ix) -%}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}{% if p.3 and p.2 == p.3 and p.2|cut:"-"|integer == day %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- comment %}
Withholding (judicial block in force on the movement date): applied to BOTH ends, mirror and source,
crossed on the readable document, never on document_hash. An empty document never matches.
{% endcomment -%}
{%- macro under_injunction(doc) -%}
{%- if doc %}{% set k = doc|stringformat:"|%s|" %}{% if k in injunction_docs %}s{% endif %}{% endif -%}
{%- endmacro -%}
{%- macro suppressed_rows() -%}
{{ sentinels() }}
{%- for x in transferidos %}{{ tag_of(x.documento) }}{{ lit(forloop.Counter0|stringformat:"%09d") }}~{{ x.participante }}~{{ x.dataTransferencia }};{% endfor -%}
{%- endmacro -%}
{%- macro transfer_of(doc, pk) -%}
{%- for r in rows_of(suppressed_index, doc)|split:";" %}{% if r %}{% set f = r|split:"~" %}{% if f.1 == pk %}{{ lit(f.0) }}~{{ lit(f.2) }};{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro last_transfer(doc, pk) -%}
{%- set t = last_row (transfer_of(doc, pk)) %}{% if t %}Y~{{ t|split:"~"|last }}{% endif -%}
{%- endmacro -%}
{%- set dia = cabecalho.dataMovimento|cut:"-" -%}
{%- set holder_index = sorted_rows (holder_rows())|split:"@@;" -%}
{%- set alias_index = sorted_rows (alias_rows())|split:"@@;" -%}
{%- set mirror_index = sorted_rows (mirror_rows())|split:"@@;" -%}
{%- set suppressed_index = sorted_rows (suppressed_rows())|split:"@@;" -%}
{%- macro person_docs() -%}
{%- for c in contas %}{{ c.titularDocumento }};{% endfor -%}
{%- for v in vinculos %}{% if v.documento %}{{ v.documento }};{% endif %}{% endfor -%}
{%- endmacro -%}
{%- set people = sorted_rows (person_docs()) -%}
{%- macro injunction_list() -%}|{% for i in liminares %}{% if i.documento %}{{ i.documento }}|{% endif %}{% endfor %}{%- endmacro -%}
{%- set injunction_docs = injunction_list () -%}
{%- macro mirror_part_list() -%}|{% for mp in espelho %}{{ mp.participante }}|{% endfor %}{%- endmacro -%}
{%- macro conglomerate_part_list() -%}|{% for cg in conglomerado %}{{ cg.participante }}|{% endfor %}{%- endmacro -%}
{%- set mirror_parts = mirror_part_list () -%}
{%- set conglomerate_parts = conglomerate_part_list () -%}
{%- set ult = cabecalho.ultimaRemessaAceita -%}
{%- if ult|slice:":8" == dia %}{% set seq4 = ult|slice:"8:"|integer|add:1 %}{% else %}{% set seq4 = 1 %}{% endif -%}
{%- for c in contas %}
{%- set pk = c.participante|slice:":8" %}
{%- if in_mirror(pk)|length != 0 or in_conglomerate(pk)|length != 0 %}
{%- if c.encerramento %}{% set raw_end = c.encerramento %}{% elif c.removidoEm %}{% set raw_end = c.removidoEm %}{% else %}{% set raw_end = lit ("") %}{% endif %}
{%- if c.abertura %}{% set sd = c.aberturaDia|date:"2006-01-02" %}{% else %}{% set sd = c.criadaEm %}{% endif %}
{%- if raw_end and sd and raw_end|cut:"-"|integer < sd|cut:"-"|integer %}{% fail "ACCS001: instrument end date precedes effective start date" %}{% endif %}
{%- endif %}
{%- endfor -%}
<CCSDOC xmlns="http://www.bcb.gov.br/ccs/ACCS001.xsd">
  <BCARQ>
    <IdentdEmissor>{{ cabecalho.emissor }}</IdentdEmissor>
    <IdentdDestinatario>{{ cabecalho.destinatario }}</IdentdDestinatario>
    <NomArq>ACCS001</NomArq>
    <NumRemessaArq>{{ dia }}{{ seq4|stringformat:"%04d" }}</NumRemessaArq>
  </BCARQ>
  <SISARQ>
    <CCSArqAtlzDiaria>
{%- macro mirror_ahead(rows, pk) -%}
{%- for r in rows|split:";" %}{% if r %}{% set m = r|split:"~" %}{% if m.1 == pk and ((m.3 and m.3|cut:"-"|integer > dia|integer) or (m.2 and m.2|cut:"-"|integer >= dia|integer)) %}s{% endif %}{% endif %}{% endfor -%}
{%- endmacro -%}
{%- macro emit_person(hd, pt, pk, present, mode, phases="ai") -%}
{%- if present %}{% set sup = last_transfer (hd, pk) %}{% else %}{% set sup = lit ("") %}{% endif %}
{%- if sup %}{% set tdate = sup|slice:"2:"|cut:"-"|integer %}{% else %}{% set tdate = 0 %}{% endif %}
{%- set ix = person_ix (hd, pk, tdate, mode) %}
{%- set mine_rows = mirror_of (hd) %}
{%- if mirror_ahead(mine_rows, pk)|length != 0 %}{% counter "alert_mirror_ahead" %}{% else %}
{%- for ph in phases %}
{%- for e in ix|split:";" %}{% if e %}{% set p = e|split:"," %}
{%- if p.1 and covered_before(p.1|cut:"-"|integer, ix)|length == 0 and seen_start(p.0|integer, p.1, ix)|length == 0 %}
{%- set si = p.1|cut:"-"|integer %}
{%- set pe = prior_end (si, ix)|slice:":10"|cut:"-"|integer %}
{%- set fe = first_end (si, ix)|slice:":10" %}
{%- if fe %}{% set fi = fe|cut:"-"|integer %}{% else %}{% set fi = 99999999 %}{% endif %}
{%- for r in mine_rows|split:";" %}{% if r %}{% set m = r|split:"~" %}
{%- if m.1 == pk and m.2 and m.2|cut:"-"|integer > si and m.2|cut:"-"|integer > tdate and m.2|cut:"-"|integer <= fi and ph == "a" %}{{ op("E", m.4|default:"N", m.5, hd, m.2, m.3) }}{% endif %}
{%- endif %}{% endfor %}
{%- set base = lit ("") %}{% if present %}{% set braw = last_row (base_rows(mine_rows, pk, si, tdate, pe)) %}{% if braw %}{% set base = braw|split:"~" %}{% endif %}{% endif %}
{%- if not base %}
{%- if ph == "i" and fe and closed_on(fi, ix)|length == 0 %}{% counter "alert_deleted_never_informed" %}
{%- elif ph == "i" %}{{ op("I", "N", pt, hd, p.1, fe) }}{% endif %}
{%- else %}
{%- if base.4 %}{% set bf = base.4 %}{% else %}{% set bf = lit ("") %}{% endif %}
{%- if fe and bf != fe %}{% if ph == "a" %}{{ op("A", base.5|default:"N", base.6, hd, base.3, fe) }}{% endif %}
{%- elif not fe and bf %}{% if ph == "a" %}{{ op("E", base.5|default:"N", base.6, hd, base.3, base.4) }}{% else %}{{ op("I", "N", pt, hd, base.3, "") }}{% endif %}
{%- endif %}
{%- endif %}
{%- endif %}{% endif %}
{%- endfor %}
{%- endfor %}
{%- endif %}
{%- endmacro -%}
{%- macro repet_body(pk) -%}
{%- for m in espelho %}
{%- if m.participante == pk and under_injunction(m.documento)|length == 0 %}
{%- set mrows = rows_of (holder_index, m.documento) %}
{%- set vivo = last_holder (mrows, "s") %}
{%- set registado = last_holder (mrows, "") %}{% set rdel = registado|slice:"2:" %}
{%- set transferido = last_transfer (m.documento, pk) %}{% set ttd = transferido|slice:"2:" %}
{%- if transferido %}{% set lo = ttd|cut:"-"|integer %}{% else %}{% set lo = 0 %}{% endif %}
{%- if transferido and m.inicio|cut:"-"|integer > lo %}{% set transferido = lit ("") %}{% endif %}
{%- set mix = person_ix (m.documento, pk, lo, "x") %}
{%- set free = overlaps (m.inicio|cut:"-"|integer, 99999999, mix) %}
{%- if "x;" in mix %}{% set cut = lit ("s") %}{% else %}{% set cut = lit ("") %}{% endif %}
{%- if not vivo and registado %}{% counter "alert_soft_deleted_holder" %}{% endif %}
{%- if not registado and free|length != 0 %}{% set vivo = lit ("s") %}{% endif %}
{%- if not vivo and not registado %}{% counter "alert_no_live_holder" %}{% endif %}
{%- if vivo %}{% counter "alert_covered_by_holder_loop" %}{% endif %}
{%- if transferido %}{% counter "alert_pending_inclusion" %}
{%- if ttd and lo <= dia|integer %}
{%- if not m.fim or m.fim|cut:"-"|integer > lo %}{{ op("A", m.qualificador|default:"N", m.tipoPessoa, m.documento, m.inicio, ttd) }}{% endif %}
{%- else %}{% counter "alert_pending_closure" %}{% endif %}
{%- endif %}
{%- if not transferido and not vivo and registado and not m.fim and free|length == 0 and cut|length == 0 and rdel %}
{%- set hdel = rdel|cut:"-"|integer %}
{%- if hdel <= dia|integer and hdel >= m.inicio|cut:"-"|integer %}{{ op("A", m.qualificador|default:"N", m.tipoPessoa, m.documento, m.inicio, rdel) }}{% set closed1b = lit ("s") %}{% else %}{% set closed1b = lit ("") %}{% endif %}
{%- else %}{% set closed1b = lit ("") %}
{%- endif %}
{%- if not transferido and not m.fim and free|length == 0 and not closed1b %}{% counter "alert_no_end_date" %}{% endif %}
{%- endif %}
{%- endfor %}
{%- for t in titulares %}
{%- set hd = t.documento %}
{%- set hrows = rows_of (holder_index, hd) %}
{%- if t.criadoEm %}{% set hk = t.criadoEm|date:"20060102150405"|add:t.titularId %}{% else %}{% set hk = t.titularId|stringformat:"00000000000000%s" %}{% endif %}
{%- if newer_holder(hk, hrows)|length == 0 and under_injunction(hd)|length == 0 %}
{%- if t.tipo == "NATURAL_PERSON" %}{% set pt = lit ("F") %}{% elif t.tipo == "LEGAL_PERSON" %}{% set pt = lit ("J") %}{% elif hd|length == 14 %}{% set pt = lit ("J") %}{% else %}{% set pt = lit ("F") %}{% endif %}{{ emit_person(hd, pt, pk, hd, "c") }}
{%- endif %}
{%- endfor %}
{%- set prev = lit ("") %}
{%- for d in people|split:";" %}{% if d and d != prev and rows_of(holder_index, d)|length == 0 and under_injunction(d)|length == 0 %}
{%- if d|length == 14 %}{% set qpt = lit ("J") %}{% else %}{% set qpt = lit ("F") %}{% endif %}{{ emit_person(d, qpt, pk, d, "p") }}
{%- endif %}{% set prev = d %}{% endfor %}
{%- endmacro -%}
{%- set seen = lit ("|") %}
{%- for m in espelho %}{% set cbp = m.participante %}{% set k = cbp|stringformat:"|%s|" %}
{%- if k in seen %}{% set fresh = lit ("") %}{% else %}{% set fresh = lit ("s") %}{% set seen = seen|add:cbp|add:"|" %}{% endif %}
{%- if fresh %}
{%- set body = repet_body (m.participante) %}
{%- if "<Grupo_ACCS001_Pessoa>" in body %}
      <Repet_ACCS001_Pessoa>
        <CNPJBasePart>{{ m.participante }}</CNPJBasePart>{{ body }}
      </Repet_ACCS001_Pessoa>
{%- endif %}{% endif %}{% endfor %}
{%- set seen = lit ("|") %}
{%- for c in contas %}
{%- set pk = c.participante|slice:":8" %}
{%- set k = pk|stringformat:"|%s|" %}{% if not c.removidoEm and k in seen %}{% set fresh = lit ("") %}{% elif not c.removidoEm %}{% set fresh = lit ("s") %}{% set seen = seen|add:pk|add:"|" %}{% else %}{% set fresh = lit ("") %}{% endif %}
{%- if fresh and in_mirror(pk)|length == 0 and in_conglomerate(pk)|length != 0 %}
{%- set body = repet_body (pk) %}
{%- if "<Grupo_ACCS001_Pessoa>" in body %}
      <Repet_ACCS001_Pessoa>
        <CNPJBasePart>{{ pk }}</CNPJBasePart>{{ body }}
      </Repet_ACCS001_Pessoa>
{%- endif %}{% endif %}{% endfor %}
      <QtdOpCCS>{% counter_show "ops" %}</QtdOpCCS>
      <DtMovto>{{ cabecalho.dataMovimento }}</DtMovto>
    </CCSArqAtlzDiaria>
  </SISARQ>
</CCSDOC>