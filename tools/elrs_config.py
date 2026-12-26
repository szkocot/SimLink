"""Prepare private local ELRS binding configuration; no radio or USB access."""
import argparse
import getpass
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import warnings


class ConfigError(Exception):
    """Safe-to-display configuration failure (never includes the phrase)."""


def default_path():
    return Path.home() / '.config' / 'simlink' / 'elrs-binding.json'


def validate_phrase(phrase):
    # Preserve the owner's existing value verbatim, including case and spaces.
    # The size limit bounds this local file format, not the ELRS protocol.
    if (not isinstance(phrase, str) or not phrase or phrase.isspace()
            or not phrase.isprintable() or len(phrase.encode('utf-8')) > 1024):
        raise ConfigError('Enter a nonempty printable ELRS binding phrase (maximum 1024 UTF-8 bytes).')
    return phrase


def check_directory(path, create=False):
    try:
        if path.is_symlink() or path.parent.is_symlink():
            raise ConfigError('The local binding configuration must not be a symbolic link.')
        if any((parent / '.git').exists() for parent in path.resolve().parents):
            raise ConfigError('Keep binding configuration outside all Git checkouts.')
        if create:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not path.parent.exists():
            raise ConfigError('ELRS binding phrase not configured. Run this tool with the set command.')
        mode = path.parent.stat()
        if (not stat.S_ISDIR(mode.st_mode) or mode.st_uid != os.getuid()
                or stat.S_IMODE(mode.st_mode) & 0o077):
            raise ConfigError('The local SimLink directory must be owned by you and private (0700).')
    except (OSError, RuntimeError):
        raise ConfigError('Cannot access the private local SimLink directory.') from None


def load_binding(path):
    """Return the configured phrase to a future local producer; never log it."""
    check_directory(path)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, 'r', encoding='utf-8') as file:
            info = os.fstat(file.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or stat.S_IMODE(info.st_mode) & 0o077 or info.st_size > 8192):
                raise ConfigError('Invalid or non-private local ELRS binding configuration.')
            data = json.load(file)
    except FileNotFoundError:
        raise ConfigError('ELRS binding phrase not configured. Run this tool with the set command.') from None
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ConfigError('Invalid or inaccessible local ELRS binding configuration.') from None
    if (not isinstance(data, dict) or set(data) != {'schema_version', 'elrs_binding_phrase'}
            or type(data['schema_version']) is not int or data['schema_version'] != 1):
        raise ConfigError('Unknown local ELRS binding configuration format.')
    return validate_phrase(data['elrs_binding_phrase'])


def save_binding(path, phrase):
    phrase = validate_phrase(phrase)
    check_directory(path, create=True)
    temp = None
    try:
        fd, temp = tempfile.mkstemp(prefix='.binding-', dir=path.parent)
        with os.fdopen(fd, 'w', encoding='utf-8') as file:
            os.fchmod(file.fileno(), 0o600)
            json.dump({'schema_version': 1, 'elrs_binding_phrase': phrase}, file, ensure_ascii=False)
            file.write('\n')
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
        temp = None
    except OSError:
        raise ConfigError('Unable to save the private local ELRS binding configuration.') from None
    finally:
        if temp is not None:
            os.unlink(temp)


def hidden_prompt(prompt):
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ConfigError('Run the set command in an interactive terminal; input echo must be disabled.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            return getpass.getpass(prompt)
    except (getpass.GetPassWarning, OSError, EOFError):
        raise ConfigError('Could not securely read the ELRS binding phrase.') from None


class PrivateArgumentParser(argparse.ArgumentParser):
    error_hint = 'Use set or check only. The phrase is entered at the hidden prompt.'

    def error(self, message):
        # Never echo an accidental extra argument that could be the phrase.
        super().error(self.error_hint)


def main(argv=None):
    parser = PrivateArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('set', 'check'))
    args = parser.parse_args(argv)
    try:
        if args.command == 'set':
            phrase = validate_phrase(hidden_prompt('Enter your own ELRS binding phrase (hidden): '))
            if phrase != hidden_prompt('Confirm the binding phrase (hidden): '):
                raise ConfigError('Binding phrases do not match; nothing saved.')
            save_binding(default_path(), phrase)
            print('Local ELRS binding configuration saved (private plaintext file).')
        else:
            load_binding(default_path())
            print('Local ELRS binding configuration is valid.')
        print('Direct RF reception and pairing are not implemented; no device was contacted.')
        return 0
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nCancelled.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
