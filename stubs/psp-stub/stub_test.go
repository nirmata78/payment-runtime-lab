package main

import (
	"context"
	"encoding/json/v2"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"
	"uuid"
)

// These tests run in synctest bubbles, where time is fake: it jumps ahead as soon as every goroutine
// is waiting. So they use the stub's real delays, take no time, and see exact durations.

// behaviours is the token table of the README, with the default delays.
var behaviours = []struct {
	token   string
	code    string          // in the answer; empty if the stub drops the connection instead
	takes   time.Duration   // until the answer is complete, or the connection is dropped
	charges []time.Duration // when the card is charged, counted from the request
	inquiry string          // the code an inquiry gets in the end
}{
	{"tok_ok", "captured", 300 * time.Millisecond, []time.Duration{300 * time.Millisecond}, "captured"},
	{"tok_decline", "declined", 300 * time.Millisecond, nil, "declined"},
	{"tok_unmapped", "912", 300 * time.Millisecond, nil, "declined"},
	{"tok_silent_capture", "", 5 * time.Second, []time.Duration{0}, "captured"},
	{"tok_late_capture", "", 5 * time.Second, []time.Duration{20 * time.Second}, "captured"},
	{"tok_never", "", 5 * time.Second, nil, "not_found"},
	{"tok_slow_body", "captured", 10 * time.Second, []time.Duration{0}, "captured"},
}

func TestTokens(t *testing.T) {
	for _, want := range behaviours {
		t.Run(want.token, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				psp := newPSP(t)
				for range 2 { // twice in a row, at the same stub
					o, sent := newOrder(), time.Now()

					got, err := psp.charge(t.Context(), o, want.token)
					if dropped := errors.Is(err, io.EOF); got.Code != want.code || dropped != (want.code == "") {
						t.Errorf("answer = %+v, error %v; want code %q", got, err, want.code)
					}
					if took := time.Since(sent); took != want.takes {
						t.Errorf("took %v, want %v", took, want.takes)
					}

					time.Sleep(time.Minute) // longer than every delay
					psp.expect(o, sent, want.charges, want.inquiry)
				}
			})
		})
	}
}

// The moments are those of architecture §4: a service gives up after 1.5 s and first inquires after
// 15 s, but takes "not found" as final only after 30 s.
func TestLateCapture(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, o, sent := newPSP(t), newOrder(), time.Now()
		ctx, cancel := context.WithTimeout(t.Context(), 1500*time.Millisecond)
		defer cancel()
		if _, err := psp.charge(ctx, o, "tok_late_capture"); !errors.Is(err, context.DeadlineExceeded) {
			t.Fatalf("error = %v, want silence until the caller's deadline", err)
		}

		time.Sleep(time.Until(sent.Add(15 * time.Second)))
		psp.expect(o, sent, nil, "not_found")

		time.Sleep(time.Until(sent.Add(30 * time.Second)))
		psp.expect(o, sent, []time.Duration{20 * time.Second}, "captured")

		time.Sleep(time.Hour)
		psp.expect(o, sent, []time.Duration{20 * time.Second}, "captured")
	})
}

func TestSlowBody(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, o, sent := newPSP(t), newOrder(), time.Now()
		resp, err := psp.send(t.Context(), "POST", "/v1/charges", toJSON(t, chargeRequest{o, "tok_slow_body"}))
		if err != nil {
			t.Fatal(err)
		}
		defer resp.Body.Close()
		if took := time.Since(sent); took != 0 || resp.StatusCode != http.StatusOK {
			t.Errorf("status %d after %v, want 200 at once", resp.StatusCode, took)
		}
		psp.expect(o, sent, []time.Duration{0}, "captured") // charged before the body is there

		// The body never pauses for long, so a limit on the wait between two reads doesn't catch it.
		var body []byte
		var longestWait time.Duration
		for next := make([]byte, 1); ; {
			before := time.Now()
			n, err := resp.Body.Read(next)
			longestWait = max(longestWait, time.Since(before))
			body = append(body, next[:n]...)
			if err == io.EOF {
				break
			}
			if err != nil {
				t.Fatal(err)
			}
		}
		if took := time.Since(sent); took != 10*time.Second || longestWait > 200*time.Millisecond {
			t.Errorf("body took %v with waits of up to %v, want 10s with waits under 200ms", took, longestWait)
		}
		if got := fromJSON[answer](t, string(body)); got.Code != "captured" {
			t.Errorf("answer = %+v, want captured", got)
		}
	})
}

// A PSP finishes what it started. Whether the caller is still listening makes no difference.
func TestHangingUpChangesNothing(t *testing.T) {
	for _, want := range behaviours {
		t.Run(want.token, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				psp, o, sent := newPSP(t), newOrder(), time.Now()
				ctx, cancel := context.WithTimeout(t.Context(), 100*time.Millisecond)
				defer cancel()
				if _, err := psp.charge(ctx, o, want.token); !errors.Is(err, context.DeadlineExceeded) {
					t.Fatalf("error = %v, want the caller's own timeout", err)
				}
				time.Sleep(time.Minute)
				psp.expect(o, sent, want.charges, want.inquiry)
			})
		})
	}
	t.Run("refund", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			psp, paid := newPSP(t), newOrder()
			psp.capture(paid)
			back, sent := refundOf(paid, 2000), time.Now()
			ctx, cancel := context.WithTimeout(t.Context(), 100*time.Millisecond)
			defer cancel()
			if _, err := psp.refund(ctx, back); !errors.Is(err, context.DeadlineExceeded) {
				t.Fatalf("error = %v, want the caller's own timeout", err)
			}
			time.Sleep(time.Minute)
			psp.expectRefund(back, sent, []time.Duration{300 * time.Millisecond}, "refunded")
		})
	})
}

// A refund is recorded like a charge: right before the answer.
func TestRefund(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, paid := newPSP(t), newOrder()
		psp.capture(paid)

		back, sent := refundOf(paid, 2000), time.Now()
		if got, err := psp.refund(t.Context(), back); got.Code != "refunded" || err != nil {
			t.Errorf("answer = %+v, error %v; want refunded", got, err)
		}
		if took := time.Since(sent); took != 300*time.Millisecond {
			t.Errorf("took %v, want 300ms", took)
		}
		psp.expectRefund(back, sent, []time.Duration{300 * time.Millisecond}, "refunded")
		if got := psp.charges(""); len(got) != 1 {
			t.Errorf("charges = %+v, want the one that was refunded", got)
		}

		// A payment that this PSP never charged. Perhaps the other PSP did.
		stray, sent := refundOf(newOrder(), 2000), time.Now()
		if got, err := psp.refund(t.Context(), stray); got.Code != "declined" || err != nil {
			t.Errorf("answer = %+v, error %v; want declined", got, err)
		}
		psp.expectRefund(stray, sent, nil, "declined")
	})
}

// The stub must hide neither a refund that was sent twice, nor one that exceeds the charge.
func TestS1SecondRefundIsRecordedToo(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, paid := newPSP(t), newOrder()
		psp.capture(paid)
		back, sent := refundOf(paid, paid.AmountMinor), time.Now()
		for range 2 {
			if got, err := psp.refund(t.Context(), back); got.Code != "refunded" || err != nil {
				t.Fatalf("answer = %+v, error %v; want refunded", got, err)
			}
		}
		psp.expectRefund(back, sent, []time.Duration{300 * time.Millisecond, 600 * time.Millisecond}, "refunded")
		if got := psp.refunds("?payment_id=" + paid.PaymentID); len(got) != 2 || got[0].Reference == got[1].Reference {
			t.Errorf("refunds = %+v, want two with different references", got)
		}
	})
}

func TestModes(t *testing.T) {
	// "Processed nothing" is a promise: a service takes the 503 as proof that it may pay somewhere else.
	t.Run("outage", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			psp, paid, late := newPSP(t), newOrder(), newOrder()
			psp.capture(paid)
			lateSent := time.Now()
			if _, err := psp.charge(t.Context(), late, "tok_late_capture"); !errors.Is(err, io.EOF) {
				t.Fatalf("error = %v, want a dropped connection", err)
			}
			psp.mode("outage")

			refused := []order{refundOf(paid, 2000)}
			requests := [][3]string{
				{"POST", "/v1/refunds", toJSON(t, refused[0])},
				{"GET", "/v1/attempts/" + paid.AttemptRef, ""},
				{"GET", "/v1/settlements/2000-01-01", ""},
				{"POST", "/v1/charges", "not JSON"},
			}
			for _, want := range behaviours {
				o := newOrder()
				refused = append(refused, o)
				requests = append(requests, [3]string{"POST", "/v1/charges", toJSON(t, chargeRequest{o, want.token})})
			}
			sent := time.Now()
			for _, r := range requests {
				if status, got := psp.do(r[0], r[1], r[2]); status != http.StatusServiceUnavailable || !strings.HasPrefix(got, `{"code":"unavailable","detail":"`) {
					t.Errorf("%v: %d %s, want 503 unavailable", r, status, got)
				}
			}
			if took := time.Since(sent); took != 0 {
				t.Errorf("took %v, want every answer at once", took)
			}
			// Not even a body that is still on its way holds the answer up.
			status, took, err := psp.slowly("POST", "/v1/charges", validBody, func() { time.Sleep(time.Second) })
			if status != http.StatusServiceUnavailable || took != 0 || err != nil {
				t.Errorf("slow body: status %d, error %v after %v; want 503 at once", status, err, took)
			}

			time.Sleep(time.Minute) // longer than every delay
			if charges, refunds := psp.charges(""), psp.refunds(""); len(charges) != 2 || len(refunds) != 0 {
				t.Errorf("record = %+v and %+v, want only the two charges from before", charges, refunds)
			}
			psp.mode("normal")
			psp.expect(late, lateSent, []time.Duration{20 * time.Second}, "captured") // accepted before, so it lands
			for _, o := range refused {
				if got := psp.inquire(o.AttemptRef); got.Code != "not_found" {
					t.Errorf("inquiry = %+v, want not_found", got)
				}
			}
			psp.capture(newOrder())
		})
	})

	for _, want := range behaviours { // whatever the token says
		t.Run("silent "+want.token, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				psp, o := newPSP(t), newOrder()
				psp.mode("silent")
				sent := time.Now()
				if _, err := psp.charge(t.Context(), o, want.token); !errors.Is(err, io.EOF) {
					t.Errorf("error = %v, want a dropped connection", err)
				}
				if took := time.Since(sent); took != 5*time.Second {
					t.Errorf("took %v, want 5s", took)
				}
				time.Sleep(time.Minute)
				psp.expect(o, sent, []time.Duration{0}, "captured")
			})
		})
	}

	t.Run("silent refund", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			psp, paid := newPSP(t), newOrder()
			psp.capture(paid)
			psp.mode("silent")
			back, sent := refundOf(paid, 2000), time.Now()
			if _, err := psp.refund(t.Context(), back); !errors.Is(err, io.EOF) {
				t.Errorf("error = %v, want a dropped connection", err)
			}
			if took := time.Since(sent); took != 5*time.Second {
				t.Errorf("took %v, want 5s", took)
			}
			psp.expectRefund(back, sent, []time.Duration{0}, "refunded")
			if got := psp.export("2000-01-01"); len(got) != 2 {
				t.Errorf("settlement = %q, want the charge and the refund", got)
			}
		})
	})
}

// The stub must not hide a second send, for example a retry made by an HTTP client on its own.
func TestS1SecondSendIsASecondCharge(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, o, sent := newPSP(t), newOrder(), time.Now()
		for range 2 {
			if _, err := psp.charge(t.Context(), o, "tok_silent_capture"); !errors.Is(err, io.EOF) {
				t.Fatalf("error = %v, want a dropped connection", err)
			}
		}
		if got := psp.charges("?payment_id=" + o.PaymentID); len(got) != 2 || got[0].Reference == got[1].Reference {
			t.Errorf("charges = %+v, want two with different references", got)
		}

		// A later decline of the same attempt doesn't make the PSP forget the money it took.
		if _, err := psp.charge(t.Context(), o, "tok_decline"); err != nil {
			t.Fatal(err)
		}
		psp.expect(o, sent, []time.Duration{0, 5 * time.Second}, "captured")
	})
}

// Clients retry all at once, so the record has to count right while requests overlap.
func TestS1SimultaneousRequestsAreAllCounted(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, o := newPSP(t), newOrder()
		atOnce := func(want string, send func() (answer, error)) {
			var callers sync.WaitGroup
			for range 50 {
				callers.Go(func() {
					if got, err := send(); got.Code != want || err != nil {
						t.Errorf("answer = %+v, error %v; want %s", got, err, want)
					}
				})
			}
			callers.Wait()
		}
		atOnce("captured", func() (answer, error) { return psp.charge(t.Context(), o, "tok_ok") })
		atOnce("refunded", func() (answer, error) { return psp.refund(t.Context(), refundOf(o, 1)) })

		references := make(map[string]bool)
		for _, c := range psp.charges("?payment_id=" + o.PaymentID) {
			references[c.Reference] = true
		}
		for _, f := range psp.refunds("?payment_id=" + o.PaymentID) {
			references[f.Reference] = true
		}
		if len(references) != 100 {
			t.Errorf("%d references, want 50 for the charges and 50 for the refunds", len(references))
		}
	})
}

// "Oldest first" has to hold when requests overlap too. This one needs real time: in a bubble, they would
// all happen at the same moment.
func TestOverlappingRequestsAreListedOldestFirst(t *testing.T) {
	r, o := newRecord(), newOrder()
	var callers sync.WaitGroup
	for range 50 {
		callers.Go(func() {
			for i := range 200 {
				r.charge(o)
				r.refund(o)
				if i == 100 { // read the lists while the others make them grow; the race detector is watching
					r.settlement("2000-01-01", func(line) {})
				}
			}
		})
	}
	callers.Wait()
	charges, refunds := r.find("", "")
	if !slices.IsSortedFunc(charges, func(a, b charge) int { return a.ChargedAt.Compare(b.ChargedAt) }) {
		t.Error("a charge is listed after a newer one")
	}
	if !slices.IsSortedFunc(refunds, func(a, b refund) int { return a.RefundedAt.Compare(b.RefundedAt) }) {
		t.Error("a refund is listed after a newer one")
	}
}

// After a long load test, a second copy of the record might not fit in the container. The stub would be
// killed, and the record lost.
func TestFullListIsNotACopy(t *testing.T) {
	r, o := newRecord(), newOrder()
	r.charge(o)
	r.refund(o)
	if charges, refunds := r.find("", ""); &charges[0] != &r.charges[0] || &refunds[0] != &r.refunds[0] {
		t.Error("the list is a copy")
	}
}

func TestReset(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, charged, pending := newPSP(t), newOrder(), newOrder()
		if _, err := psp.charge(t.Context(), charged, "tok_ok"); err != nil {
			t.Fatal(err)
		}
		if _, err := psp.charge(t.Context(), pending, "tok_late_capture"); !errors.Is(err, io.EOF) {
			t.Fatalf("error = %v, want a dropped connection", err)
		}
		if _, err := psp.refund(t.Context(), refundOf(charged, 2000)); err != nil {
			t.Fatal(err)
		}
		psp.fault("omit", charged.AttemptRef)
		psp.fault("invent", uuid.NewV7().String())
		psp.mode("silent")

		psp.set("POST", "/admin/reset", "")

		time.Sleep(time.Minute) // the pending charge would have landed by now
		psp.expect(charged, time.Now(), nil, "not_found")
		psp.expect(pending, time.Now(), nil, "not_found")
		if charges, refunds, file := psp.charges(""), psp.refunds(""), psp.export("2000-01-01"); len(charges)+len(refunds)+len(file) != 0 {
			t.Errorf("record = %+v and %+v, settlement = %q; want nothing", charges, refunds, file)
		}
		psp.capture(charged) // answered, so the mode is gone
		if file := psp.export("2000-01-01"); len(file) != 1 {
			t.Errorf("settlement = %q, want the new charge, so the fault is gone", file)
		}
	})
}

// A request belongs to the moment when it came in, even if its body takes longer. So one that a reset
// overtakes can't reach into the next test.
func TestResetOvertakesASlowRequest(t *testing.T) {
	for _, slow := range []struct {
		method, path, body string
		status             int
	}{
		{"POST", "/v1/charges", validBody, http.StatusOK},
		{"PUT", "/admin/mode", `{"mode":"silent"}`, http.StatusNoContent},
		{"POST", "/admin/settlement-faults", `{"fault":"invent","attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10"}`, http.StatusNoContent},
	} {
		t.Run(slow.path, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				psp := newPSP(t)
				status, _, err := psp.slowly(slow.method, slow.path, slow.body, func() { psp.set("POST", "/admin/reset", "") })
				if status != slow.status || err != nil {
					t.Errorf("status %d, error %v; want %d", status, err, slow.status)
				}
				if charges, file := psp.charges(""), psp.export("2000-01-01"); len(charges)+len(file) != 0 {
					t.Errorf("record = %+v, settlement = %q; want nothing", charges, file)
				}
				psp.capture(newOrder()) // answered, so the mode is still the normal one
			})
		})
	}
}

// The mode of that moment counts too.
func TestNewModeOvertakesASlowRequest(t *testing.T) {
	for _, mode := range []struct{ before, after string }{
		{"normal", "silent"}, {"normal", "outage"}, {"silent", "normal"}, {"silent", "outage"},
	} {
		t.Run(mode.before+", then "+mode.after, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				psp, paid := newPSP(t), newOrder()
				psp.capture(paid)
				for path, body := range map[string]string{
					"/v1/charges": toJSON(t, chargeRequest{newOrder(), "tok_ok"}),
					"/v1/refunds": toJSON(t, refundOf(paid, 2000)),
				} {
					psp.mode(mode.before)
					status, took, err := psp.slowly("POST", path, body, func() { psp.mode(mode.after) })
					if mode.before == "normal" && (status != http.StatusOK || took != 300*time.Millisecond) {
						t.Errorf("%s: status %d, error %v after %v; want 200 after 300ms", path, status, err, took)
					}
					if mode.before == "silent" && (!errors.Is(err, io.EOF) || took != 5*time.Second) {
						t.Errorf("%s: status %d, error %v after %v; want a dropped connection after 5s", path, status, err, took)
					}
				}
			})
		})
	}
}

func TestLists(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp := newPSP(t)
		a, b := newOrder(), newOrder()
		again := a // the same payment, under a new attempt
		again.AttemptRef = uuid.NewV7().String()
		for _, o := range []order{a, b, again} {
			if _, err := psp.charge(t.Context(), o, "tok_ok"); err != nil {
				t.Fatal(err)
			}
		}

		for query, want := range map[string][]order{
			"":                             {a, b, again}, // in the order they were made
			"?attempt_ref=" + b.AttemptRef: {b},
			"?payment_id=" + a.PaymentID:   {a, again},
			"?payment_id=" + a.PaymentID + "&attempt_ref=" + again.AttemptRef: {again},
			"?payment_id=" + a.PaymentID + "&attempt_ref=" + b.AttemptRef:     nil,
			"?payment_id=" + uuid.NewV7().String():                            nil,
		} {
			var got []order
			for _, c := range psp.charges(query) {
				got = append(got, c.order)
			}
			if !slices.Equal(got, want) {
				t.Errorf("charges%s = %+v, want %+v", query, got, want)
			}
		}

		backA, backB := refundOf(a, 2000), refundOf(b, 1000)
		for _, o := range []order{backA, backB} {
			if _, err := psp.refund(t.Context(), o); err != nil {
				t.Fatal(err)
			}
		}
		for query, want := range map[string][]order{
			"":                                 {backA, backB},
			"?payment_id=" + a.PaymentID:       {backA},
			"?attempt_ref=" + backB.AttemptRef: {backB},
			"?attempt_ref=" + b.AttemptRef:     nil, // that was the charge
		} {
			var got []order
			for _, f := range psp.refunds(query) {
				got = append(got, f.order)
			}
			if !slices.Equal(got, want) {
				t.Errorf("refunds%s = %+v, want %+v", query, got, want)
			}
		}

		// A filter it doesn't understand must not list every charge: a test would count the wrong ones.
		for _, query := range []string{
			"?paymentId=" + a.PaymentID,
			"?payment_id=",
			"?payment_id=A-101",
			"?payment_id=" + a.PaymentID + "&payment_id=" + b.PaymentID,
			"?payment_id=" + a.PaymentID + ";attempt_ref=" + a.AttemptRef,
		} {
			for _, list := range []string{"/admin/charges", "/admin/refunds"} {
				if status, _ := psp.do("GET", list+query, ""); status != http.StatusBadRequest {
					t.Errorf("%s%s: status %d, want 400", list, query, status)
				}
			}
		}
	})
}

const (
	validBody = `{"attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10","payment_id":"01a4c8ab-905b-7507-9474-d484610abf46",` +
		`"amount_minor":5000,"currency":"USD","payment_token":"tok_ok"}`
	validRefund = `{"attempt_ref":"01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21","payment_id":"01a4c8ab-905b-7507-9474-d484610abf46",` +
		`"amount_minor":2000,"currency":"USD"}`
	cardNumber = "4111111111111111" // a public test number
)

// The names on the wire, spelled out, because every other test shares the stub's own types.
func TestWireFormat(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp := newPSP(t)
		_, got := psp.do("POST", "/v1/charges", validBody)
		reference := fromJSON[answer](t, got).Reference
		if !strings.HasPrefix(reference, "PR-") {
			t.Errorf("reference = %q, want PR-…", reference)
		}
		captured := `{"attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10","code":"captured","reference":"` + reference + `"}`
		if got != captured {
			t.Errorf("charge\n got %s\nwant %s", got, captured)
		}
		if _, got := psp.do("GET", "/v1/attempts/01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10", ""); got != captured {
			t.Errorf("inquiry\n got %s\nwant %s", got, captured)
		}
		// Nothing here may come from the payment token (hard rule 14).
		record := `{"charges":[{"reference":"` + reference + `","attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10",` +
			`"payment_id":"01a4c8ab-905b-7507-9474-d484610abf46","amount_minor":5000,"currency":"USD","charged_at":"2000-01-01T00:00:00.3Z"}]}`
		if _, got := psp.do("GET", "/admin/charges", ""); got != record {
			t.Errorf("record\n got %s\nwant %s", got, record)
		}

		_, got = psp.do("POST", "/v1/refunds", validRefund)
		refundReference := fromJSON[answer](t, got).Reference
		if !strings.HasPrefix(refundReference, "PR-") {
			t.Errorf("reference = %q, want PR-…", refundReference)
		}
		if want := `{"attempt_ref":"01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21","code":"refunded","reference":"` + refundReference + `"}`; got != want {
			t.Errorf("refund\n got %s\nwant %s", got, want)
		}
		record = `{"refunds":[{"reference":"` + refundReference + `","attempt_ref":"01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21",` +
			`"payment_id":"01a4c8ab-905b-7507-9474-d484610abf46","amount_minor":2000,"currency":"USD","refunded_at":"2000-01-01T00:00:00.6Z"}]}`
		if _, got := psp.do("GET", "/admin/refunds", ""); got != record {
			t.Errorf("record\n got %s\nwant %s", got, record)
		}

		resp, err := psp.send(t.Context(), "GET", "/v1/settlements/2000-01-01", "")
		if err != nil {
			t.Fatal(err)
		}
		defer resp.Body.Close()
		file, err := io.ReadAll(resp.Body)
		settlement := "attempt_ref,kind,amount_minor,currency,reference,processed_at\n" +
			"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10,charge,5000,USD," + reference + ",2000-01-01T00:00:00.3Z\n" +
			"01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21,refund,2000,USD," + refundReference + ",2000-01-01T00:00:00.6Z\n"
		if string(file) != settlement || err != nil || resp.Header.Get("Content-Type") != "text/csv; charset=utf-8" {
			t.Errorf("settlement, %s, error %v\n got %s\nwant %s", resp.Header.Get("Content-Type"), err, file, settlement)
		}
	})
}

func TestRefusedRequestChangesNothing(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp := newPSP(t)
		refused := func(name, method, path, body string) {
			t.Helper()
			status, got := psp.do(method, path, body)
			if status != http.StatusBadRequest || !strings.HasPrefix(got, `{"code":"invalid_request","detail":"`) {
				t.Errorf("%s: %d %s, want 400 invalid_request", name, status, got)
			}
			if strings.Contains(got, cardNumber) {
				t.Errorf("%s: the answer repeats a card number: %s", name, got)
			}
		}
		for _, change := range []struct{ name, old, new string }{
			{"fractional amount", `5000`, `50.75`},
			{"amount with a decimal point", `5000`, `5000.0`},
			{"amount as text", `5000`, `"5000"`},
			{"zero", `5000`, `0`},
			{"negative", `5000`, `-5000`},
			{"no amount", `"amount_minor":5000,`, ``},
			{"card number as amount", `5000`, cardNumber},
			{"card number with a decimal point", `5000`, cardNumber + `.0`},
			{"card number as attempt_ref", `01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10`, cardNumber},
			{"card number in a UUID without hyphens", `01a4c8ab-905b-7507-9474-d484610abf46`, cardNumber + `8abcdef012345678`},
			{"card number as token", `tok_ok`, cardNumber},
			{"unknown token", `tok_ok`, `tok_oops`},
			{"no token", `,"payment_token":"tok_ok"`, ``},
			{"currency in lower case", `USD`, `usd`},
			{"unknown field", `"currency"`, `"cvv":"123","currency"`},
			{"repeated field", `"currency"`, `"amount_minor":1,"currency"`},
			{"not JSON", `{`, ``},
		} {
			body := strings.Replace(validBody, change.old, change.new, 1)
			if body == validBody {
				t.Fatalf("%s: the body didn't change", change.name)
			}
			refused(change.name, "POST", "/v1/charges", body)
		}
		for _, change := range []struct{ name, old, new string }{
			{"fractional refund", `2000`, `20.5`},
			{"refund of nothing", `2000`, `0`},
			{"refund without a payment", `"payment_id":"01a4c8ab-905b-7507-9474-d484610abf46",`, ``},
			{"card number as the refund's attempt_ref", `01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21`, cardNumber},
			{"refund with a payment token", `"currency"`, `"payment_token":"tok_ok","currency"`},
		} {
			body := strings.Replace(validRefund, change.old, change.new, 1)
			if body == validRefund {
				t.Fatalf("%s: the body didn't change", change.name)
			}
			refused(change.name, "POST", "/v1/refunds", body)
		}
		refused("inquiry by card number", "GET", "/v1/attempts/"+cardNumber, "")
		refused("card number as a date", "GET", "/v1/settlements/"+cardNumber, "")
		refused("a day that doesn't exist", "GET", "/v1/settlements/2026-02-30", "")
		refused("date without a leading zero", "GET", "/v1/settlements/2026-12-1", "")
		refused("unknown mode", "PUT", "/admin/mode", `{"mode":"offline"}`)
		refused("no mode", "PUT", "/admin/mode", `{}`)
		refused("mode with an unknown field", "PUT", "/admin/mode", `{"mode":"outage","for":"1m"}`)
		refused("fault for a card number", "POST", "/admin/settlement-faults", `{"fault":"invent","attempt_ref":"`+cardNumber+`"}`)
		refused("fault without an attempt", "POST", "/admin/settlement-faults", `{"fault":"invent"}`)

		if charges, refunds, file := psp.charges(""), psp.refunds(""), psp.export("2000-01-01"); len(charges)+len(refunds)+len(file) != 0 {
			t.Errorf("record = %+v and %+v, settlement = %q; want nothing", charges, refunds, file)
		}
		psp.capture(newOrder()) // answered, so the mode is still the normal one
	})
}

func TestConfig(t *testing.T) {
	for _, name := range []string{"STUB_ADDR", "STUB_ANSWER_DELAY", "STUB_DROP_DELAY", "STUB_LATE_CAPTURE_DELAY", "STUB_SLOW_BODY_DURATION"} {
		t.Setenv(name, "")
	}
	if got, err := configFromEnv(); got != defaultConfig || err != nil {
		t.Errorf("config = %+v, %v; want the defaults", got, err)
	}

	t.Setenv("STUB_ADDR", ":1")
	t.Setenv("STUB_ANSWER_DELAY", "2ms")
	t.Setenv("STUB_DROP_DELAY", "3ms")
	t.Setenv("STUB_LATE_CAPTURE_DELAY", "4ms")
	t.Setenv("STUB_SLOW_BODY_DURATION", "0s")
	want := config{Addr: ":1", AnswerDelay: 2 * time.Millisecond, DropDelay: 3 * time.Millisecond, LateCaptureDelay: 4 * time.Millisecond}
	if got, err := configFromEnv(); got != want || err != nil {
		t.Errorf("config = %+v, %v; want %+v", got, err, want)
	}
	for _, bad := range []string{"20", "-1s", "soon"} {
		t.Setenv("STUB_DROP_DELAY", bad)
		if _, err := configFromEnv(); err == nil || !strings.Contains(err.Error(), "STUB_DROP_DELAY") {
			t.Errorf("%q: error = %v, want one that names the variable", bad, err)
		}
	}
}

// psp is a stub with the default configuration, and a client that talks to it in memory.
type psp struct {
	t      *testing.T
	client *http.Client
}

// newPSP doesn't read the environment. A delay that somebody exported for `make up` must not fail a test.
func newPSP(t *testing.T) psp {
	t.Helper()
	return psp{t, httptest.NewTestServer(t, newStub(defaultConfig)).Client()}
}

func newOrder() order {
	return order{AttemptRef: uuid.NewV7().String(), PaymentID: uuid.NewV7().String(), AmountMinor: 5000, Currency: "USD"}
}

// send returns once the headers are there.
func (p psp) send(ctx context.Context, method, path, body string) (*http.Response, error) {
	p.t.Helper()
	req, err := http.NewRequestWithContext(ctx, method, "http://psp"+path, strings.NewReader(body))
	if err != nil {
		p.t.Fatal(err)
	}
	return p.client.Do(req)
}

// slowly sends the headers of a request, and its body only after meanwhile has run. took is the time until the
// answer came, or the connection was gone.
func (p psp) slowly(method, path, body string, meanwhile func()) (status int, took time.Duration, err error) {
	p.t.Helper()
	pipe, sender := io.Pipe()
	req, err := http.NewRequestWithContext(p.t.Context(), method, "http://psp"+path, pipe)
	if err != nil {
		p.t.Fatal(err)
	}
	sent := time.Now()
	var caller sync.WaitGroup
	caller.Go(func() {
		var resp *http.Response
		resp, err = p.client.Do(req)
		took = time.Since(sent)
		if err == nil {
			status = resp.StatusCode
			resp.Body.Close()
		}
	})
	synctest.Wait() // now the stub has the headers, but no body
	meanwhile()
	_, _ = io.WriteString(sender, body)
	sender.Close()
	caller.Wait()
	return status, took, err
}

// do is for requests that must get a complete answer.
func (p psp) do(method, path, body string) (status int, answer string) {
	p.t.Helper()
	resp, err := p.send(p.t.Context(), method, path, body)
	if err != nil {
		p.t.Fatal(err)
	}
	defer resp.Body.Close()
	b, err := io.ReadAll(resp.Body)
	if err != nil {
		p.t.Fatal(err)
	}
	return resp.StatusCode, string(b)
}

func (p psp) charge(ctx context.Context, o order, token string) (answer, error) {
	p.t.Helper()
	return p.post(ctx, "/v1/charges", toJSON(p.t, chargeRequest{o, token}))
}

func (p psp) refund(ctx context.Context, o order) (answer, error) {
	p.t.Helper()
	return p.post(ctx, "/v1/refunds", toJSON(p.t, o))
}

// post returns once the answer is complete, or the connection is gone.
func (p psp) post(ctx context.Context, path, body string) (answer, error) {
	p.t.Helper()
	resp, err := p.send(ctx, "POST", path, body)
	if err != nil {
		return answer{}, err
	}
	defer resp.Body.Close()
	got, err := io.ReadAll(resp.Body)
	if err != nil {
		return answer{}, err
	}
	if resp.StatusCode != http.StatusOK {
		p.t.Fatalf("status %d: %s", resp.StatusCode, got)
	}
	return fromJSON[answer](p.t, string(got)), nil
}

// capture makes the charges that a test needs before it can start.
func (p psp) capture(orders ...order) {
	p.t.Helper()
	for _, o := range orders {
		if got, err := p.charge(p.t.Context(), o, "tok_ok"); got.Code != "captured" || err != nil {
			p.t.Fatalf("answer = %+v, error %v; want captured", got, err)
		}
	}
}

// refundOf gives back part of a charge, or all of it.
func refundOf(o order, amount int64) order {
	o.AttemptRef, o.AmountMinor = uuid.NewV7().String(), amount
	return o
}

func (p psp) inquire(attemptRef string) answer {
	p.t.Helper()
	status, body := p.do("GET", "/v1/attempts/"+attemptRef, "")
	if status != http.StatusOK {
		p.t.Fatalf("inquiry: status %d: %s", status, body)
	}
	return fromJSON[answer](p.t, body)
}

// set is for the admin requests that change something.
func (p psp) set(method, path, body string) {
	p.t.Helper()
	if status, got := p.do(method, path, body); status != http.StatusNoContent {
		p.t.Fatalf("%s %s: %d %s, want 204", path, body, status, got)
	}
}

func (p psp) mode(mode string) {
	p.t.Helper()
	p.set("PUT", "/admin/mode", `{"mode":"`+mode+`"}`)
}

func (p psp) charges(query string) []charge {
	p.t.Helper()
	status, body := p.do("GET", "/admin/charges"+query, "")
	if status != http.StatusOK {
		p.t.Fatalf("charges%s: status %d: %s", query, status, body)
	}
	return fromJSON[chargeList](p.t, body).Charges
}

func (p psp) refunds(query string) []refund {
	p.t.Helper()
	status, body := p.do("GET", "/admin/refunds"+query, "")
	if status != http.StatusOK {
		p.t.Fatalf("refunds%s: status %d: %s", query, status, body)
	}
	return fromJSON[refundList](p.t, body).Refunds
}

// expect checks what the stub has on record for an attempt: when it was charged, counted from sent, and
// what an inquiry says.
func (p psp) expect(o order, sent time.Time, charges []time.Duration, inquiry string) {
	p.t.Helper()
	var got []time.Duration
	for _, c := range p.charges("?attempt_ref=" + o.AttemptRef) {
		if c.order != o {
			p.t.Errorf("charged %+v, want %+v", c.order, o)
		}
		got = append(got, c.ChargedAt.Sub(sent))
	}
	p.compare(o, got, charges, inquiry)
}

// expectRefund is expect for a refund.
func (p psp) expectRefund(o order, sent time.Time, refunds []time.Duration, inquiry string) {
	p.t.Helper()
	var got []time.Duration
	for _, f := range p.refunds("?attempt_ref=" + o.AttemptRef) {
		if f.order != o {
			p.t.Errorf("refunded %+v, want %+v", f.order, o)
		}
		got = append(got, f.RefundedAt.Sub(sent))
	}
	p.compare(o, got, refunds, inquiry)
}

func (p psp) compare(o order, got, want []time.Duration, inquiry string) {
	p.t.Helper()
	if !slices.Equal(got, want) {
		p.t.Errorf("on record after %v, want %v", got, want)
	}
	if a := p.inquire(o.AttemptRef); a.Code != inquiry || a.AttemptRef != o.AttemptRef {
		p.t.Errorf("inquiry = %+v, want code %q", a, inquiry)
	}
}

func toJSON(t *testing.T, v any) string {
	t.Helper()
	b, err := json.Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}

func fromJSON[T any](t *testing.T, s string) T {
	t.Helper()
	var v T
	if err := json.Unmarshal([]byte(s), &v, json.RejectUnknownMembers(true)); err != nil {
		t.Fatalf("%s: %v", s, err)
	}
	return v
}
