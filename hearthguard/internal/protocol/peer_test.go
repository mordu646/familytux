package protocol

import (
	"bytes"
	"testing"
)

func TestSealOpenReport(t *testing.T) {
	key := bytes.Repeat([]byte{1}, 32)
	pkt, err := SealReport(key, PeerReport{DeviceID: "a", Totals: map[string]int{"2026-03-10": 60}})
	if err != nil {
		t.Fatal(err)
	}
	if r, err := OpenReport(key, pkt); err != nil || r.DeviceID != "a" || r.Totals["2026-03-10"] != 60 {
		t.Fatalf("%+v %v", r, err)
	}
	if _, err := OpenReport(bytes.Repeat([]byte{2}, 32), pkt); err == nil {
		t.Fatal("wrong key accepted")
	}
	bad := bytes.Clone(pkt)
	bad[len(bad)-3] ^= 1
	if _, err := OpenReport(key, bad); err == nil {
		t.Fatal("modified report accepted")
	}
	if _, err := OpenReport(nil, pkt); err == nil {
		t.Fatal("accepted without a key")
	}
}
