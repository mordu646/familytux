package protocol

import (
	"encoding/json"
	"errors"
	"fmt"

	"github.com/Woitzi/hearthguard/internal/i18n"
)

// DecodeStatus reads the agent's answer (including its error message).
func DecodeStatus(b []byte) (Status, error) {
	var st Status
	if err := json.Unmarshal(b, &st); err != nil {
		return st, fmt.Errorf(i18n.T("cannot read the agent's answer: %w"), err)
	}
	if st.Error != "" {
		return st, errors.New(st.Error)
	}
	return st, nil
}
