package main

import (
	"crypto/rand"
	"slices"
	"sync"
	"time"
)

// order is what the caller wants charged or refunded. The payment token isn't part of it, so it can't end
// up in the record (hard rule 14).
type order struct {
	AttemptRef  string `json:"attempt_ref"`
	PaymentID   string `json:"payment_id"`
	AmountMinor int64  `json:"amount_minor"`
	Currency    string `json:"currency"`
}

// charge is money taken from a card.
type charge struct {
	Reference string `json:"reference"` // the PSP's own ID
	order
	ChargedAt time.Time `json:"charged_at"`
}

// refund is money given back to a card.
type refund struct {
	Reference string `json:"reference"`
	order
	RefundedAt time.Time `json:"refunded_at"`
}

// answer is what the PSP says about an attempt, to a charge, a refund and an inquiry.
type answer struct {
	AttemptRef string `json:"attempt_ref"`
	Code       string `json:"code"`
	Reference  string `json:"reference,omitzero"`
}

const (
	codeCaptured = "captured"
	codeRefunded = "refunded"
	codeDeclined = "declined"
	codeNotFound = "not_found" // only an inquiry gets this one
)

// mode is how the whole PSP behaves.
type mode string

const (
	modeNormal mode = "normal" // the payment token decides
	modeOutage mode = "outage" // every request gets a 503, and nothing is processed
	modeSilent mode = "silent" // every charge and refund is made, and none is answered
)

// record is what this PSP really did, and how it was told to fail. Tests count charges and refunds here,
// not in our own databases. A reset replaces all of it.
//
// The lists only ever grow. So whoever took one under the lock can go on reading it without the lock.
type record struct {
	mu       sync.Mutex
	charges  []charge          // in the order they were made
	refunds  []refund          // the same
	answers  map[string]answer // what an inquiry gets, by attempt_ref
	mode     mode
	faults   map[string]fault // what the settlement export gets wrong, by attempt_ref
	invented []line           // the lines that a fault added to the export
}

func newRecord() *record {
	return &record{answers: make(map[string]answer), mode: modeNormal, faults: make(map[string]fault)}
}

// charge takes the money every time it is called, even for an attempt it has seen before. Removing the
// duplicate would hide the very mistake that the record has to prove.
func (r *record) charge(o order) answer {
	// The reference is random because it has to stay unique after a reset or a restart, when the
	// services still hold the old ones. Nothing depends on its value.
	a := answer{AttemptRef: o.AttemptRef, Code: codeCaptured, Reference: "PR-" + rand.Text()}

	r.mu.Lock()
	defer r.mu.Unlock()
	// The time is taken under the lock. Otherwise charges that overlap could be listed in the wrong order.
	r.charges = append(r.charges, charge{Reference: a.Reference, order: o, ChargedAt: time.Now().UTC()})
	r.answers[o.AttemptRef] = a
	return a
}

// refund gives money back every time it is called, just as charge takes it. It doesn't add up the amounts
// either: a service that refunds too much has to show up in the record, and not be saved by the PSP. All it
// declines is a refund for a payment that this PSP never charged.
func (r *record) refund(o order) answer {
	a := answer{AttemptRef: o.AttemptRef, Code: codeRefunded, Reference: "PR-" + rand.Text()}

	r.mu.Lock()
	defer r.mu.Unlock()
	// A scan is good enough: the load tests send no refunds, and an index would need memory for every charge.
	if !slices.ContainsFunc(r.charges, func(c charge) bool { return c.PaymentID == o.PaymentID }) {
		return r.declined(o)
	}
	r.refunds = append(r.refunds, refund{Reference: a.Reference, order: o, RefundedAt: time.Now().UTC()})
	r.answers[o.AttemptRef] = a
	return a
}

func (r *record) decline(o order) answer {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.declined(o)
}

// declined is decline for a caller that holds the lock.
func (r *record) declined(o order) answer {
	a := answer{AttemptRef: o.AttemptRef, Code: codeDeclined}
	if _, known := r.answers[o.AttemptRef]; !known { // money that moved has moved
		r.answers[o.AttemptRef] = a
	}
	return a
}

func (r *record) inquire(attemptRef string) answer {
	r.mu.Lock()
	defer r.mu.Unlock()
	if a, known := r.answers[attemptRef]; known {
		return a
	}
	return answer{AttemptRef: attemptRef, Code: codeNotFound}
}

// find returns the charges and refunds that match. An empty argument matches all of them.
func (r *record) find(attemptRef, paymentID string) (charges []charge, refunds []refund) {
	matches := func(o order) bool {
		return (attemptRef == "" || o.AttemptRef == attemptRef) && (paymentID == "" || o.PaymentID == paymentID)
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	if attemptRef == "" && paymentID == "" {
		return r.charges, r.refunds // not a copy, which might not fit in the container after a long load test
	}
	for _, c := range r.charges {
		if matches(c.order) {
			charges = append(charges, c)
		}
	}
	for _, f := range r.refunds {
		if matches(f.order) {
			refunds = append(refunds, f)
		}
	}
	return charges, refunds
}

func (r *record) setMode(m mode) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.mode = m
}

func (r *record) inMode(m mode) bool {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.mode == m
}
