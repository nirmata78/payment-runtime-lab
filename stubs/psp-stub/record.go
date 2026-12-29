package main

import (
	"crypto/rand"
	"sync"
	"time"
)

// order is what the caller wants charged. The payment token isn't part of it, so it can't end up in
// the record (hard rule 14).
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

// answer is what the PSP says about an attempt, to a charge and to an inquiry.
type answer struct {
	AttemptRef string `json:"attempt_ref"`
	Code       string `json:"code"`
	Reference  string `json:"reference,omitzero"`
}

const (
	codeCaptured = "captured"
	codeDeclined = "declined"
	codeNotFound = "not_found" // only an inquiry gets this one
)

// record is what this PSP really did. Tests count charges here, not in our own databases.
type record struct {
	mu      sync.Mutex
	charges []charge          // in the order they were made
	answers map[string]answer // what an inquiry gets, by attempt_ref
}

func newRecord() *record {
	return &record{answers: make(map[string]answer)}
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

func (r *record) decline(o order) answer {
	a := answer{AttemptRef: o.AttemptRef, Code: codeDeclined}

	r.mu.Lock()
	defer r.mu.Unlock()
	if _, known := r.answers[o.AttemptRef]; !known { // a charge stays a charge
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

// find returns the charges that match. An empty argument matches every charge.
func (r *record) find(attemptRef, paymentID string) []charge {
	r.mu.Lock()
	defer r.mu.Unlock()
	var found []charge
	for _, c := range r.charges {
		if (attemptRef == "" || c.AttemptRef == attemptRef) && (paymentID == "" || c.PaymentID == paymentID) {
			found = append(found, c)
		}
	}
	return found
}
