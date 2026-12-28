package main

import (
	"context"
	"encoding/json/v2"
	"errors"
	"net/http"
	"net/url"
	"regexp"
	"strconv"
	"sync/atomic"
	"time"
	"uuid"
)

// stub is one PSP.
type stub struct {
	config config
	record atomic.Pointer[record]
}

func newStub(cfg config) http.Handler {
	s := &stub{config: cfg}
	s.record.Store(newRecord())

	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/charges", s.charge)
	mux.HandleFunc("GET /v1/attempts/{attempt_ref}", s.inquire)
	mux.HandleFunc("GET /admin/charges", s.listCharges)
	mux.HandleFunc("POST /admin/reset", s.reset)
	mux.HandleFunc("GET /healthz", func(http.ResponseWriter, *http.Request) {})
	return mux
}

type chargeRequest struct {
	order
	PaymentToken string `json:"payment_token"`
}

// charge does what the payment token says. Like a real PSP, it finishes what it started: if the caller
// hangs up, the card is charged all the same.
func (s *stub) charge(w http.ResponseWriter, r *http.Request) {
	var req chargeRequest
	if err := json.UnmarshalRead(r.Body, &req, json.RejectUnknownMembers(true)); err != nil {
		// Don't pass the error on. It can quote the body, and with it a card number sent by mistake.
		refuse(w, "the body must be a JSON object with attempt_ref, payment_id, amount_minor, currency and "+
			"payment_token, each of the right type, and nothing else")
		return
	}
	if err := req.validate(); err != nil {
		refuse(w, err.Error())
		return
	}

	// This request keeps the record it started with. After a reset, a late capture therefore lands in
	// the old record and can't turn up in the next test.
	order, record := req.order, s.record.Load()

	switch req.PaymentToken {
	case "tok_ok":
		time.Sleep(s.config.AnswerDelay)
		reply(w, http.StatusOK, record.charge(order))
	case "tok_decline":
		time.Sleep(s.config.AnswerDelay)
		reply(w, http.StatusOK, record.decline(order))
	case "tok_unmapped":
		// A decline under a code that no adapter knows, like the 912 in SD-44's challenge 4. An
		// inquiry gets the plain "declined".
		time.Sleep(s.config.AnswerDelay)
		record.decline(order)
		reply(w, http.StatusOK, answer{AttemptRef: order.AttemptRef, Code: "912"})
	case "tok_silent_capture":
		record.charge(order)
		s.staySilent(r.Context())
	case "tok_late_capture":
		time.AfterFunc(s.config.LateCaptureDelay, func() { record.charge(order) })
		s.staySilent(r.Context())
	case "tok_never":
		s.staySilent(r.Context())
	case "tok_slow_body":
		s.trickle(w, record.charge(order))
	default:
		refuse(w, "payment_token is not one of the stub's tokens")
	}
}

// staySilent sends nothing and then drops the connection. It doesn't return.
func (s *stub) staySilent(ctx context.Context) {
	select {
	case <-time.After(s.config.DropDelay):
	case <-ctx.Done(): // the caller hung up first
	}
	panic(http.ErrAbortHandler) // how net/http is told to close the connection without an answer
}

// trickle sends the headers at once, then the body one byte at a time. A limit on the wait for the
// headers, or on the wait between two reads, never fires. Only a limit on the whole exchange does.
func (s *stub) trickle(w http.ResponseWriter, a answer) {
	body, err := json.Marshal(a)
	if err != nil {
		panic(err)
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Content-Length", strconv.Itoa(len(body)))
	conn := http.NewResponseController(w)
	_ = conn.Flush() // sends the headers
	start := time.Now()
	for i := range body {
		// Each byte is timed from the start. A plain pause between them would add up its own errors.
		time.Sleep(time.Until(start.Add(s.config.SlowBodyDuration * time.Duration(i+1) / time.Duration(len(body)))))
		_, _ = w.Write(body[i : i+1])
		if conn.Flush() != nil { // reports a failed Write too
			return // the caller hung up
		}
	}
}

func (s *stub) inquire(w http.ResponseWriter, r *http.Request) {
	attemptRef := r.PathValue("attempt_ref")
	if !isUUID(attemptRef) {
		refuse(w, "attempt_ref must be a UUID")
		return
	}
	reply(w, http.StatusOK, s.record.Load().inquire(attemptRef))
}

type chargeList struct {
	Charges []charge `json:"charges"`
}

func (s *stub) listCharges(w http.ResponseWriter, r *http.Request) {
	filter, err := url.ParseQuery(r.URL.RawQuery)
	valid := err == nil
	for name, values := range filter {
		known := name == "attempt_ref" || name == "payment_id"
		valid = valid && known && len(values) == 1 && isUUID(values[0])
	}
	if !valid {
		// Ignoring a mistyped filter would list every charge, and a test would count the wrong ones.
		refuse(w, "the only filters are attempt_ref and payment_id, each with one UUID")
		return
	}
	found := s.record.Load().find(filter.Get("attempt_ref"), filter.Get("payment_id"))
	reply(w, http.StatusOK, chargeList{found})
}

func (s *stub) reset(w http.ResponseWriter, _ *http.Request) {
	s.record.Store(newRecord())
	w.WriteHeader(http.StatusNoContent)
}

var currencyCode = regexp.MustCompile(`^[A-Z]{3}$`)

// validate leaves the token to charge. Its errors never repeat a value from the request.
func (r chargeRequest) validate() error {
	switch {
	case !isUUID(r.AttemptRef):
		return errors.New("attempt_ref must be a UUID")
	case !isUUID(r.PaymentID):
		return errors.New("payment_id must be a UUID")
	case r.AmountMinor < 1 || r.AmountMinor > 999_999_999_999: // as in the API contract
		return errors.New("amount_minor must be between 1 and 999999999999")
	case !currencyCode.MatchString(r.Currency):
		return errors.New("currency must be three capital letters")
	}
	return nil
}

// isUUID accepts only the canonical form, in lower case. That also keeps card numbers out.
func isUUID(s string) bool {
	id, err := uuid.Parse(s)
	return err == nil && id.String() == s
}

type refusal struct {
	Code   string `json:"code"`
	Detail string `json:"detail"`
}

func refuse(w http.ResponseWriter, detail string) {
	reply(w, http.StatusBadRequest, refusal{Code: "invalid_request", Detail: detail})
}

func reply(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.MarshalWrite(w, body) // fails only if the caller hung up
}
