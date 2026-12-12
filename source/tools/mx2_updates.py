"""Read the latest stable release from the project's public GitHub repository."""
from dataclasses import dataclass
import http.client
import json
import re
import subprocess
import sys

REPOSITORY = 'Jean-Ceyrien/mx2-companion'
API_HOST = 'api.github.com'
API_PATH = f'/repos/{REPOSITORY}/releases/latest'
MAX_RESPONSE = 1024 * 1024
TIMEOUT = 8
VERSION_PATTERN = r'(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})'
HEADERS = {'Accept': 'application/vnd.github+json', 'User-Agent': 'MX2-Companion'}

@dataclass(frozen=True)
class ReleaseUpdate:
    version: str
    notes: str


def _read_release():
    if sys.platform == 'darwin':
        # macOS curl uses the system trust store in the frozen application.
        command = ['/usr/bin/curl', '-q', '--silent', '--show-error', '--fail',
                   '--proto', '=https', '--max-time', str(TIMEOUT), '--max-filesize', str(MAX_RESPONSE)]
        for key, value in HEADERS.items():
            command.extend(('--header', f'{key}: {value}'))
        try:
            return subprocess.run([*command, f'https://{API_HOST}{API_PATH}'],
                                  check=True, capture_output=True, timeout=TIMEOUT + 1).stdout
        except subprocess.SubprocessError as error:
            raise OSError('Could not read the GitHub release') from error

    connection = http.client.HTTPSConnection(API_HOST, timeout=TIMEOUT)
    try:
        connection.request('GET', API_PATH, headers=HEADERS)
        with connection.getresponse() as response:
            if response.status != 200:
                raise OSError(f'GitHub returned HTTP {response.status}')
            return response.read(MAX_RESPONSE + 1)
    except http.client.HTTPException as error:
        raise OSError('Could not read the GitHub release') from error
    finally:
        connection.close()


def latest_update(current_version):
    """Return a newer stable release and its notes, or None if up to date."""
    data = _read_release()
    if len(data) > MAX_RESPONSE:
        raise ValueError('Release response is too large')
    payload = json.loads(data)
    if not isinstance(payload, dict) or payload.get('draft') is not False or payload.get('prerelease') is not False:
        raise ValueError('Expected a published stable release')
    tag = payload.get('tag_name')
    latest = re.fullmatch('v' + VERSION_PATTERN, tag) if isinstance(tag, str) else None
    current = re.fullmatch(VERSION_PATTERN + r'(-preview)?', current_version)
    if latest is None or current is None:
        raise ValueError('Invalid release version')
    latest_version = tuple(map(int, latest.groups()))
    installed = tuple(map(int, current.groups()[:3]))
    if latest_version > installed or (latest_version == installed and current.group(4)):
        notes = payload.get('body')
        return ReleaseUpdate(tag[1:], notes if isinstance(notes, str) else '')
    return None


def major_changes(notes, limit=8):
    """The bullets under '## Major changes' in the release notes, as plain text (the update window lists them)."""
    found, inside = [], False
    for line in notes.splitlines():
        if line.startswith('## '):
            inside = line.strip().lower() == '## major changes'
        elif inside and line.lstrip().startswith(('- ', '* ')):
            found.append(re.sub(r'\*\*|`|\[([^\]]*)\]\([^)]*\)', lambda m: m.group(1) or '', line.lstrip()[2:]).strip())
    return found[:limit]


def release_url(version):
    """The releases page: every version's full notes, newest first (Details in the update window)."""
    if re.fullmatch(VERSION_PATTERN, version) is None:
        raise ValueError('Invalid release version')
    return f'https://github.com/{REPOSITORY}/releases'
