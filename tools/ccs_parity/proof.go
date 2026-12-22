// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"bytes"
	"fmt"
	"regexp"
	"sort"
	"strings"
	"unicode/utf16"
)

// ---- the manual ---------------------------------------------------------------

var (
	diffID            = regexp.MustCompile("\\(id: `([a-z0-9]+(?:-[a-z0-9]+)*)`\\)")
	temporaryHeading  = "### Diferenças aprovadas como temporárias"
	unapprovedHeading = "### Diferenças ainda não aprovadas"
)

// approval is where a manual puts a difference: approved for good (or "de mecânica"), approved as temporary (the
// product accepted it for now, on a condition the manual states) or not approved yet.
type approval int

const (
	notApproved approval = iota
	approvedFinal
	approvedTemporary
)

func (a approval) approved() bool { return a != notApproved }

// parseManualDiffs reads the section "Diferenças para o `<doc>.tpl` do br-ccs de hoje"
// of a manual and answers every difference it lists, by id: true when the product
// approved it (the section before the headings of the subsections, a difference
// "de mecânica" included, which changes no valid file), approvedTemporary when it
// sits in the subsection of the ones approved as temporary, notApproved when it
// sits in the subsection of the ones not approved yet. Only a line that titles a
// difference counts ("**Diferença ..." or "- (id: ..."), as the repository's own
// test of the manuals reads them: an id cited in running text is not a listing.
func parseManualDiffs(manual, doc string) (map[string]approval, error) {
	heading := "## Diferenças para o `" + doc + ".tpl` do br-ccs de hoje"
	lines := strings.Split(manual, "\n")
	start := -1

	for i, l := range lines {
		if strings.TrimRight(l, " ") == heading {
			start = i + 1

			break
		}
	}

	if start < 0 {
		return nil, fmt.Errorf("o manual não tem a seção %q", heading)
	}

	out := map[string]approval{}
	state := approvedFinal

	for _, l := range lines[start:] {
		if strings.HasPrefix(l, "## ") {
			break
		}

		switch strings.TrimRight(l, " ") {
		case temporaryHeading:
			state = approvedTemporary

			continue
		case unapprovedHeading:
			state = notApproved

			continue
		}

		if !(strings.HasPrefix(l, "**Diferença") || strings.HasPrefix(l, "- (id: ")) {
			continue
		}

		for _, m := range diffID.FindAllStringSubmatch(l, -1) {
			if _, dup := out[m[1]]; dup {
				return nil, fmt.Errorf("o id %q aparece duas vezes na seção de %s", m[1], doc)
			}

			out[m[1]] = state
		}
	}

	return out, nil
}

// ---- the files ----------------------------------------------------------------

// decodeUTF16 decodes a file the Reporter stores: UTF-16 big endian with a byte
// order mark. Anything else is refused, and so is a file that does not encode back
// to the same bytes.
func decodeUTF16(b []byte) (string, error) {
	if len(b) < 2 || b[0] != 0xFE || b[1] != 0xFF {
		return "", fmt.Errorf("o arquivo não começa com o BOM de UTF-16 big endian")
	}

	body := b[2:]
	if len(body)%2 != 0 {
		return "", fmt.Errorf("o arquivo tem um número ímpar de bytes depois do BOM")
	}

	units := make([]uint16, len(body)/2)
	for i := range units {
		units[i] = uint16(body[2*i])<<8 | uint16(body[2*i+1])
	}

	text := string(utf16.Decode(units))
	if !bytes.Equal(encodeUTF16(text), b) {
		return "", fmt.Errorf("o arquivo não é UTF-16 big endian bem formado")
	}

	return text, nil
}

func encodeUTF16(s string) []byte {
	units := utf16.Encode([]rune(s))
	out := make([]byte, 0, 2+2*len(units))
	out = append(out, 0xFE, 0xFF)

	for _, u := range units {
		out = append(out, byte(u>>8), byte(u))
	}

	return out
}

// ---- the judgement ------------------------------------------------------------

const (
	stateEqual = "IGUAL"
	// stateEqualRefusal is a scenario both sides refuse, with the messages declared: nothing is generated at
	// either side, and the catalog does what the file of today does.
	stateEqualRefusal = "IGUAL (OS DOIS RECUSAM)"
	stateApproved     = "IGUAL SÓ COM DIFERENÇAS APROVADAS"
	// stateTemporary is equal after the declarations, all approved, and at least one approved only as temporary: the
	// product accepted it for now and the manual states the condition for using the document.
	stateTemporary = "IGUAL SÓ COM DIFERENÇAS APROVADAS, ALGUMA SÓ COMO TEMPORÁRIA"
	statePending   = "DEPENDE DE DIFERENÇA NÃO APROVADA"
	stateFail      = "FALHA"
)

// side is what one side delivers: the bytes of a file or the refusal of the generation.
type side struct {
	Bytes   []byte
	Refusal string
}

type verdict struct {
	State string
	// IDs are the differences the verdict rests on: every declared id for an
	// approved verdict, the ones not approved for a pending one.
	IDs []string
	// Approved lists, on a pending verdict, the approved ids that came with them.
	Approved []string
	// Temporary lists the ids approved only as temporary among the declared ones.
	Temporary []string
	Why       string
	Diff      string
}

func fail(why, diff string) verdict { return verdict{State: stateFail, Why: why, Diff: diff} }

// judge compares the file of today with the file of the catalog, allowing only the
// differences declared. The manual's ids say whether each declared difference is
// approved. A difference not declared, one declared that does not happen the
// declared number of times, and an id the manual does not list all fail.
func judge(old, novo side, declares []declared, manual map[string]approval) verdict {
	for _, d := range declares {
		if d.Side == "ambos" {
			continue
		}

		if _, ok := manual[d.ID]; !ok {
			return fail(fmt.Sprintf("o id %q declarado no cenário não está na seção de diferenças do manual do documento", d.ID), "")
		}
	}

	var refusals, subs []declared

	for _, d := range declares {
		if d.Side != "" {
			refusals = append(refusals, d)
		} else {
			subs = append(subs, d)
		}
	}

	switch {
	case old.Refusal != "" && novo.Refusal != "":
		return judgeBothRefuse(old, novo, refusals, subs)
	case old.Refusal != "" || novo.Refusal != "":
		return judgeRefusal(old, novo, refusals, subs, manual)
	case len(refusals) > 0:
		return fail("o cenário declara uma recusa e nenhum dos dois lados recusou", "")
	}

	oldText, err := decodeUTF16(old.Bytes)
	if err != nil {
		return fail("arquivo de hoje: "+err.Error(), "")
	}

	newText, err := decodeUTF16(novo.Bytes)
	if err != nil {
		return fail("arquivo do catálogo: "+err.Error(), "")
	}

	for _, d := range subs {
		if d.Tag != "" {
			reordered, err := reorderBlocks(oldText, d.Tag, d.Order)
			if err != nil {
				return fail(fmt.Sprintf("a diferença %q declarada não ocorre como declarada: %v", d.ID, err), "")
			}

			oldText = reordered

			continue
		}

		want := d.N
		if want == 0 {
			want = 1
		}

		if got := strings.Count(oldText, d.De); got != want {
			return fail(fmt.Sprintf("a diferença %q declarada não ocorre como declarada: esperadas %d ocorrências no arquivo de hoje, achei %d", d.ID, want, got), "")
		}

		oldText = strings.ReplaceAll(oldText, d.De, d.Para)
	}

	if !bytes.Equal(encodeUTF16(oldText), novo.Bytes) {
		return fail("os arquivos diferem fora das diferenças declaradas", lineDiff(oldText, newText))
	}

	return classify(subs, manual)
}

func classify(declares []declared, manual map[string]approval) verdict {
	if len(declares) == 0 {
		return verdict{State: stateEqual}
	}

	seen := map[string]bool{}

	var approved, pending, temporary []string

	for _, d := range declares {
		if seen[d.ID] {
			continue
		}

		seen[d.ID] = true

		switch manual[d.ID] {
		case approvedFinal:
			approved = append(approved, d.ID)
		case approvedTemporary:
			approved = append(approved, d.ID)
			temporary = append(temporary, d.ID)
		default:
			pending = append(pending, d.ID)
		}
	}

	sort.Strings(approved)
	sort.Strings(pending)
	sort.Strings(temporary)

	switch {
	case len(pending) > 0:
		return verdict{State: statePending, IDs: pending, Approved: approved, Temporary: temporary}
	case len(temporary) > 0:
		return verdict{State: stateTemporary, IDs: approved, Temporary: temporary}
	}

	return verdict{State: stateApproved, IDs: approved}
}

// judgeBothRefuse accepts two refusals only when the scenario declares them, each with what its side says: a
// refusal nobody expected is a failure, and so is one side saying something else than declared.
func judgeBothRefuse(old, novo side, refusals, subs []declared) verdict {
	if len(subs) > 0 {
		return fail("os dois lados recusam a geração e o cenário declara substituições de texto", "")
	}

	if len(refusals) == 0 {
		return fail("os dois lados recusam a geração e o cenário não declara as duas recusas: "+old.Refusal+" | "+novo.Refusal, "")
	}

	for _, d := range refusals {
		if d.Side != "ambos" {
			return fail("os dois lados recusam a geração e o cenário declara a recusa de um lado só", "")
		}

		if !strings.Contains(old.Refusal, d.Message) || !strings.Contains(novo.Refusal, d.MessageNovo) {
			return fail(fmt.Sprintf("os dois lados recusam a geração, mas não como declarado (hoje: %s | catálogo: %s)", old.Refusal, novo.Refusal), "")
		}
	}

	return verdict{State: stateEqualRefusal}
}

func judgeRefusal(old, novo side, refusals, subs []declared, manual map[string]approval) verdict {
	if len(subs) > 0 {
		return fail("um lado recusa a geração e o cenário declara substituições de texto", "")
	}

	who, message, other := "antigo", old.Refusal, novo
	if novo.Refusal != "" {
		who, message, other = "novo", novo.Refusal, old
	}

	if len(other.Bytes) == 0 {
		return fail("um lado recusa e o outro não entrega arquivo", "")
	}

	var matched []declared

	for _, d := range refusals {
		if d.Side == who && strings.Contains(message, d.Message) {
			matched = append(matched, d)
		}
	}

	if len(matched) == 0 {
		return fail(fmt.Sprintf("o lado %s recusa (%s) e nenhuma diferença declarada o prevê", who, message), "")
	}

	if len(matched) != len(refusals) {
		return fail("há recusa declarada que não ocorreu", "")
	}

	return classify(matched, manual)
}

// lineDiff is a readable line diff of two decoded files: the lines only the file of
// today has are marked "-", the ones only the catalog has "+".
func lineDiff(a, b string) string {
	x, y := strings.Split(a, "\n"), strings.Split(b, "\n")
	lcs := make([][]int, len(x)+1)

	for i := range lcs {
		lcs[i] = make([]int, len(y)+1)
	}

	for i := len(x) - 1; i >= 0; i-- {
		for j := len(y) - 1; j >= 0; j-- {
			if x[i] == y[j] {
				lcs[i][j] = lcs[i+1][j+1] + 1
			} else {
				lcs[i][j] = max(lcs[i+1][j], lcs[i][j+1])
			}
		}
	}

	var out strings.Builder

	i, j := 0, 0

	for i < len(x) || j < len(y) {
		switch {
		case i < len(x) && j < len(y) && x[i] == y[j]:
			i++
			j++
		case j < len(y) && (i == len(x) || lcs[i][j+1] >= lcs[i+1][j]):
			fmt.Fprintf(&out, "+%s\n", y[j])
			j++
		default:
			fmt.Fprintf(&out, "-%s\n", x[i])
			i++
		}
	}

	return out.String()
}

// reorderBlocks puts the blocks of one element in another order: slot i of the
// result gets the block that sat at order[i]. A block runs from the line holding only
// <tag> to the line holding only </tag> at the same indentation. The order must be a
// permutation of every block of the file, and not the identity: a reorder that moves
// nothing did not occur.
func reorderBlocks(text, tag string, order []int) (string, error) {
	lines := strings.SplitAfter(text, "\n")
	open, closing := "<"+tag+">", "</"+tag+">"

	type span struct{ from, to int }

	var blocks []span

	for i := 0; i < len(lines); i++ {
		trimmed := strings.TrimLeft(lines[i], " ")
		if strings.TrimRight(trimmed, "\n") != open {
			continue
		}

		indent := lines[i][:len(lines[i])-len(trimmed)]
		end := -1

		for j := i + 1; j < len(lines); j++ {
			if strings.TrimRight(lines[j], "\n") == indent+closing {
				end = j

				break
			}
		}

		if end < 0 {
			return "", fmt.Errorf("o bloco <%s> da linha %d não fecha", tag, i+1)
		}

		blocks = append(blocks, span{i, end + 1})
		i = end
	}

	if len(blocks) != len(order) {
		return "", fmt.Errorf("o arquivo de hoje tem %d blocos <%s> e a ordem declarada tem %d", len(blocks), tag, len(order))
	}

	seen := map[int]bool{}
	identity := true

	for i, o := range order {
		if o < 0 || o >= len(blocks) || seen[o] {
			return "", fmt.Errorf("a ordem %v não é uma permutação dos %d blocos", order, len(blocks))
		}

		seen[o] = true

		if o != i {
			identity = false
		}
	}

	if identity {
		return "", fmt.Errorf("a ordem declarada não muda nenhum bloco <%s>: a diferença não ocorre", tag)
	}

	var out strings.Builder

	pos := 0

	for i, b := range blocks {
		out.WriteString(strings.Join(lines[pos:b.from], ""))

		src := blocks[order[i]]
		out.WriteString(strings.Join(lines[src.from:src.to], ""))

		pos = b.to
	}

	out.WriteString(strings.Join(lines[pos:], ""))

	return out.String(), nil
}
