package agent

import (
	"bytes"
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"os"
	"path/filepath"
	"time"

	"github.com/Woitzi/hearthguard/internal/i18n"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Control path: main app ──ssh──► "hearthguard-agent ssh" (forced command,
// runs as root) ──Unix socket──► running agent. The socket belongs to root and
// only root can read and write it – the managed account cannot get to it.

const (
	maxRequest  = 64 << 10 // a command is never larger than this
	connTimeout = 10 * time.Second
)

// SocketPath: as root /run/hearthguard/agent.sock (systemd creates the folder,
// RuntimeDirectory 0700); without root (dry run) in the user's runtime folder.
func SocketPath() string {
	if os.Geteuid() == 0 {
		return "/run/hearthguard/agent.sock"
	}
	return filepath.Join(cmp.Or(os.Getenv("XDG_RUNTIME_DIR"), os.TempDir()), "hearthguard", "agent.sock")
}

// Listen opens the control socket (accessible only to root).
func Listen(path string) (net.Listener, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
		return nil, err
	}
	if err := os.Remove(path); err != nil && !errors.Is(err, os.ErrNotExist) {
		return nil, err // old socket from the last run
	}
	ln, err := net.Listen("unix", path)
	if err != nil {
		return nil, err
	}
	if err := os.Chmod(path, 0o600); err != nil {
		ln.Close()
		return nil, err
	}
	return ln, nil
}

// Serve answers commands until ctx ends.
func (a *Agent) Serve(ctx context.Context, ln net.Listener) {
	go func() { <-ctx.Done(); ln.Close() }()
	for {
		conn, err := ln.Accept()
		if err != nil {
			if ctx.Err() == nil {
				log.Printf("Control socket: %v", err)
			}
			return
		}
		go a.serveConn(ctx, conn)
	}
}

func (a *Agent) serveConn(ctx context.Context, conn net.Conn) {
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(connTimeout))
	var req protocol.Request
	// Ignore unknown fields: a newer main app may send more than this agent knows.
	dec := json.NewDecoder(io.LimitReader(conn, maxRequest))
	if err := dec.Decode(&req); err != nil {
		json.NewEncoder(conn).Encode(protocol.Status{Error: i18n.T("invalid command: ") + err.Error()})
		return
	}
	if req.Wait > 0 {
		a.waitFor(ctx, req.Rev, req.Wait)
		conn.SetDeadline(time.Now().Add(connTimeout))
	}
	json.NewEncoder(conn).Encode(a.Handle(req))
}

// Forward is "hearthguard-agent ssh": reads a command (JSON) from in, passes it to the
// running agent and prints the answer. Empty input = only query the state.
func Forward(in io.Reader, out io.Writer, socket string) error {
	body, err := io.ReadAll(io.LimitReader(in, maxRequest+1))
	if err != nil {
		return err
	}
	if len(body) > maxRequest {
		return errors.New(i18n.T("command too large"))
	}
	if len(bytes.TrimSpace(body)) == 0 {
		body = []byte("{}")
	}
	conn, err := net.DialTimeout("unix", socket, connTimeout)
	if err != nil {
		return fmt.Errorf(i18n.T("agent not running? %w"), err)
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(connTimeout + protocol.MaxWait*time.Second))
	if _, err := conn.Write(body); err != nil {
		return err
	}
	if uc, ok := conn.(*net.UnixConn); ok {
		uc.CloseWrite() // signal the end of the command
	}
	_, err = io.Copy(out, io.LimitReader(conn, maxRequest))
	return err
}
