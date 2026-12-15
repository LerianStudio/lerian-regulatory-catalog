{# SCR Documento 3042 - correção parcial do 3040. O corpo repete o template do 3040 (tools/gemeos.py prende a cópia); só TipoAcao e o ramo de exclusão são do 3042. #}
{# Doc3042 leva DtBase, CNPJ, NomeResp, EmailResp e TelResp (manual do 3042, item 7; XSD l.30): sem Remessa, Parte, TpArq e TotalCli. MetodApPE e MetodDifTJE saem porque o Validador do BCB os exige (regra C69). #}
{# Ramo 1, Cli E de PF: o manual manda só TipoAcao, Cd e Tp (item 8); o CPF inteiro é o Cd. #}
{# Ramo 2, o resto: o Cli do 3040 com TipoAcao. Um PJ removido sai como Cli A com uma Op E por operação, nunca como Cli E: o Cd do PJ é a raiz do CNPJ, e um Cli E apagaria no BACEN também as operações da matriz ou da filial de mesma raiz (item 8). #}
{# Op E sai só com TipoAcao e IPOC (item 8); Op I e A saem como a Op do 3040. #}
<?xml version="1.0" encoding="UTF-8"?>
<Doc3042 DtBase="{{ system.dataBase }}" CNPJ="{{ Doc3042.cnpj8 }}" NomeResp="{{ Doc3042.NomeResp }}" EmailResp="{{ Doc3042.EmailResp }}" TelResp="{{ Doc3042.TelResp }}" MetodApPE="{{ Doc3042.MetodApPE }}" MetodDifTJE="{{ Doc3042.MetodDifTJE }}">
{%- for cli in Cli %}
{%- if cli.TipoAcao == "E" and cli.Tp != "2" %}
  <Cli TipoAcao="E" Cd="{% if cli.Tp == "2" %}{{ cli.cnpjRoot }}{% else %}{{ cli.document }}{% endif %}" Tp="{{ cli.Tp }}"/>
{%- else %}
  <Cli TipoAcao="{% if cli.TipoAcao == "E" %}A{% else %}{{ cli.TipoAcao }}{% endif %}" Cd="{% if cli.Tp == "2" %}{{ cli.cnpjRoot }}{% else %}{{ cli.document }}{% endif %}" Tp="{{ cli.Tp }}" Autorzc="{{ cli.Autorzc }}" PorteCli="{{ cli.PorteCli }}"{% if cli.Tp == "2" and cli.TpCtrl %} TpCtrl="{{ cli.TpCtrl }}"{% endif %} IniRelactCli="{{ cli.IniRelactCli }}" FatAnual="{{ cli.FatAnual }}"{% if cli.CongEcon %} CongEcon="{{ cli.CongEcon }}"{% endif %}>
{%- for op in cli.Op %}
{%- if op.TipoAcao == "E" %}
    <Op TipoAcao="E" IPOC="{{ op.IPOC }}"/>
{%- else %}
    <Op TipoAcao="{{ op.TipoAcao }}"{% if cli.Tp == "2" %} DetCli="{{ cli.document }}"{% endif %} IPOC="{{ op.IPOC }}" Contrt="{{ op.Contrt }}" Mod="{{ op.Mod }}" OrigemRec="{{ op.OrigemRec }}"{% if op.rate_mode == "fixed" %} Indx="11" PercIndx="0"{% endif %} VarCamb="790" CEP="{{ op.CEP }}" TaxEft="{{ op.TaxEft }}" DtContr="{{ op.DtContr }}" VlrContr="{{ op.VlrContr }}"{% if op.origin == "granted" %} NatuOp="01"{% elif op.origin == "consignado_repurchase" %} NatuOp="03"{% endif %}{% if op.DtVencOp %} DtVencOp="{{ op.DtVencOp }}"{% endif %}{% if not op.exitType %} ProvConsttd="{{ op.ProvConsttd }}"{% endif %}{% if op.DiaAtraso != "0" %} DiaAtraso="{{ op.DiaAtraso }}"{% endif %}{% if op.CaracEspecial != "{}" %} CaracEspecial="{{ op.CaracEspecial|replace:"{:"|replace:"}:"|replace:",:;" }}"{% endif %}{% if op.DtaProxParcela %} DtaProxParcela="{{ op.DtaProxParcela }}"{% endif %}{% if op.VlrProxParcela %} VlrProxParcela="{{ op.VlrProxParcela }}"{% endif %} QtdParcelas="{{ op.QtdParcelas }}">
{%- if op.Venc %}
      <Venc{% for v in op.Venc %} v{{ v.vcod }}="{{ v.amount }}"{% endfor %}/>
{%- endif %}
{%- for g in op.Gar %}
      <Gar SitGar="{{ g.SitGar }}" Tp="{{ g.Tp }}"{% if g.guarantorDocument %} Ident="{{ g.guarantorDocument }}"{% elif g.identification %} Ident="{{ g.identification }}"{% endif %} TpVlrGar="{{ g.TpVlrGar }}"{% if g.TpVlrGar == "01" %} VlrOrig="{{ g.VlrOrig }}"{% else %} PercGar="{{ g.PercGar }}"{% endif %}{% if g.VlrData %} VlrData="{{ g.VlrData }}"{% endif %}{% if g.PercData %} PercData="{{ g.PercData }}"{% endif %}{% if g.DtReav %} DtReav="{{ g.DtReav }}"{% endif %}{% if g.Compart %} Compart="{{ g.Compart }}"{% endif %}/>
{%- endfor %}
{%- if op.exitType %}
      <Inf Tp="{{ op.exitType }}"{% if op.exitType == "0316" %}{% if op.exitIpoc %} Cd="{{ op.exitIpoc }}"{% endif %}{% elif op.exitCd %} Cd="{{ op.exitCd }}"{% endif %}{% if op.exitIdent and op.exitType != "0316" %} Ident="{{ op.exitIdent }}"{% endif %}{% if op.exitValue %} Valor="{{ op.exitValue }}"{% endif %}{% if op.exitType == "0316" %} Qtd="02"{% endif %}/>
{%- endif %}
{%- for a in op.Inf1002 %}
      <Inf Tp="{{ a.Tp }}" Cd="{{ a.Cd }}" Ident="{{ a.Ident }}" Valor="{{ a.Valor }}"/>
{%- endfor %}
{%- for r in op.Inf1701 %}
      <Inf Tp="{{ r.Tp }}" Cd="{{ r.Cd }}"/>
{%- endfor %}
{%- if op.CartProvMin or op.VlrContBr or op.RendMes or (not op.exitType and (op.ClasAtFin or op.TJE)) %}
      <ContInstFinRes4966{% if op.ClasAtFin and not op.exitType %} ClasAtFin="{{ op.ClasAtFin }}"{% endif %}{% if op.VlrContBr %} VlrContBr="{{ op.VlrContBr }}"{% endif %}{% if op.VlrJusto %} VlrJusto="{{ op.VlrJusto }}"{% endif %}{% if op.TJE and not op.exitType %} TJE="{{ op.TJE }}"{% endif %}{% if op.RendMes %} RendMes="{{ op.RendMes }}"{% endif %}{% if op.CartProvMin %} CartProvMin="{{ op.CartProvMin }}"{% endif %}/>
{%- endif %}
    </Op>
{%- endif %}
{%- endfor %}
  </Cli>
{%- endif %}
{%- endfor %}
</Doc3042>
