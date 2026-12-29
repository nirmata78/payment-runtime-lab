package main

import (
	"fmt"
	"net/http"
	"slices"
	"strings"
	"testing"
	"testing/synctest"
	"time"
	"uuid"
)

// Every charge and refund is in the file of its own day, in UTC.
func TestSettlementExport(t *testing.T) {
	synctest.Test(t, func(t *testing.T) { // the clock starts at midnight on 2000-01-01
		psp, first, second := newPSP(t), newOrder(), newOrder()
		midnight := time.Now().Add(24 * time.Hour)
		time.Sleep(time.Until(midnight) - 300*time.Millisecond - time.Nanosecond)
		psp.capture(first) // charged after 300 ms, so in the last nanosecond of the day
		time.Sleep(time.Until(midnight))
		_, _ = psp.charge(t.Context(), second, "tok_silent_capture") // charged at once, so at midnight
		if _, err := psp.refund(t.Context(), refundOf(first, 2000)); err != nil {
			t.Fatal(err)
		}
		if _, err := psp.charge(t.Context(), newOrder(), "tok_decline"); err != nil { // never in a file
			t.Fatal(err)
		}

		charges, refunds := psp.charges(""), psp.refunds("")
		if len(charges) != 2 || len(refunds) != 1 {
			t.Fatalf("record = %+v and %+v, want two charges and a refund", charges, refunds)
		}
		line := func(kind string, o order, reference string, at time.Time) string {
			return fmt.Sprintf("%s,%s,%d,USD,%s,%s", o.AttemptRef, kind, o.AmountMinor, reference, at.Format(time.RFC3339Nano))
		}
		for date, want := range map[string][]string{
			"1999-12-31": {},
			"2000-01-01": {line("charge", first, charges[0].Reference, midnight.Add(-1).UTC())},
			"2000-01-02": {
				line("charge", second, charges[1].Reference, midnight.UTC()),
				line("refund", refunds[0].order, refunds[0].Reference, refunds[0].RefundedAt),
			},
			"2000-01-03": {},
		} {
			if got := psp.export(date); !slices.Equal(got, want) {
				t.Errorf("settlement of %s\n got %q\nwant %q", date, got, want)
			}
		}
	})
}

func TestSettlementFaults(t *testing.T) {
	const today = "2000-01-01"
	for fault, change := range map[string]func(file []string, i int) []string{
		"omit":   func(file []string, i int) []string { return slices.Delete(file, i, i+1) },
		"repeat": func(file []string, i int) []string { return slices.Insert(file, i, file[i]) },
		"alter": func(file []string, i int) []string {
			file[i] = strings.NewReplacer(",5000,", ",5001,", ",2000,", ",2001,").Replace(file[i])
			return file
		},
	} {
		// An attempt that was charged twice has two lines. Even then, a fault changes only one.
		for target, i := range map[string]int{"charge": 0, "double charge": 1, "refund": 3} {
			t.Run(fault+" "+target, func(t *testing.T) {
				synctest.Test(t, func(t *testing.T) {
					psp, once, twice := newPSP(t), newOrder(), newOrder()
					psp.capture(once, twice, twice)
					if _, err := psp.refund(t.Context(), refundOf(once, 2000)); err != nil {
						t.Fatal(err)
					}
					file := psp.export(today)
					if len(file) != 4 {
						t.Fatalf("settlement = %q, want three charges and a refund", file)
					}
					psp.fault(fault, strings.Split(file[i], ",")[0])
					if got, want := psp.export(today), change(slices.Clone(file), i); !slices.Equal(got, want) {
						t.Errorf("settlement\n got %q\nwant %q", got, want)
					}
				})
			})
		}
	}

	// Nor does it change a second file, if the attempt was charged again on another day.
	t.Run("two days", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			psp, o := newPSP(t), newOrder()
			psp.capture(o)
			time.Sleep(24 * time.Hour)
			psp.capture(o)
			psp.fault("omit", o.AttemptRef)
			if first, second := psp.export(today), psp.export("2000-01-02"); len(first) != 0 || len(second) != 1 {
				t.Errorf("settlement = %q and %q, want only the second charge", first, second)
			}
		})
	})

	// What FR4-AC1 needs: one break of each type, in the same file.
	t.Run("one of each", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			psp, omitted, repeated, altered, untouched := newPSP(t), newOrder(), newOrder(), newOrder(), newOrder()
			psp.capture(omitted, repeated, altered, untouched)
			file, charges, invented := psp.export(today), psp.charges(""), uuid.NewV7().String()
			if len(file) != 4 {
				t.Fatalf("settlement = %q, want four charges", file)
			}
			psp.fault("omit", omitted.AttemptRef)
			psp.fault("repeat", repeated.AttemptRef)
			psp.fault("alter", altered.AttemptRef)
			psp.fault("invent", invented)
			time.Sleep(24 * time.Hour) // the invented line stays on the day it was asked for

			got := psp.export(today)
			want := []string{file[1], file[1], strings.Replace(file[2], ",5000,", ",5001,", 1), file[3]}
			if len(got) != 5 || !slices.Equal(got[:4], want) {
				t.Fatalf("settlement\n got %q\nwant %q and an invented line", got, want)
			}
			reference, ok := strings.CutPrefix(got[4], invented+",charge,1,USD,PR-")
			if !ok || !strings.HasSuffix(reference, ",2000-01-01T00:00:01.2Z") {
				t.Errorf("invented line = %q", got[4])
			}
			if again := psp.export(today); !slices.Equal(again, got) { // FR4-AC2 loads the same file twice
				t.Errorf("settlement, second time\n got %q\nwant %q", again, got)
			}

			// Only the file is wrong. The PSP still knows what it did.
			if now := psp.charges(""); !slices.Equal(now, charges) {
				t.Errorf("charges = %+v, want %+v", now, charges)
			}
			if a := psp.inquire(invented); a.Code != "not_found" {
				t.Errorf("inquiry = %+v, want not_found", a)
			}
			if tomorrow := psp.export("2000-01-02"); len(tomorrow) != 0 {
				t.Errorf("settlement of the next day = %q, want nothing", tomorrow)
			}
		})
	})
}

// A fault that can't do what it says must not look as if it had worked: a test would wait for its break in vain.
func TestImpossibleFaultIsRefused(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, charged, declined := newPSP(t), newOrder(), newOrder()
		psp.capture(charged)
		if _, err := psp.charge(t.Context(), declined, "tok_decline"); err != nil {
			t.Fatal(err)
		}
		refused := func(fault, attemptRef string) {
			t.Helper()
			body := `{"fault":"` + fault + `","attempt_ref":"` + attemptRef + `"}`
			if status, got := psp.do("POST", "/admin/settlement-faults", body); status != http.StatusBadRequest {
				t.Errorf("%s: %d %s, want 400", body, status, got)
			}
		}
		for _, fault := range []string{"omit", "repeat", "alter"} {
			refused(fault, uuid.NewV7().String())
			refused(fault, declined.AttemptRef)
		}
		refused("invent", charged.AttemptRef)
		refused("lose", charged.AttemptRef)
		refused("", charged.AttemptRef)

		psp.fault("invent", declined.AttemptRef) // the PSP's file has it, our books say declined
		refused("invent", declined.AttemptRef)
		psp.fault("omit", charged.AttemptRef)
		refused("repeat", charged.AttemptRef)
		if got := psp.export("2000-01-01"); len(got) != 1 {
			t.Errorf("settlement = %q, want only the invented line", got)
		}
	})
}

// export returns the lines of a settlement file, without the header.
func (p psp) export(date string) []string {
	p.t.Helper()
	status, file := p.do("GET", "/v1/settlements/"+date, "")
	lines := strings.Split(file, "\n") // the last one is empty, because every line ends with a newline
	if status != http.StatusOK || lines[0] != "attempt_ref,kind,amount_minor,currency,reference,processed_at" || lines[len(lines)-1] != "" {
		p.t.Fatalf("settlement of %s: %d %q", date, status, file)
	}
	return lines[1 : len(lines)-1]
}

func (p psp) fault(fault, attemptRef string) {
	p.t.Helper()
	p.set("POST", "/admin/settlement-faults", `{"fault":"`+fault+`","attempt_ref":"`+attemptRef+`"}`)
}
