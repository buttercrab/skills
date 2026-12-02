package frontagent

import (
	"os"
	"path/filepath"
	"syscall"
)

func withLedgerLock(root, identity string, update func() error) error {
	if err := validateIdentity(identity); err != nil {
		return err
	}
	stateDir, err := stateRoot(root)
	if err != nil {
		return err
	}
	if err := ensurePrivateDir(stateDir); err != nil {
		return err
	}
	dir := filepath.Join(stateDir, "ledger-locks")
	if err := ensurePrivateDir(dir); err != nil {
		return err
	}
	file, err := openPrivateFile(filepath.Join(dir, identity+".lock"), os.O_CREATE|os.O_RDWR)
	if err != nil {
		return err
	}
	defer file.Close()
	if err := syscall.Flock(int(file.Fd()), syscall.LOCK_EX); err != nil {
		return err
	}
	return update()
}
