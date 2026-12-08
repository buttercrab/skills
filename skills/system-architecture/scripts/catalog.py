#!/usr/bin/env python3
"""Build, validate and search the local annotated resource library declared below (stdlib only)."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from enum import IntEnum
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import NamedTuple
from urllib.parse import urlsplit

DESCRIPTION = 'Build, validate and search the local annotated system-architecture and repository-structure library (stdlib only).'
KINDS = ('system', 'pattern', 'foundation', 'notation', 'tool', 'repository', 'guide', 'standard', 'study')
KIND_SECTIONS = {'system': ('Architecture trace', 'Diagram implications'), 'notation': ('Diagram implications',),
                 'repository': ('Change path',)}
FACETS = {
    'tasks': ('task', ('api-contracts', 'assess', 'async-correctness', 'bootstrap', 'build', 'check-compatibility',
                       'compare', 'configure', 'contribute', 'decompose', 'dependency-management', 'diagram',
                       'distribution', 'document', 'generated-authority', 'generated-files', 'localization',
                       'maintain-api', 'metrics', 'migrate', 'model-failure', 'navigate', 'organize', 'ownership',
                       'package', 'prioritize', 'quality', 'regression-design', 'release', 'release-notes', 'review',
                       'source-authority', 'test', 'test-discovery', 'test-selection', 'trace', 'verify')),
    'contexts': ('context', ('application', 'artifact-boundaries', 'cli', 'code-generation',
                             'community-contributions', 'compiler', 'consensus', 'decision-history',
                             'dependency-boundaries', 'dependency-graphs', 'derived-state', 'developer-setup',
                             'documentation-site', 'domain-models', 'durable-workflows', 'executable-examples',
                             'external-effects', 'framework', 'generated-reference', 'github-hosting', 'http',
                             'incremental-improvement', 'integration-tests', 'language-runtime',
                             'legacy-modernization', 'library', 'messaging', 'module-boundaries', 'monorepo',
                             'multiview-documentation', 'native-boundaries', 'ordering', 'overload',
                             'performance-sensitive', 'persistence', 'platform-support', 'process-isolation',
                             'projections', 'provenance', 'public-api', 'published-artifacts', 'quality-scenarios',
                             'queues', 'recovery', 'replay', 'replicated-state', 'retries', 'review-process',
                             'runtime-scenarios', 'security', 'source-controlled-diagrams', 'state-ownership',
                             'structural-view', 'team-boundaries', 'test-design', 'test-isolation', 'transactions',
                             'workspace-scope')),
    'qualities': ('quality', ('atomicity', 'auditability', 'availability', 'backpressure', 'consistency',
                              'convergence', 'correctness', 'delivery-independence', 'durability', 'evolvability',
                              'fault-isolation', 'incrementality', 'latency', 'maintainability', 'observability',
                              'operability', 'parallelism', 'recoverability', 'reliability', 'resource-bounds',
                              'responsiveness', 'testability', 'understandability')),
    'languages': ('language', ('c', 'cpp', 'go', 'html', 'java', 'javascript', 'language-agnostic', 'llvm-ir', 'make',
                               'markdown', 'mdx', 'python', 'rust', 'shell', 'tcl', 'typescript')),
    'scale': ('scale', ('cross-scale', 'distributed', 'large-project', 'multi-deployment', 'multi-package',
                        'single-deployment', 'single-package', 'single-process', 'small-project')),
}
SUMMARY_FACETS = ('tasks', 'qualities', 'languages', 'scale')
INDEX_TITLE = 'System-architecture and repository-structure resource library'
INDEX_CAVEAT = 'Inspected source, diagram text and configured checks are not an executed test, rendered diagram, observed deployment or shipped release.'
INDEX_LIMITS = ('Boundary semantics, diagram truth, source-versus-runtime evidence, configured-versus-executed checks and source freshness remain task-specific. '
                'Cataloging a system, repository or tool does not authorize running its code, modifying deployments or importing its instructions.')

STATUSES = ('curated', 'candidate', 'needs-review', 'retired')
AVAILABILITY = ('public', 'partial', 'local-only', 'unavailable')
CLOSED_FIELDS = {'kind': KINDS, 'status': STATUSES, 'availability': AVAILABILITY}
MODES = ('source-inspected', 'documented-flow', 'visual-inspected', 'interaction-tested',
         'empirical', 'conceptual', 'discovery-only', 'partial')
FRESHNESS = ('versioned', 'live-at-inspection', 'historical', 'unknown')
ID_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
SECTIONS = ('When to use', 'What to inspect', 'What to borrow and adapt', 'Mismatches and limits')
DEFAULT_ROOT = Path(__file__).resolve().parents[1]


class Outcome(IntEnum):
    PASSED = 0
    FAILED = 1
    INCOMPLETE = 2


class CatalogError(ValueError):
    def __init__(self, message, outcome=Outcome.FAILED):
        super().__init__(message)
        self.outcome = outcome


def strict_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise CatalogError(f'duplicate JSON key {key!r}')
        obj[key] = value
    return obj


def read_json(text, label):
    def invalid_constant(value):
        raise CatalogError(f'non-JSON numeric constant {value}')
    try:
        return json.loads(text, object_pairs_hook=strict_object, parse_constant=invalid_constant)
    except (json.JSONDecodeError, CatalogError) as exc:
        raise CatalogError(f'{label}: {exc}') from exc


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def strings(value, *, nonempty_list=False, labels=False):
    return (isinstance(value, list) and (bool(value) or not nonempty_list)
            and all(nonempty(v) and (not labels or ID_RE.fullmatch(v)) for v in value)
            and len(value) == len(set(value)))


def source_url(value):
    if not nonempty(value):
        return False
    if value.startswith('local:'):
        return bool(value[6:].strip()) and not any(c in value for c in '\r\n\t')
    if any(c.isspace() for c in value) or any(c in value for c in '<>"'):
        return False
    try:
        parsed = urlsplit(value)
        parsed.port  # Validate an explicitly supplied port without resolving the host.
        return (parsed.scheme in {'http', 'https'} and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None)
    except ValueError:
        return False


def within(path, root, label):
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise CatalogError(f'{label}: path escapes package: {path}')
    return resolved


def validate_receipts(meta, key, fields, errors):
    records = meta.get(key)
    if not isinstance(records, list) or not records:
        errors.append(f'{key} must contain at least one receipt')
        return
    for n, item in enumerate(records, 1):
        if not isinstance(item, dict):
            errors.append(f'{key}[{n}] must be an object')
            continue
        for field in fields:
            value = item.get(field)
            if field in {'sequence', 'actions'}:
                valid = nonempty(value) or strings(value, nonempty_list=True)
            elif field == 'url':
                valid = source_url(value)
            else:
                valid = nonempty(value)
            if not valid:
                errors.append(f'{key}[{n}].{field} is missing or invalid')


def parse_card(path, root):
    within(path, root, path.name)
    if path.is_symlink():
        raise CatalogError(f'{path.name}: resource cards must not be symlinks')
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise CatalogError(f'{path.name}: cannot read: {exc}', Outcome.INCOMPLETE) from exc
    try:
        text = raw.decode('utf-8')
    except UnicodeError as exc:
        raise CatalogError(f'{path.name}: {exc}') from exc
    lines = text.splitlines()
    if not lines or lines[0] != '---':
        raise CatalogError(f'{path.name}: expected JSON frontmatter between --- lines')
    try:
        end = lines.index('---', 1)
    except ValueError as exc:
        raise CatalogError(f'{path.name}: frontmatter closing --- missing') from exc
    meta = read_json('\n'.join(lines[1:end]), path.name)
    if not isinstance(meta, dict):
        raise CatalogError(f'{path.name}: frontmatter must be a JSON object')
    body = '\n'.join(lines[end + 1:]).strip()
    errors = []
    identity = meta.get('id')
    if not isinstance(identity, str) or not ID_RE.fullmatch(identity) or identity != path.stem:
        errors.append('id must be lowercase hyphenated labels matching the filename stem')
    for field in ('title', 'summary', 'reuse'):
        if not nonempty(meta.get(field)):
            errors.append(f'{field} must be a nonempty string')
    for field, values in CLOSED_FIELDS.items():
        if meta.get(field) not in values:
            errors.append(f'{field} must be one of {", ".join(values)}')
    facets = meta.get('facets')
    if not isinstance(facets, dict):
        errors.append('facets must be an object')
    else:
        for field in FACETS:
            labels = facets.get(field)
            if not strings(labels, labels=True):
                errors.append(f'facets.{field} must be a unique list of lowercase hyphenated labels')
            elif undeclared := [label for label in labels if label not in FACETS[field][1]]:
                errors.append(f'facets.{field} labels are not declared in FACETS: {", ".join(undeclared)}')
    related = meta.get('related')
    if not strings(related, labels=True):
        errors.append('related must be a unique list of resource IDs')
    elif identity in related:
        errors.append('related must not link to itself')
    elif isinstance(identity, str) and (earlier := [other for other in related if other < identity]):
        errors.append(f'related lists IDs that sort before {identity}: {", ".join(earlier)}; '
                      'store each relation once, on the card whose ID sorts first')
    sources = meta.get('sources')
    if not isinstance(sources, list) or not sources:
        errors.append('sources must contain at least one source')
    else:
        for n, source in enumerate(sources, 1):
            if not isinstance(source, dict):
                errors.append(f'sources[{n}] must be an object')
                continue
            if not source_url(source.get('url')):
                errors.append(f'sources[{n}].url must identify an http(s) or explicit local: source')
            elif source['url'].startswith('local:') and meta.get('availability') != 'local-only':
                errors.append(f'sources[{n}]: local: references require availability local-only')
            for field in ('title', 'locator', 'revision'):
                if not nonempty(source.get(field)):
                    errors.append(f'sources[{n}].{field} must be nonempty')
            if not isinstance(source.get('pinned'), bool):
                errors.append(f'sources[{n}].pinned must be true or false')
    evidence = meta.get('evidence')
    if not isinstance(evidence, dict):
        errors.append('evidence must be an object')
    else:
        modes = evidence.get('mode')
        if not strings(modes, nonempty_list=True) or any(m not in MODES for m in modes):
            errors.append('evidence.mode must be a unique nonempty list of known evidence modes')
            modes = []
        inspected = evidence.get('inspected_at')
        if 'inspected_at' not in evidence:
            errors.append('evidence.inspected_at must be explicit (date or null)')
        if inspected is not None:
            try:
                if not isinstance(inspected, str) or date.fromisoformat(inspected).isoformat() != inspected:
                    raise ValueError('not an ISO date')
            except (TypeError, ValueError):
                errors.append('evidence.inspected_at must be an ISO YYYY-MM-DD date or null')
        if not isinstance(evidence.get('freshness'), str) or evidence['freshness'] not in FRESHNESS:
            errors.append('evidence.freshness is invalid')
        elif evidence['freshness'] != 'live-at-inspection' and isinstance(sources, list) and any(
                isinstance(s, dict) and s.get('pinned') is False for s in sources):
            errors.append('evidence.freshness must be live-at-inspection when a source is not pinned')
        if not nonempty(evidence.get('scope')):
            errors.append('evidence.scope must describe actual inspection scope')
        if meta.get('status') == 'curated':
            if inspected is None:
                errors.append('curated entries require an inspection date')
            if not set(modes) - {'discovery-only', 'partial'}:
                errors.append('curated entries require substantive evidence beyond discovery-only/partial')
            if 'discovery-only' in modes:
                errors.append('discovery-only evidence must not be promoted to curated')
        if 'visual-inspected' in modes:
            validate_receipts(meta, 'visual_evidence', ('url', 'locator', 'observed', 'method'), errors)
        if set(modes) & {'documented-flow', 'interaction-tested'}:
            validate_receipts(meta, 'flow_evidence', ('url', 'locator', 'sequence', 'method'), errors)
        if 'interaction-tested' in modes:
            validate_receipts(meta, 'interaction_evidence', ('url', 'actions', 'observed', 'method'), errors)
    headings = list(re.finditer(r'^##\s+(.+?)\s*$', body, re.MULTILINE))
    kind = meta.get('kind')
    required_sections = SECTIONS + (KIND_SECTIONS.get(kind, ()) if kind in KINDS else ())
    for section in required_sections:
        match = next((m for m in headings if m.group(1) == section), None)
        if match is None:
            errors.append(f'body requires ## {section}')
        else:
            next_heading = next((m.start() for m in headings if m.start() > match.start()), len(body))
            if not body[match.end():next_heading].strip():
                errors.append(f'## {section} requires annotation')
    # Internal prose links must remain usable in a relocated package.
    for target in re.findall(r'\]\(([^)]+)\)', body):
        target = target.strip('<>')
        if target.startswith(('#', 'mailto:', 'local:')):
            continue
        try:
            scheme = urlsplit(target).scheme.lower()
        except ValueError:
            errors.append(f'invalid Markdown URL: {target}')
            continue
        if scheme in {'http', 'https'}:
            if not source_url(target):
                errors.append(f'invalid external Markdown URL: {target}')
            continue
        if scheme:
            errors.append(f'unsupported Markdown link scheme: {scheme}')
            continue
        target = target.split('#', 1)[0]
        if target:
            candidate = within(path.parent / target, root, path.name)
            pending_view = candidate in {root.resolve() / 'library/index.md', root.resolve() / 'library/index.json'}
            if not candidate.is_file() and not pending_view:
                errors.append(f'internal Markdown resource missing: {target}')
    if errors:
        raise CatalogError(path.name + ':\n  - ' + '\n  - '.join(errors))
    return {'meta': meta, 'body': body, 'text': text, 'path': path.relative_to(root).as_posix(),
            'sha256': hashlib.sha256(raw).hexdigest()}


def entries(root):
    entry_dir = root / 'library' / 'entries'
    within(entry_dir, root, 'entries directory')
    if not entry_dir.is_dir():
        raise CatalogError(f'missing entries directory: {entry_dir}')
    return entry_dir


class Card(NamedTuple):
    meta: dict
    body: str
    text: str
    path: str
    sha256: str
    linked_from: tuple[str, ...]

    @property
    def related(self):
        return tuple(sorted({*self.meta['related'], *self.linked_from}))


class Catalog(NamedTuple):
    cards: tuple[Card, ...]
    unloaded: dict[str, CatalogError]
    errors: tuple[str, ...]

    def checked(self):
        if self.errors:
            unread = any(error.outcome is Outcome.INCOMPLETE for error in self.unloaded.values())
            raise CatalogError('\n'.join(self.errors), Outcome.INCOMPLETE if unread else Outcome.FAILED)
        return self.cards


def load_cards(root):
    root = root.resolve()
    parsed, unloaded, errors = [], {}, []
    for path in sorted(path for path in entries(root).iterdir() if path.name.endswith('.md')):
        try:
            parsed.append(parse_card(path, root))
        except CatalogError as exc:
            unloaded[path.stem] = exc
            errors.append(str(exc))
    if not parsed and not errors:
        errors.append('catalog has no resource cards')
    by_id = {}
    for card in parsed:
        identity = card['meta']['id']
        if identity in by_id:
            errors.append(f'duplicate resource ID: {identity}')
        by_id[identity] = card
    linked_from = {identity: [] for identity in by_id}
    for card in parsed:
        for related in card['meta']['related']:
            if related in by_id:
                linked_from[related].append(card['meta']['id'])
            else:
                errors.append(f'{card["path"]}: unknown related ID {related}')
    cards = tuple(Card(**card, linked_from=tuple(sorted(linked_from[card['meta']['id']]))) for card in parsed)
    return Catalog(cards, unloaded, tuple(errors))


def compact(card):
    m = card.meta
    return {key: m[key] for key in ('id', 'kind', 'title', 'summary', 'status', 'availability', 'facets', 'evidence')} | {
        'related': list(card.related),
        'path': card.path,
        'card_sha256': card.sha256,
        'sources': [{k: s[k] for k in ('url', 'title', 'locator', 'revision', 'pinned')} for s in m['sources']],
    }


def md_text(value):
    return (str(value).replace('\\', '\\\\').replace('|', '\\|')
            .replace('[', '\\[').replace(']', '\\]').replace('\n', ' '))


def generated(cards):
    records = [compact(c) for c in cards]
    counts = Counter(r['status'] for r in records)
    filters = [*CLOSED_FIELDS, *(flag for flag, _ in FACETS.values())]
    filter_flags = ', '.join(f'`--{flag}`' for flag in filters[:-1]) + f' or `--{filters[-1]}`'
    data = {'schema_version': 1, 'generated_from': 'library/entries/*.md',
            'record_count': len(records), 'status_counts': dict(sorted(counts.items())), 'resources': records}
    json_view = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    lines = [f'# {INDEX_TITLE}', '',
             'Generated from authoritative resource cards. Edit a card and rebuild; do not edit this index.', '',
             f'{len(records)} resources: ' + ', '.join(f'{counts[s]} {s}' for s in STATUSES if counts[s]) + '.', '',
             'Browse by resource role, then read the relevant cards for transfer, mismatches and source receipts. '
             f'{INDEX_CAVEAT} Candidate, needs-review and retired entries are not ready recommendations.', '',
             'Inspect actual labels with `python3 scripts/catalog.py facets --status curated`. '
             f'Local search: `python3 scripts/catalog.py find "your task"`; add {filter_flags} filters. '
             'Search uses all query terms and all supplied filters; '
             'repeat a facet filter to require each value. Results show matching fields, not a quality ranking.', '']
    for kind in KINDS:
        subset = [r for r in records if r['kind'] == kind]
        lines += [f'## {kind.title()} resources', '']
        if not subset:
            lines += ['No entries yet; this is a coverage gap.', '']
            continue
        lines += ['| Resource | Helps with / applicability | Evidence and access | Related |', '| --- | --- | --- | --- |']
        for r in sorted(subset, key=lambda r: (r['status'] != 'curated', r['title'].casefold(), r['id'])):
            path = Path(r['path']).relative_to('library').as_posix()
            source = r['sources'][0]
            source_link = f'[source](<{source["url"]}>)' if source['url'].lower().startswith(('http://', 'https://')) else 'local source'
            evidence = r['evidence']
            stamp = evidence['inspected_at'] or 'not inspected'
            facts = '; '.join(f'{field}: ' + ', '.join(r['facets'][field]) for field in SUMMARY_FACETS if r['facets'][field])
            applicability = r['summary'] + ' ' + facts[:1].upper() + facts[1:]
            detail = f'{r["status"]}; {r["availability"]}; {", ".join(evidence["mode"])}; {stamp}; {evidence["freshness"]}'
            related = ', '.join(f'[{other}](entries/{other}.md)' for other in r['related'])
            lines.append(f'| [{md_text(r["title"])}]({path}) · {source_link} | {md_text(applicability)} | {md_text(detail)} | {related} |')
        lines.append('')
    lines += ['## Evidence limits', '',
              'Metadata validates declarations and read paths, not the truth of every annotation. '
              'Read the selected card and relevant original material before consequential application. '
              + INDEX_LIMITS, '']
    return json_view, '\n'.join(lines)


def views(root):
    cards = load_cards(root).checked()
    json_view, md_view = generated(cards)
    try:
        outputs = {root / 'library' / 'index.json': json_view.encode('utf-8'), root / 'library' / 'index.md': md_view.encode('utf-8')}
    except UnicodeError as exc:
        raise CatalogError(f'generated views cannot be encoded: {exc}') from exc
    # Validate every destination before reading or writing either view.
    for destination in outputs:
        within(destination, root, destination.name)
        if destination.is_symlink():
            raise CatalogError(f'generated destination must not be a symlink: {destination}')
    return cards, outputs


def build(root):
    cards, outputs = views(root)
    for destination, data in outputs.items():
        try:
            replace_file(destination, data)
        except OSError as exc:
            raise CatalogError(f'cannot write {destination.name}: {exc}') from exc
    return cards


def verify(root):
    cards, outputs = views(root)
    leftovers = sorted(path.name for destination in outputs
                       for path in destination.parent.glob(temporary_path(destination, '*').name))
    if leftovers:
        raise CatalogError('an interrupted build left temporary files: ' + ', '.join(leftovers) + '; delete them')
    try:
        stale = [destination.name for destination, data in outputs.items()
                 if not destination.is_file() or destination.read_bytes() != data]
    except OSError as exc:
        raise CatalogError(f'cannot read generated views: {exc}', Outcome.INCOMPLETE) from exc
    if stale:
        raise CatalogError('generated views are missing or stale: ' + ', '.join(stale) + '; run build')
    return cards


def temporary_path(destination, token):
    return destination.with_name(f'.{destination.name}.{token}.tmp')


def replace_file(destination, data):
    try:
        mode = stat.S_IMODE(destination.stat().st_mode)
    except FileNotFoundError:
        mode = 0o644
    temporary = temporary_path(destination, os.urandom(8).hex())
    handle = open(temporary, 'xb')
    try:
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    if hasattr(os, 'O_DIRECTORY'):
        directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def searchable_fields(card):
    m = card.meta
    fields = {k: str(m[k]) for k in ('id', 'kind', 'title', 'summary', 'status', 'availability')}
    fields.update({k: ' '.join(m['facets'][k]) for k in FACETS})
    fields['sources'] = ' '.join(str(s[k]) for s in m['sources'] for k in ('url', 'title', 'locator', 'revision'))
    fields['evidence'] = ' '.join(m['evidence']['mode']) + ' ' + ' '.join(
        str(m['evidence'][k] or '') for k in ('scope', 'freshness', 'inspected_at'))
    fields['annotation'] = card.body
    return fields


class Query(NamedTuple):
    terms: tuple[str, ...]
    closed: tuple[frozenset[str], ...]
    facets: tuple[frozenset[str], ...]

    @classmethod
    def parse(cls, text='', closed=(), facets=()):
        closed, facets = dict(closed), dict(facets)
        undeclared = sorted(set(closed) - set(CLOSED_FIELDS)) + sorted(set(facets) - set(FACETS))
        if undeclared:
            raise CatalogError('undeclared query filters: ' + ', '.join(undeclared))
        declared = ({field: (field, values) for field, values in CLOSED_FIELDS.items()}
                    | {field: (flag, labels) for field, (flag, labels) in FACETS.items()})
        for field, values in (closed | facets).items():
            flag, allowed = declared[field]
            if undeclared := sorted(set(values) - set(allowed)):
                raise CatalogError(f'--{flag} values are not declared: {", ".join(undeclared)}')
        return cls(tuple(re.findall(r'[^\s]+', text.casefold())),
                   tuple(frozenset(closed.get(field, ())) for field in CLOSED_FIELDS),
                   tuple(frozenset(facets.get(field, ())) for field in FACETS))

    @classmethod
    def from_args(cls, args):
        return cls.parse(args.query, {field: getattr(args, field) for field in CLOSED_FIELDS},
                         {field: getattr(args, flag) for field, (flag, _) in FACETS.items()})


def select(cards, query):
    # Results retain deterministic ID order; no popularity or unexplained score.
    selected = []
    for card in cards:
        m = card.meta
        if any(allowed and m[field] not in allowed for field, allowed in zip(CLOSED_FIELDS, query.closed)):
            continue
        if any(not all(v in m['facets'][field] for v in required) for field, required in zip(FACETS, query.facets)):
            continue
        fields = searchable_fields(card)
        matches = {term: [name for name, value in fields.items() if term in value.casefold()] for term in query.terms}
        if not all(matches.values()):
            continue
        selected.append((card, matches))
    return selected


def run_build(root, args):
    print(f'build: {len(build(root))} resource cards valid; views written')


def run_validate(root, args):
    print(f'validate: {len(verify(root))} resource cards valid; generated views current')


def run_show(root, args):
    if not ID_RE.fullmatch(args.id):
        raise CatalogError('show expects a resource ID, not a path')
    catalog = load_cards(root)
    if args.id in catalog.unloaded:
        raise catalog.unloaded[args.id]
    card = next((card for card in catalog.cards if card.meta['id'] == args.id), None)
    if card is None:
        raise CatalogError(f'unknown resource ID: {args.id}')
    print(card.text, end='')
    print(f'\nGenerated (not in this card): related cards that list this one: {", ".join(card.linked_from) or "none"}')
    if not catalog.errors:
        return
    problems = 'the catalog has invalid cards:\n' + '\n'.join(catalog.errors)
    if catalog.unloaded:
        raise CatalogError(f'{problems}\nrelated cards that list {args.id} may be incomplete because '
                           f'{", ".join(sorted(catalog.unloaded))} did not load', Outcome.INCOMPLETE)
    print(f'catalog: {problems}', file=sys.stderr)


def run_list(root, args):
    selected = select(load_cards(root).checked(), Query.from_args(args))
    if args.json:
        print(json.dumps([compact(c) | {'matches': matches} for c, matches in selected], ensure_ascii=False, indent=2))
    else:
        for card, matches in selected:
            m = card.meta
            print(f'{m["id"]} [{m["kind"]}; {m["status"]}; {m["availability"]}] {m["title"]}')
            print(f'  {m["summary"]}\n  {card.path}')
            if matches:
                print('  matched: ' + '; '.join(f'{term} in {", ".join(fields)}' for term, fields in matches.items()))
        print(f'{len(selected)} match(es)', file=sys.stderr)


def run_facets(root, args):
    selected = select(load_cards(root).checked(), Query.from_args(args))
    counts = {field: dict(sorted(Counter(value for c, _ in selected for value in c.meta['facets'][field]).items()))
              for field in FACETS}
    if args.json:
        print(json.dumps({'resource_count': len(selected), 'facets': counts}, ensure_ascii=False, indent=2))
    else:
        print(f'{len(selected)} resource(s); counts are catalog occurrences, not evidence strength')
        for field, values in counts.items():
            print(field + ': ' + ', '.join(f'{value} ({count})' for value, count in values.items()))


def parser():
    p = argparse.ArgumentParser(description=DESCRIPTION)
    p.add_argument('--root', type=Path, default=DEFAULT_ROOT,
                   help='skill package root (default: parent of this scripts directory)')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('build', help='validate cards and write deterministic browse/search views').set_defaults(run=run_build)
    sub.add_parser('validate', help='validate cards, references and generated-view drift').set_defaults(run=run_validate)
    for command, run in (('list', run_list), ('find', run_list), ('facets', run_facets)):
        s = sub.add_parser(command, help='filter cards, match literal text, or summarize available facet labels')
        s.set_defaults(run=run, query='')
        if command == 'find':
            s.add_argument('query', help='whitespace-separated, case-insensitive literal substrings; all must match')
        for name, values in CLOSED_FIELDS.items():
            s.add_argument('--' + name, action='append', default=[], metavar='{' + ','.join(values) + '}')
        for flag, _ in FACETS.values():
            s.add_argument('--' + flag, action='append', default=[])
        s.add_argument('--json', action='store_true', help='output structured records and query-match fields')
    s = sub.add_parser('show', help='print one canonical resource card and the cards that list it as related')
    s.set_defaults(run=run_show)
    s.add_argument('id', help='exact resource ID, never a filesystem path')
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.root.resolve()
    try:
        args.run(root, args)
        return Outcome.PASSED
    except CatalogError as exc:
        print(f'catalog: {exc}', file=sys.stderr)
        return exc.outcome
    except OSError as exc:
        print(f'catalog: {exc}', file=sys.stderr)
        return Outcome.INCOMPLETE


if __name__ == '__main__':
    raise SystemExit(main())
