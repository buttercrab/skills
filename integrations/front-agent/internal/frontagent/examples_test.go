package frontagent

import (
	"encoding/hex"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"
)

var (
	examplePID           = regexp.MustCompile(`PID: \d+`)
	exampleIdentityLine  = regexp.MustCompile(`(?m)^\S+ identity: (\S+)$`)
	exampleIdentityFlag  = regexp.MustCompile(`--identity (\S+)`)
	exampleTranscript    = regexp.MustCompile("(?s)```text transcript\n(.*?)\n```")
	serverIdentityFn     = regexp.MustCompile(`(?s)pub fn identity\(\).*?\n}`)
	serverIdentityFormat = regexp.MustCompile(`format!\("\{adjective\}-\{noun\}-\{\}", hex::encode\(&raw\[(\d+)\.\.\]\)\)`)
	serverIdentityRaw    = regexp.MustCompile(`let mut raw = \[0_u8; (\d+)\];`)
	serverWord           = regexp.MustCompile(`"([a-z]+)"`)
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
	isServerIdentity := serverIdentityShape(t)
	for _, identity := range docIdentities {
		if !isServerIdentity(identity) {
			t.Fatalf("examples.md shows identity %s, which the Agent Mail server cannot generate", identity)
		}
	}
	for _, match := range exampleIdentityFlag.FindAllStringSubmatch(doc, -1) {
		if !slices.Contains(docIdentities, match[1]) {
			t.Fatalf("examples.md uses identity %s, but its transcripts print %v", match[1], docIdentities)
		}
	}
}

func serverIdentityShape(t *testing.T) func(string) bool {
	t.Helper()
	source, err := os.ReadFile(filepath.Join("..", "..", "..", "agent-mail", "rust", "agent-mail-server", "src", "id.rs"))
	if err != nil {
		t.Fatal(err)
	}
	body := serverIdentityFn.FindString(string(source))
	format := serverIdentityFormat.FindStringSubmatch(body)
	rawLen := serverIdentityRaw.FindStringSubmatch(body)
	_, adjectives, _ := strings.Cut(body, "const ADJECTIVES")
	adjectives, nouns, _ := strings.Cut(adjectives, "const NOUNS")
	nouns, _, _ = strings.Cut(nouns, ";")
	if format == nil || rawLen == nil || nouns == "" {
		t.Fatalf("id.rs identity() no longer has the shape this test reads:\n%s", body)
	}
	words := func(list string) []string {
		var out []string
		for _, match := range serverWord.FindAllStringSubmatch(list, -1) {
			out = append(out, match[1])
		}
		return out
	}
	adjectiveWords, nounWords := words(adjectives), words(nouns)
	start, _ := strconv.Atoi(format[1])
	size, _ := strconv.Atoi(rawLen[1])
	return func(identity string) bool {
		parts := strings.Split(identity, "-")
		if len(parts) != 3 || len(parts[2]) != 2*(size-start) || strings.ToLower(parts[2]) != parts[2] {
			return false
		}
		_, err := hex.DecodeString(parts[2])
		return err == nil && slices.Contains(adjectiveWords, parts[0]) && slices.Contains(nounWords, parts[1])
	}
}
