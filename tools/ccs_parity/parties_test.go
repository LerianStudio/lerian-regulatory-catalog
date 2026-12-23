// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"strings"
	"testing"
)

// The description of a scenario says why the catalog refuses it, and the tool declares and measures that reason: the
// two parties without a document of the bn have the same key, but the refusal the proof measures is the message of
// "linked person without a document in the requested period", for the party that is in the period.
func TestTheDescriptionOfTheBnSaysTheRefusalTheToolDeclares(t *testing.T) {
	sc := scenarioNamed(t, "bn-pessoa-duas-partes-sem-documento-uma-no-periodo")

	for _, stale := range []string{"RPT-0138", "colisao de chave", "chave repetida", "mais de uma vez"} {
		if strings.Contains(sc.desc, stale) {
			t.Errorf("the description still gives the old reason %q: %s", stale, sc.desc)
		}
	}

	for _, current := range []string{"sem documento no periodo pedido"} {
		if !strings.Contains(sc.desc, current) {
			t.Errorf("the description does not say the reason the tool declares (%q): %s", current, sc.desc)
		}
	}
}
