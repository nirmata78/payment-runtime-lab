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
func TestS1SimultaneousChargesAreAllCounted(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp, o := newPSP(t), newOrder()
		var callers sync.WaitGroup
		for range 50 {
			callers.Go(func() {
				if got, err := psp.charge(t.Context(), o, "tok_ok"); got.Code != "captured" || err != nil {
					t.Errorf("answer = %+v, error %v; want captured", got, err)
				}
			})
		}
		callers.Wait()

		references := make(map[string]bool)
		for _, c := range psp.charges("?payment_id=" + o.PaymentID) {
			references[c.Reference] = true
		}
		if len(references) != 50 {
			t.Errorf("%d charges with a reference of their own, want 50", len(references))
		}
	})
}

// "Oldest first" has to hold when charges overlap too. This one needs real time: in a bubble, they would
// all happen at the same moment.
func TestOverlappingChargesAreListedOldestFirst(t *testing.T) {
	r, o := newRecord(), newOrder()
	var callers sync.WaitGroup
	for range 50 {
		callers.Go(func() {
			for range 200 {
				r.charge(o)
			}
		})
	}
	callers.Wait()
	byTime := func(a, b charge) int { return a.ChargedAt.Compare(b.ChargedAt) }
	if !slices.IsSortedFunc(r.find("", ""), byTime) {
		t.Error("a charge is listed after a newer one")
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

		if status, _ := psp.do("POST", "/admin/reset", ""); status != http.StatusNoContent {
			t.Errorf("status = %d, want 204", status)
		}

		time.Sleep(time.Minute) // the pending charge would have landed by now
		psp.expect(charged, time.Now(), nil, "not_found")
		psp.expect(pending, time.Now(), nil, "not_found")
		if got := psp.charges(""); len(got) != 0 {
			t.Errorf("charges = %+v, want none", got)
		}
	})
}

func TestListCharges(t *testing.T) {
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

		// A filter it doesn't understand must not list every charge: a test would count the wrong ones.
		for _, query := range []string{
			"?paymentId=" + a.PaymentID,
			"?payment_id=",
			"?payment_id=A-101",
			"?payment_id=" + a.PaymentID + "&payment_id=" + b.PaymentID,
			"?payment_id=" + a.PaymentID + ";attempt_ref=" + a.AttemptRef,
		} {
			if status, _ := psp.do("GET", "/admin/charges"+query, ""); status != http.StatusBadRequest {
				t.Errorf("charges%s: status %d, want 400", query, status)
			}
		}
	})
}

const (
	validBody = `{"attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10","payment_id":"01a4c8ab-905b-7507-9474-d484610abf46",` +
		`"amount_minor":5000,"currency":"USD","payment_token":"tok_ok"}`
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
	})
}

func TestRefusedRequestChargesNothing(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		psp := newPSP(t)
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
			status, got := psp.do("POST", "/v1/charges", body)
			if status != http.StatusBadRequest || !strings.HasPrefix(got, `{"code":"invalid_request","detail":"`) {
				t.Errorf("%s: %d %s, want 400 invalid_request", change.name, status, got)
			}
			if strings.Contains(got, cardNumber) {
				t.Errorf("%s: the answer repeats a card number: %s", change.name, got)
			}
		}
		if got := psp.charges(""); len(got) != 0 {
			t.Errorf("charges = %+v, want none", got)
		}
		if status, _ := psp.do("GET", "/v1/attempts/"+cardNumber, ""); status != http.StatusBadRequest {
			t.Errorf("inquiry by card number: status %d, want 400", status)
		}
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

// charge returns once the answer is complete, or the connection is gone.
func (p psp) charge(ctx context.Context, o order, token string) (answer, error) {
	p.t.Helper()
	resp, err := p.send(ctx, "POST", "/v1/charges", toJSON(p.t, chargeRequest{o, token}))
	if err != nil {
		return answer{}, err
	}
	defer resp.Body.Close()
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return answer{}, err
	}
	if resp.StatusCode != http.StatusOK {
		p.t.Fatalf("status %d: %s", resp.StatusCode, body)
	}
	return fromJSON[answer](p.t, string(body)), nil
}

func (p psp) charges(query string) []charge {
	p.t.Helper()
	status, body := p.do("GET", "/admin/charges"+query, "")
	if status != http.StatusOK {
		p.t.Fatalf("charges%s: status %d: %s", query, status, body)
	}
	return fromJSON[chargeList](p.t, body).Charges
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
	if !slices.Equal(got, charges) {
		p.t.Errorf("charged after %v, want %v", got, charges)
	}
	status, body := p.do("GET", "/v1/attempts/"+o.AttemptRef, "")
	if a := fromJSON[answer](p.t, body); status != http.StatusOK || a.Code != inquiry || a.AttemptRef != o.AttemptRef {
		p.t.Errorf("inquiry = %d %s, want 200 with code %q", status, body, inquiry)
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
