package frontagent

import (
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"
)

var (
	examplePID          = regexp.MustCompile(`PID: \d+`)
	exampleIdentityLine = regexp.MustCompile(`(?m)^\S+ identity: (\S+)$`)
	exampleIdentityFlag = regexp.MustCompile(`--identity (\S+)`)
	exampleTranscript   = regexp.MustCompile("(?s)```text transcript\n(.*?)\n```")
)

func TestStartupExamplesAreCLIOutput(t *testing.T) {
	t.Setenv("FRONT_AGENT_CMD", `"$FRONT_AGENT"`)
	root, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Join("..", "..", "references", "examples.md"))
	if err != nil {
		t.Fatal(err)
	}
	doc := string(raw)
	transcripts := exampleTranscript.FindAllStringSubmatch(doc, -1)
	if len(transcripts) == 0 {
		t.Fatal("examples.md has no text transcript block")
	}
	toCLI := []string{`"/repo"`, strconv.Quote(root)}
	toDoc := []string{root, "/repo"}
	var docIdentities []string
	for _, transcript := range transcripts {
		command, want, _ := strings.Cut(transcript[1], "\n")
		args := strings.Fields(strings.NewReplacer(toCLI...).Replace(command))
		for i, arg := range args {
			if unquoted, err := strconv.Unquote(arg); err == nil {
				args[i] = unquoted
			}
		}
		if len(args) == 0 || args[0] != "$FRONT_AGENT" {
			t.Fatalf("transcript does not start with a \"$FRONT_AGENT\" command: %s", command)
		}
		out := strings.TrimSuffix(runCLI(t, args[1:], ""), "\n")
		printed := exampleIdentityLine.FindAllStringSubmatch(out, -1)
		documented := exampleIdentityLine.FindAllStringSubmatch(want, -1)
		if len(printed) != len(documented) {
			t.Fatalf("transcript %q documents %d identity lines, but the CLI prints %d:\n%s", command, len(documented), len(printed), out)
		}
		for i := range printed {
			toCLI = append(toCLI, documented[i][1], printed[i][1])
			toDoc = append(toDoc, printed[i][1], documented[i][1])
			docIdentities = append(docIdentities, documented[i][1])
		}
		got := strings.NewReplacer(toDoc...).Replace(out)
		if examplePID.ReplaceAllString(got, "PID: N") != examplePID.ReplaceAllString(want, "PID: N") {
			t.Fatalf("transcript %q is not what the CLI prints.\ndoc:\n%s\n\nCLI:\n%s", command, want, got)
		}
	}
	for _, identity := range docIdentities {
		if err := validateIdentity(identity); err != nil {
			t.Fatalf("examples.md shows identity %s: %v", identity, err)
		}
	}
	for _, match := range exampleIdentityFlag.FindAllStringSubmatch(doc, -1) {
		if !slices.Contains(docIdentities, match[1]) {
			t.Fatalf("examples.md uses identity %s, but its transcripts print %v", match[1], docIdentities)
		}
	}
}
