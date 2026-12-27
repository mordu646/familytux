package protocol

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/rand"
	"encoding/json"
	"errors"
	"time"

	"github.com/Woitzi/hearthguard/internal/i18n"
)

// Sync between a child's PCs (without the main PC): every agent sends its own counters
// to the others over UDP. The message is encrypted and signed (AES-256-GCM) with a key
// per child that only the main app and the agents know (stored root-only). Repeated or
// old messages do no harm: the highest total per device and day counts.

// PeerPort: UDP port for syncing (above 1024 – open in the home network on
// Fedora/Bazzite anyway; setup also opens it explicitly).
const PeerPort = 47474

// MaxPeerPacket: a report is never larger than this.
const MaxPeerPacket = 2048

// PeerReport: a device's own totals (day → seconds).
type PeerReport struct {
	DeviceID string         `json:"device_id"`
	Totals   map[string]int `json:"totals"`
	Sent     time.Time      `json:"sent"`
}

// SealReport encrypts and signs a report (AES-256-GCM with the child's key): strangers
// – even on someone else's Wi-Fi – see neither device ID nor times, and forgeries are
// detected. Layout: nonce, then encrypted JSON including the authentication tag.
func SealReport(key []byte, r PeerReport) ([]byte, error) {
	aead, err := newAEAD(key)
	if err != nil {
		return nil, err
	}
	body, err := json.Marshal(r)
	if err != nil {
		return nil, err
	}
	nonce := make([]byte, aead.NonceSize())
	if _, err := rand.Read(nonce); err != nil {
		return nil, err
	}
	pkt := aead.Seal(nonce, nonce, body, nil)
	if len(pkt) > MaxPeerPacket {
		return nil, errors.New(i18n.T("report too large"))
	}
	return pkt, nil
}

// OpenReport verifies and decrypts before anything is read.
func OpenReport(key, pkt []byte) (PeerReport, error) {
	var r PeerReport
	aead, err := newAEAD(key)
	if err != nil {
		return r, err
	}
	if len(pkt) <= aead.NonceSize()+aead.Overhead() || len(pkt) > MaxPeerPacket {
		return r, errors.New(i18n.T("invalid report"))
	}
	body, err := aead.Open(nil, pkt[:aead.NonceSize()], pkt[aead.NonceSize():], nil)
	if err != nil {
		return r, errors.New(i18n.T("report not from this child or modified"))
	}
	err = json.Unmarshal(body, &r)
	return r, err
}

func newAEAD(key []byte) (cipher.AEAD, error) {
	if len(key) != 32 {
		return nil, errors.New(i18n.T("not a valid key"))
	}
	b, err := aes.NewCipher(key)
	if err != nil {
		return nil, err
	}
	return cipher.NewGCM(b)
}
