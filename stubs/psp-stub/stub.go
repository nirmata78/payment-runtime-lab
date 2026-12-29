package main

import (
	"context"
	"encoding/json/v2"
	"errors"
	"net/http"
	"net/url"
	"regexp"
	"slices"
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
	// What a service calls.
	mux.HandleFunc("POST /v1/charges", s.unlessDown(s.charge))
	mux.HandleFunc("POST /v1/refunds", s.unlessDown(s.refund))
	mux.HandleFunc("GET /v1/attempts/{attempt_ref}", s.unlessDown(s.inquire))
	mux.HandleFunc("GET /v1/settlements/{date}", s.unlessDown(s.settlement))
	// What a test calls. This works in every mode.
	mux.HandleFunc("GET /admin/charges", s.withRecord(s.listCharges))
	mux.HandleFunc("GET /admin/refunds", s.withRecord(s.listRefunds))
	mux.HandleFunc("PUT /admin/mode", s.withRecord(s.setMode))
	mux.HandleFunc("POST /admin/settlement-faults", s.withRecord(s.addFault))
	mux.HandleFunc("POST /admin/reset", s.reset)
	mux.HandleFunc("GET /healthz", func(http.ResponseWriter, *http.Request) {})
	return mux
}

// withRecord passes on the record that is there when a request comes in. The request keeps it. After a reset,
// a late capture therefore lands in the old record and can't turn up in the next test.
func (s *stub) withRecord(handle func(http.ResponseWriter, *http.Request, *record)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		handle(w, r, s.record.Load())
	}
}

// unlessDown answers 503 in outage mode, before it reads the request. Otherwise it passes on the mode too. The
// request keeps that as well: a new mode is only for the requests that come in after it.
func (s *stub) unlessDown(handle func(http.ResponseWriter, *http.Request, *record, mode)) http.HandlerFunc {
	return s.withRecord(func(w http.ResponseWriter, r *http.Request, record *record) {
		mode := record.currentMode()
		if mode == modeOutage {
			// Otherwise net/http would wait for the body before it sends the answer.
			_ = http.NewResponseController(w).EnableFullDuplex()
			reply(w, http.StatusServiceUnavailable, refusal{Code: "unavailable", Detail: "the PSP is down and did not process this request"})
			return
		}
		handle(w, r, record, mode)
	})
}

// tokens are the payment tokens of architecture §9. charge has a case for each of them.
var tokens = []string{
	"tok_ok", "tok_decline", "tok_unmapped", "tok_silent_capture", "tok_late_capture", "tok_never", "tok_slow_body",
}

type chargeRequest struct {
	order
	PaymentToken string `json:"payment_token"`
}

// charge does what the payment token says. Like a real PSP, it finishes what it started: if the caller
// hangs up, the card is charged all the same.
func (s *stub) charge(w http.ResponseWriter, r *http.Request, record *record, mode mode) {
	var req chargeRequest
	if !read(w, r, &req, "attempt_ref, payment_id, amount_minor, currency and payment_token") {
		return
	}
	order, token := req.order, req.PaymentToken
	if mode == modeSilent {
		token = "tok_silent_capture"
	}

	switch token {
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
	}
}

// refund has no token, so it fails only in a mode. It finishes what it started, like charge.
func (s *stub) refund(w http.ResponseWriter, r *http.Request, record *record, mode mode) {
	var o order
	if !read(w, r, &o, "attempt_ref, payment_id, amount_minor and currency") {
		return
	}
	if mode == modeSilent {
		record.refund(o)
		s.staySilent(r.Context()) // doesn't return
	}
	time.Sleep(s.config.AnswerDelay)
	reply(w, http.StatusOK, record.refund(o))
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

func (s *stub) inquire(w http.ResponseWriter, r *http.Request, record *record, _ mode) {
	attemptRef := r.PathValue("attempt_ref")
	if !isUUID(attemptRef) {
		refuse(w, "attempt_ref must be a UUID")
		return
	}
	reply(w, http.StatusOK, record.inquire(attemptRef))
}

type chargeList struct {
	Charges []charge `json:"charges"`
}

func (s *stub) listCharges(w http.ResponseWriter, r *http.Request, record *record) {
	if attemptRef, paymentID, ok := filters(w, r); ok {
		charges, _ := record.find(attemptRef, paymentID)
		reply(w, http.StatusOK, chargeList{charges})
	}
}

type refundList struct {
	Refunds []refund `json:"refunds"`
}

func (s *stub) listRefunds(w http.ResponseWriter, r *http.Request, record *record) {
	if attemptRef, paymentID, ok := filters(w, r); ok {
		_, refunds := record.find(attemptRef, paymentID)
		reply(w, http.StatusOK, refundList{refunds})
	}
}

// filters reads the filters of a list, or refuses the request.
func filters(w http.ResponseWriter, r *http.Request) (attemptRef, paymentID string, ok bool) {
	query, err := url.ParseQuery(r.URL.RawQuery)
	ok = err == nil
	for name, values := range query {
		known := name == "attempt_ref" || name == "payment_id"
		ok = ok && known && len(values) == 1 && isUUID(values[0])
	}
	if !ok {
		// Ignoring a mistyped filter would list everything, and a test would count the wrong charges.
		refuse(w, "the only filters are attempt_ref and payment_id, each with one UUID")
	}
	return query.Get("attempt_ref"), query.Get("payment_id"), ok
}

type modeRequest struct {
	Mode mode `json:"mode"`
}

func (r modeRequest) validate() error {
	switch r.Mode {
	case modeNormal, modeOutage, modeSilent:
		return nil
	}
	return errors.New("mode must be normal, outage or silent")
}

func (s *stub) setMode(w http.ResponseWriter, r *http.Request, record *record) {
	var req modeRequest
	if !read(w, r, &req, "mode") {
		return
	}
	record.setMode(req.Mode)
	w.WriteHeader(http.StatusNoContent)
}

func (s *stub) reset(w http.ResponseWriter, _ *http.Request) {
	s.record.Store(newRecord())
	w.WriteHeader(http.StatusNoContent)
}

// read parses a JSON body and validates it, or refuses the request. fields is what the body must have.
func read(w http.ResponseWriter, r *http.Request, body interface{ validate() error }, fields string) bool {
	if err := json.UnmarshalRead(r.Body, body, json.RejectUnknownMembers(true)); err != nil {
		// Don't pass the error on. It can quote the body, and with it a card number sent by mistake.
		refuse(w, "the body must be a JSON object with "+fields+", each of the right type, and nothing else")
		return false
	}
	if err := body.validate(); err != nil {
		refuse(w, err.Error())
		return false
	}
	return true
}

// The errors of a validate method never repeat a value from the request.

func (r chargeRequest) validate() error {
	if err := r.order.validate(); err != nil {
		return err
	}
	if !slices.Contains(tokens, r.PaymentToken) {
		return errors.New("payment_token is not one of the stub's tokens")
	}
	return nil
}

var currencyCode = regexp.MustCompile(`^[A-Z]{3}$`)

func (o order) validate() error {
	switch {
	case !isUUID(o.AttemptRef):
		return errors.New("attempt_ref must be a UUID")
	case !isUUID(o.PaymentID):
		return errors.New("payment_id must be a UUID")
	case o.AmountMinor < 1 || o.AmountMinor > 999_999_999_999: // as in the API contract
		return errors.New("amount_minor must be between 1 and 999999999999")
	case !currencyCode.MatchString(o.Currency):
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
