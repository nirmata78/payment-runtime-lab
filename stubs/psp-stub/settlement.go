package main

import (
	"crypto/rand"
	"encoding/csv"
	"errors"
	"maps"
	"net/http"
	"strconv"
	"time"
)

// line is one line of the settlement export.
type line struct {
	order
	kind        string // "charge" or "refund"
	reference   string
	processedAt time.Time
}

// fault makes a single line of the export wrong. The record stays right.
type fault string

const (
	faultOmit   fault = "omit"   // leaves the line out
	faultRepeat fault = "repeat" // writes it twice
	faultAlter  fault = "alter"  // adds 1 to its amount
	faultInvent fault = "invent" // adds a line for something that never happened
)

func (r *record) addFault(f fault, attemptRef string) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	code := r.answers[attemptRef].Code
	hasLine := code == codeCaptured || code == codeRefunded
	switch {
	case r.faults[attemptRef] != "":
		return errors.New("this attempt already has a fault")
	case f == faultInvent && hasLine:
		return errors.New("this attempt has a real line, so there is nothing to invent")
	case f != faultInvent && !hasLine:
		// Accepting it would leave the export right, and a test would wait for a break that never comes.
		return errors.New("this PSP has neither charged nor refunded this attempt, so it has no line")
	}
	r.faults[attemptRef] = f
	if f == faultInvent {
		r.invented = append(r.invented, line{
			order:       order{AttemptRef: attemptRef, AmountMinor: 1, Currency: "USD"},
			kind:        "charge",
			reference:   "PR-" + rand.Text(),
			processedAt: time.Now().UTC(),
		})
	}
	return nil
}

// settlement writes the export of one day in UTC: the charges, then the refunds, then the invented lines. It
// writes each line at once, because a list of them all might not fit in the container after a long load test.
func (r *record) settlement(date string, write func(line)) {
	r.mu.Lock()
	charges, refunds, invented, faults := r.charges, r.refunds, r.invented, maps.Clone(r.faults)
	r.mu.Unlock()

	export := func(l line) {
		fault := faults[l.AttemptRef]
		delete(faults, l.AttemptRef) // for the first line only, if the attempt has more, even on other days
		if l.processedAt.Format(time.DateOnly) != date {
			return
		}
		switch fault {
		case faultOmit:
		case faultRepeat:
			write(l)
			write(l)
		case faultAlter:
			l.AmountMinor++
			write(l)
		default:
			write(l)
		}
	}
	for _, c := range charges {
		export(line{c.order, "charge", c.Reference, c.ChargedAt})
	}
	for _, f := range refunds {
		export(line{f.order, "refund", f.Reference, f.RefundedAt})
	}
	for _, l := range invented {
		export(l)
	}
}

func (s *stub) settlement(w http.ResponseWriter, r *http.Request, record *record, _ mode) {
	date := r.PathValue("date")
	if _, err := time.Parse(time.DateOnly, date); err != nil {
		refuse(w, "the date must look like 2026-12-25")
		return
	}
	w.Header().Set("Content-Type", "text/csv; charset=utf-8")
	file := csv.NewWriter(w)
	_ = file.Write([]string{"attempt_ref", "kind", "amount_minor", "currency", "reference", "processed_at"})
	record.settlement(date, func(l line) {
		amount, at := strconv.FormatInt(l.AmountMinor, 10), l.processedAt.Format(time.RFC3339Nano)
		_ = file.Write([]string{l.AttemptRef, l.kind, amount, l.Currency, l.reference, at})
	})
	file.Flush() // like the writes before it, this fails only if the caller hung up
}

type faultRequest struct {
	Fault      fault  `json:"fault"`
	AttemptRef string `json:"attempt_ref"`
}

func (r faultRequest) validate() error {
	switch r.Fault {
	case faultOmit, faultRepeat, faultAlter, faultInvent:
	default:
		return errors.New("fault must be omit, repeat, alter or invent")
	}
	if !isUUID(r.AttemptRef) {
		return errors.New("attempt_ref must be a UUID")
	}
	return nil
}

func (s *stub) addFault(w http.ResponseWriter, r *http.Request, record *record) {
	var req faultRequest
	if !read(w, r, &req, "fault and attempt_ref") {
		return
	}
	if err := record.addFault(req.Fault, req.AttemptRef); err != nil {
		refuse(w, err.Error())
		return
	}
	w.WriteHeader(http.StatusNoContent)
}
