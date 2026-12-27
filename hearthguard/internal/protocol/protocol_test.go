package protocol

import (
	"testing"
	"time"
)

func at(hm string) time.Time {
	t, _ := time.ParseInLocation("2006-01-02 15:04", "2026-12-26 "+hm, time.UTC)
	return t
}

func TestWindowRemaining(t *testing.T) {
	cases := []struct {
		from, until, now string
		want             int
	}{
		{"08:00", "20:00", "07:59", 0},
		{"08:00", "20:00", "19:00", 3600},
		{"08:00", "20:00", "20:00", 0},
		{"18:00", "02:00", "23:00", 3 * 3600}, // across midnight
		{"18:00", "02:00", "01:00", 3600},
		{"18:00", "02:00", "12:00", 0},
		{"", "", "12:00", -1},
	}
	for _, c := range cases {
		if got := WindowRemaining(c.from, c.until, at(c.now)); got != c.want {
			t.Errorf("%s–%s at %s: %d, want %d", c.from, c.until, c.now, got, c.want)
		}
	}
}

func TestRemaining(t *testing.T) {
	r := ChildRules{LimitSeconds: 600, From: "08:00", Until: "20:00"}
	if got := Remaining(r, 1800, true, 0, at("12:00")); got != 0 {
		t.Errorf("locked: %d", got)
	}
	if got := Remaining(r, 0, false, 100, at("12:00")); got != 500 {
		t.Errorf("limit: %d", got)
	}
	if got := Remaining(r, 1800, false, 100, at("19:55")); got != 300 {
		t.Errorf("window limits: %d", got)
	}
	if got := Remaining(r, 0, false, 9999, at("12:00")); got != 0 {
		t.Errorf("overdrawn: %d", got)
	}
}
