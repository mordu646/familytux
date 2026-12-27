// Package i18n translates the texts shown to people. English texts are the keys, de.go
// holds the German ones. Log messages and comments stay English.
package i18n

import (
	"cmp"
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"strings"

	"github.com/Woitzi/hearthguard/internal/fsutil"
)

// Auto: language follows the system.
const Auto = "auto"

// Languages that can be chosen.
var Languages = []string{Auto, "de", "en"}

// Set before main, so that texts in package variables are translated as well.
var lang = detect(os.Getenv, settingPath(), "/etc/locale.conf")

// T returns the text in the current language (English if there is no translation).
func T(en string) string {
	if lang == "de" {
		if t, ok := de[en]; ok {
			return t
		}
	}
	return en
}

// Lang: current language, "de" or "en".
func Lang() string { return lang }

// Use switches the language for this run (tests).
func Use(l string) { lang = l }

// Setting: the saved choice ("auto", "de" or "en").
func Setting() string { return readSetting(settingPath()) }

// SaveSetting saves the choice for the parent programs; it applies from the next start.
func SaveSetting(l string) error {
	path := settingPath()
	if path == "" {
		return errors.New("no config folder")
	}
	if l == Auto {
		if err := os.Remove(path); err != nil && !errors.Is(err, fs.ErrNotExist) {
			return err
		}
		return nil
	}
	return fsutil.WriteFile(path, []byte(l+"\n"), 0o600)
}

func settingPath() string {
	dir, err := os.UserConfigDir()
	if err != nil {
		return ""
	}
	return filepath.Join(dir, "hearthguard", "language")
}

func readSetting(path string) string {
	b, _ := os.ReadFile(path)
	if l := strings.TrimSpace(string(b)); l == "de" || l == "en" {
		return l
	}
	return Auto
}

// detect: HEARTHGUARD_LANG, then the saved choice, then the system language. Services and
// SSH commands may run without LANG, so /etc/locale.conf is the last resort.
func detect(getenv func(string) string, setting, localeConf string) string {
	candidates := []string{getenv("HEARTHGUARD_LANG")}
	if l := readSetting(setting); l != Auto {
		candidates = append(candidates, l)
	}
	// as in gettext: LANGUAGE ("de:en_US", set by KDE) wins unless the locale is C
	locale := cmp.Or(getenv("LC_ALL"), getenv("LC_MESSAGES"), getenv("LANG"))
	if first, _, _ := strings.Cut(getenv("LANGUAGE"), ":"); locale != "" && locale != "POSIX" && locale != "C" && !strings.HasPrefix(locale, "C.") {
		candidates = append(candidates, first)
	}
	candidates = append(candidates, locale)
	if b, err := os.ReadFile(localeConf); err == nil {
		for line := range strings.Lines(string(b)) {
			if v, ok := strings.CutPrefix(strings.TrimSpace(line), "LANG="); ok {
				candidates = append(candidates, strings.Trim(v, `"'`))
			}
		}
	}
	for _, c := range candidates {
		if c != "" && c != Auto {
			if strings.HasPrefix(strings.ToLower(c), "de") {
				return "de"
			}
			return "en"
		}
	}
	return "en"
}
