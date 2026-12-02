package frontagent

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"syscall"
)

type processLock struct {
	Identity  string `json:"identity"`
	PID       int    `json:"pid"`
	StartedAt string `json:"started_at"`
	LogPath   string `json:"log_path,omitempty"`
}

func acquireProcessLock(root, identity, name, liveMessage string) (func(), processLock, error) {
	if err := validateIdentity(identity); err != nil {
		return nil, processLock{}, err
	}
	dir, err := processLockDir(root, name)
	if err != nil {
		return nil, processLock{}, err
	}
	stateDir, err := stateRoot(root)
	if err != nil {
		return nil, processLock{}, err
	}
	if err := ensurePrivateDir(stateDir); err != nil {
		return nil, processLock{}, err
	}
	if err := ensurePrivateDir(dir); err != nil {
		return nil, processLock{}, err
	}
	path := filepath.Join(dir, identity+".json")
	lock := processLock{Identity: identity, PID: os.Getpid(), StartedAt: nowText()}
	if name == string(waitReadyProcess) {
		lock.LogPath = waitReadyLogPath(root, identity)
	}
	file, err := openPrivateFile(path, os.O_CREATE|os.O_RDWR)
	if err != nil {
		return nil, processLock{}, err
	}
	if err := syscall.Flock(int(file.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		existing, _ := readProcessLockFile(file)
		_ = file.Close()
		if errors.Is(err, syscall.EWOULDBLOCK) || errors.Is(err, syscall.EAGAIN) {
			return nil, processLock{}, fmt.Errorf(liveMessage, identity, existing.PID)
		}
		return nil, processLock{}, err
	}
	if err := writeProcessLockFile(file, lock); err != nil {
		_ = syscall.Flock(int(file.Fd()), syscall.LOCK_UN)
		_ = file.Close()
		return nil, processLock{}, err
	}
	return func() {
		_ = syscall.Flock(int(file.Fd()), syscall.LOCK_UN)
		_ = file.Close()
	}, lock, nil
}

type liveProcessKind string

const (
	waitReadyProcess    liveProcessKind = "wait-ready"
	gatewayReadyProcess liveProcessKind = "gateway-ready"
)

func acquireLiveProcessLock(root, identity string, kind liveProcessKind, liveMessage string) (func(), processLock, error) {
	release, lock, err := acquireProcessLock(root, identity, string(kind), liveMessage)
	if err != nil {
		return nil, processLock{}, err
	}
	dir, err := processLockDir(root, string(kind))
	if err != nil {
		release()
		return nil, processLock{}, err
	}
	liveness, err := openPrivateFile(livenessPath(dir, identity), os.O_CREATE|os.O_RDWR)
	if err != nil {
		release()
		return nil, processLock{}, err
	}
	if err := syscall.Flock(int(liveness.Fd()), syscall.LOCK_EX); err != nil {
		_ = liveness.Close()
		release()
		return nil, processLock{}, err
	}
	return func() {
		_ = syscall.Flock(int(liveness.Fd()), syscall.LOCK_UN)
		_ = liveness.Close()
		release()
	}, lock, nil
}

func readProcessLock(path string) (processLock, error) {
	file, err := openPrivateFile(path, os.O_RDONLY)
	if err != nil {
		return processLock{}, err
	}
	defer file.Close()
	return readProcessLockFile(file)
}

func readProcessLockFile(file *os.File) (processLock, error) {
	if _, err := file.Seek(0, io.SeekStart); err != nil {
		return processLock{}, err
	}
	raw, err := io.ReadAll(file)
	if err != nil {
		return processLock{}, err
	}
	var lock processLock
	if err := json.Unmarshal(raw, &lock); err != nil {
		return processLock{}, err
	}
	return lock, nil
}

func writeProcessLockFile(file *os.File, lock processLock) error {
	raw, err := json.MarshalIndent(lock, "", "  ")
	if err != nil {
		return err
	}
	if err := file.Truncate(0); err != nil {
		return err
	}
	if _, err := file.Seek(0, io.SeekStart); err != nil {
		return err
	}
	if _, err := file.Write(append(raw, '\n')); err != nil {
		return err
	}
	return file.Sync()
}

func liveProcessLock(root, identity string, kind liveProcessKind) (processLock, bool, error) {
	if err := validateIdentity(identity); err != nil {
		return processLock{}, false, err
	}
	dir, err := processLockDir(root, string(kind))
	if err != nil {
		return processLock{}, false, err
	}
	alive, err := livenessHeld(livenessPath(dir, identity))
	if err != nil {
		return processLock{}, false, err
	}
	lock, err := readProcessLock(filepath.Join(dir, identity+".json"))
	switch {
	case err == nil:
		return lock, alive, nil
	case alive && !errors.Is(err, os.ErrNotExist):
		return processLock{}, false, err
	default:
		return processLock{}, false, nil
	}
}

func livenessHeld(path string) (bool, error) {
	file, err := openPrivateFile(path, os.O_RDONLY)
	if errors.Is(err, os.ErrNotExist) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	defer file.Close()
	err = syscall.Flock(int(file.Fd()), syscall.LOCK_SH|syscall.LOCK_NB)
	if errors.Is(err, syscall.EWOULDBLOCK) || errors.Is(err, syscall.EAGAIN) {
		return true, nil
	}
	if err != nil {
		return false, err
	}
	return false, syscall.Flock(int(file.Fd()), syscall.LOCK_UN)
}

func livenessPath(dir, identity string) string {
	return filepath.Join(dir, identity+".live")
}

func processLockDir(root, name string) (string, error) {
	dir, err := stateRoot(root)
	if err != nil {
		return "", err
	}
	return filepath.Join(dir, name), nil
}

func processAlive(pid int) bool {
	if pid <= 0 {
		return false
	}
	err := syscall.Kill(pid, 0)
	if err == nil {
		return true
	}
	return errors.Is(err, syscall.EPERM)
}

func frontAgentStateDir(root string) string {
	dir, err := stateRoot(root)
	if err != nil {
		return ".front-agent"
	}
	return dir
}

func waitReadyLogPath(root, identity string) string {
	return filepath.Join(frontAgentStateDir(root), identity+".wait-ready.log")
}
