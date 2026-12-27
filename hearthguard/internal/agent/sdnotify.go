package agent

import (
	"net"
	"os"
)

// Watchdog tells systemd "still alive" (WatchdogSec in the service file). If the message
// stops coming – for example because the agent hangs – systemd restarts it.
func Watchdog() {
	addr := os.Getenv("NOTIFY_SOCKET")
	if addr == "" {
		return
	}
	if addr[0] == '@' {
		addr = "\x00" + addr[1:] // abstract socket
	}
	c, err := net.DialUnix("unixgram", nil, &net.UnixAddr{Name: addr, Net: "unixgram"})
	if err != nil {
		return
	}
	defer c.Close()
	c.Write([]byte("WATCHDOG=1"))
}
