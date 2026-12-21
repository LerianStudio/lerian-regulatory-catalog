// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"reflect"
	"strings"
	"testing"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/extraction"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/model"
)

func TestMatchRefusesAnOperatorTheFixtureDoesNotModel(t *testing.T) {
	r := row{"valor": 5, "nome": "ana"}

	for name, cond := range map[string]model.FilterCondition{
		"gt":            {GreaterThan: []any{1}},
		"gte":           {GreaterOrEqual: []any{1}},
		"lt":            {LessThan: []any{9}},
		"lte":           {LessOrEqual: []any{9}},
		"between":       {Between: []any{1, 9}},
		"startsWith":    {StartsWith: []any{"a"}},
		"notStartsWith": {NotStartsWith: []any{"z"}},
	} {
		ok, err := match(r, map[string]model.FilterCondition{"valor": cond})
		if err == nil || ok || !strings.Contains(err.Error(), `"`+name+`"`) {
			t.Errorf("%s: match = %v, %v; want an error naming the operator", name, ok, err)
		}
	}
}

func TestMatchRefusesAnOperatorBesideAModeledOne(t *testing.T) {
	cond := model.FilterCondition{Equals: []any{5}, GreaterThan: []any{1}}

	if _, err := match(row{"valor": 5}, map[string]model.FilterCondition{"valor": cond}); err == nil {
		t.Fatal("an unmodeled operator beside a modeled one must be refused")
	}
}

func TestMatchOnRelatedPartiesModelsOnlyIn(t *testing.T) {
	r := row{"_related_docs": []string{"111"}}

	ok, err := match(r, map[string]model.FilterCondition{"related_parties.document": {In: []any{"111"}}})
	if err != nil || !ok {
		t.Fatalf("in: %v, %v", ok, err)
	}

	if _, err := match(r, map[string]model.FilterCondition{"related_parties.document": {In: []any{"111"}, NotIn: []any{"2"}}}); err == nil {
		t.Fatal("nin on related_parties.document is not modeled and must be refused")
	}
}

func TestMatchAnswersTheModeledOperators(t *testing.T) {
	r := row{"valor": 5, "vazio": nil}

	for name, c := range map[string]struct {
		field string
		cond  model.FilterCondition
		want  bool
	}{
		"eq hit":       {"valor", model.FilterCondition{Equals: []any{4, 5}}, true},
		"eq miss":      {"valor", model.FilterCondition{Equals: []any{4}}, false},
		"in hit":       {"valor", model.FilterCondition{In: []any{5}}, true},
		"in miss":      {"valor", model.FilterCondition{In: []any{6}}, false},
		"nin hit":      {"valor", model.FilterCondition{NotIn: []any{6}}, true},
		"nin miss":     {"valor", model.FilterCondition{NotIn: []any{5}}, false},
		"isNull hit":   {"vazio", model.FilterCondition{IsNull: true}, true},
		"isNull miss":  {"valor", model.FilterCondition{IsNull: true}, false},
		"notNull hit":  {"valor", model.FilterCondition{NotNull: true}, true},
		"notNull miss": {"vazio", model.FilterCondition{NotNull: true}, false},
	} {
		got, err := match(r, map[string]model.FilterCondition{c.field: c.cond})
		if err != nil || got != c.want {
			t.Errorf("%s: match = %v, %v; want %v", name, got, err, c.want)
		}
	}
}

// The read refuses the unit before looking at a row, so an empty table cannot hide it.
func TestReadRefusesAnUnmodeledOperatorEvenOnAnEmptyTable(t *testing.T) {
	unit := extraction.Unit{Query: "q", DataSource: "ds", Table: "vazia",
		Filters: map[string]model.FilterCondition{"valor": {Between: []any{1, 9}}}}

	if _, err := (stores{}).read(unit); err == nil || !strings.Contains(err.Error(), `"between"`) {
		t.Fatalf("read err = %v, want one naming the operator", err)
	}
}

// setOperators reads the type: a new operator on FilterCondition is seen without a
// change here, so it cannot slip through as "no filter".
func TestSetOperatorsSeesEveryWireOperator(t *testing.T) {
	typ := reflect.TypeOf(model.FilterCondition{})

	for i := 0; i < typ.NumField(); i++ {
		name, _, _ := strings.Cut(typ.Field(i).Tag.Get("json"), ",")
		if name == "" || name == "-" {
			continue
		}

		c := reflect.New(typ).Elem()
		f := c.Field(i)

		switch f.Kind() {
		case reflect.Bool:
			f.SetBool(true)
		case reflect.Slice:
			f.Set(reflect.ValueOf([]any{"x"}))
		default:
			t.Fatalf("operator %s has a kind (%s) this test does not know how to set", name, f.Kind())
		}

		got := setOperators(c.Interface().(model.FilterCondition))
		if len(got) != 1 || got[0] != name {
			t.Errorf("setOperators with only %s set = %v", name, got)
		}
	}
}
