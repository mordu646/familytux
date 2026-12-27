package agent

import (
	"testing"

	"github.com/Woitzi/hearthguard/internal/i18n"
)

// The tests compare English texts, whatever the language of this PC.
func TestMain(m *testing.M) {
	i18n.Use("en")
	m.Run()
}
