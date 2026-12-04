#!/usr/bin/env python3
"""Publish this repository to GitHub and dispatch the first build.

Three steps, all through `gh`, all printed before they run:

  1. `gh repo create` — creates the repository from this checkout and pushes the two commits.
  2. `gh workflow run build.yml` — dispatches the workflow with the first-run inputs:
     boot chain on, 27 kernel off, baseline on.
  3. `gh run watch` — follows the run; Ctrl-C stops watching, not the run.

    scripts/publish-and-run.py --repo <owner>/unixnu-fuxi --dry-run
    scripts/publish-and-run.py --repo <owner>/unixnu-fuxi --private

`--dry-run` prints every command and checks nothing, so it works on a host without `gh` or credentials.
The real run needs an authenticated `gh` (`gh auth login`, or GH_TOKEN in the environment).
"""
import argparse
import pathlib
import shutil
import subprocess
import sys

WORKFLOW = 'build.yml'


def plan(repo, directory, private, baseline, kernel27):
    visibility = '--private' if private else '--public'
    return [
        ['gh', 'auth', 'status'],
        ['gh', 'repo', 'create', repo, '--source', str(directory), '--remote', 'origin',
         '--push', visibility],
        ['gh', 'workflow', 'run', WORKFLOW, '--repo', repo,
         '-f', 'profile=ipados27',
         '-f', f'build_baseline={str(baseline).lower()}',
         '-f', f'run_27_build={str(kernel27).lower()}', '-f', 'upload_image=false'],
        ['gh', 'run', 'list', '--repo', repo, '--workflow', WORKFLOW, '--limit', '1'],
        ['gh', 'run', 'watch', '--repo', repo],
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--repo', required=True, help='owner/name to create, e.g. you/unixnu-fuxi')
    parser.add_argument('--dir', type=pathlib.Path, default=pathlib.Path('.'))
    parser.add_argument('--private', action='store_true', default=True)
    parser.add_argument('--public', dest='private', action='store_false')
    parser.add_argument('--baseline', default='true')
    parser.add_argument('--kernel27', default='false')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    directory = args.dir.resolve()
    if not (directory / 'board.toml').is_file():
        sys.exit(f'{directory}: not the device repository (no board.toml)')

    commands = plan(args.repo, directory, args.private, args.baseline, args.kernel27)

    if args.dry_run:
        print(f'# repository: {directory}')
        for command in commands:
            print('+', ' '.join(command))
        print('\ndry run: nothing was created, pushed or dispatched')
        return 0

    if not shutil.which('gh'):
        sys.exit('gh is not installed. Install it and run `gh auth login`, or run the dry-run output by hand.')

    for index, command in enumerate(commands):
        printable = ' '.join(command)
        print(f'+ {printable}', flush=True)
        if index == 1:
            # `gh repo create --push` fails if the remote already exists; that is not an error here.
            pass
        result = subprocess.run(command, cwd=directory if index == 1 else None)
        if result.returncode:
            if index == 1:
                print('  (repo create/push failed — if the remote exists already, push manually and re-run'
                      ' with the workflow commands from the dry run)', file=sys.stderr)
            return result.returncode
    return 0


if __name__ == '__main__':
    sys.exit(main())
