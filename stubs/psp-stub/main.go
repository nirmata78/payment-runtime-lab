// Command psp-stub is a payment service provider that fails on request, always in the same way, and
// can say afterwards what it really charged. The README describes its API.
package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
	"time"
)

// config is read from the environment once, at the start. Its fields are exported so that the log shows
// 20s and not 20000000000.
type config struct {
	Addr             string
	AnswerDelay      time.Duration // before an ordinary answer
	DropDelay        time.Duration // before a silent connection is dropped
	LateCaptureDelay time.Duration // before tok_late_capture charges, counted from the request
	SlowBodyDuration time.Duration // for the whole body of tok_slow_body
}

var defaultConfig = config{
	Addr:             "127.0.0.1:8080",
	AnswerDelay:      300 * time.Millisecond,
	DropDelay:        5 * time.Second,
	LateCaptureDelay: 20 * time.Second,
	SlowBodyDuration: 10 * time.Second,
}

func configFromEnv() (config, error) {
	cfg := defaultConfig
	if addr := os.Getenv("STUB_ADDR"); addr != "" {
		cfg.Addr = addr
	}
	for name, setting := range map[string]*time.Duration{
		"STUB_ANSWER_DELAY":       &cfg.AnswerDelay,
		"STUB_DROP_DELAY":         &cfg.DropDelay,
		"STUB_LATE_CAPTURE_DELAY": &cfg.LateCaptureDelay,
		"STUB_SLOW_BODY_DURATION": &cfg.SlowBodyDuration,
	} {
		value := os.Getenv(name)
		if value == "" {
			continue
		}
		d, err := time.ParseDuration(value)
		if err != nil || d < 0 {
			return config{}, fmt.Errorf("%s is %q, want a duration such as 300ms or 20s", name, value)
		}
		*setting = d
	}
	return cfg, nil
}

func main() {
	cfg, err := configFromEnv()
	if err != nil {
		log.Fatal(err)
	}
	log.Printf("psp-stub starts with %+v", cfg)
	// No server timeouts: a connection must drop only when a token asks for it.
	log.Fatal(http.ListenAndServe(cfg.Addr, newStub(cfg)))
}
