from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from venv import EnvBuilder


ROOT = Path(__file__).resolve().parent
REQUIREMENTS = ROOT / 'requirements.txt'
VENV = ROOT / '.venv'
PYTHON = VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
STAMP = VENV / 'analyzer-requirements.sha256'


def prepare_python():
    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise SystemExit('Run this project with Python 3.11, 3.12, or 3.13.')
    dependencies = sha256(REQUIREMENTS.read_bytes()).hexdigest()
    if not PYTHON.is_file():
        print('Creating the project Python environment in .venv ...', flush=True)
        EnvBuilder(with_pip=True).create(VENV)
    if not STAMP.is_file() or STAMP.read_text(encoding='utf-8').strip() != dependencies:
        print('Installing the analyzer dependencies into .venv ...', flush=True)
        subprocess.run([str(PYTHON), '-m', 'pip', 'install', '--disable-pip-version-check',
                        '-r', str(REQUIREMENTS)], check=True, cwd=ROOT)
        subprocess.run([str(PYTHON), '-m', 'pip', 'check'], check=True, cwd=ROOT)
        STAMP.write_text(dependencies + '\n', encoding='utf-8')


def main():
    parser = ArgumentParser(description='Run the Dry Bean Analyzer from this project folder.')
    parser.add_argument('--prepare', action='store_true', help='Set up the project environment only')
    parser.add_argument('--no-browser', action='store_true', help='Print the address without opening a browser')
    parser.add_argument('--port', type=int, default=8765, help='Preferred loopback port')
    args = parser.parse_args()
    try:
        prepare_python()
        if args.prepare:
            print('Dry Bean Analyzer environment is ready.', flush=True)
            return 0
        command = [str(PYTHON), '-u', str(ROOT / 'analyzer/dry_bean_live_server.py'), '--port', str(args.port)]
        if not args.no_browser:
            command.append('--open')
        return subprocess.call(command, cwd=ROOT)
    except subprocess.CalledProcessError as error:
        print('Dependency setup did not finish. Review the pip message above, then run the analyzer again.', file=sys.stderr)
        return error.returncode
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
