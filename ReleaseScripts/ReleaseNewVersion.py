# pyright: reportUnusedCallResult=false

# This script was orignally AI slop.
# Either Deepseek or Qwen did the initial conversion from PowerShell.  I forgot which one.

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import http.client
import subprocess
import textwrap
import shutil
import os

curr_dir = os.path.dirname(os.path.dirname(__file__))
os.chdir(curr_dir)


def get_time() -> datetime:
    conn = http.client.HTTPSConnection("google.com")
    conn.request("GET", "/")
    response = conn.getresponse()
    date_str = response.getheader('Date')
    assert date_str is not None
    return datetime.strptime(date_str, '%a, %d %b %Y %H:%M:%S %Z')


def check_software(software_list: list[str]) -> bool:
    '''Checks if the appropriate software is installed.'''
    for software in software_list:
        if shutil.which(software) is None:
            print(f'You need to install ``{software}``!')
            return False
    return True


def generate_commit_name() -> str:
    return get_time().strftime('%Y-%m-%dT%H%MZ')


def input_version_title():
    return input('Version title? (e.g. "0.67.0") ')


def update_and_push(commit_name: str):
    '''Publishes all submodules, then the main top-level repository to GitHub.'''
    for cwd in ['./Guides', './Examples', '.']:
        subprocess.run(['git', 'add', '.'], cwd=cwd)
        subprocess.run(['git', 'commit', '-m', commit_name], cwd=cwd)
        subprocess.run(['git', 'push'], cwd=cwd)


def update_const_release_version(labels: dict[str, str]):
    const_file = './Source/util/const.py'

    with open(const_file, 'r') as f:
        const_txt = f.readlines()

    # Updates each label.
    for i, line in enumerate(const_txt):
        label_name = line.split(' ', 1)[0]
        label_replacement = labels.get(label_name)
        if label_replacement is None:
            continue

        label_begin = line.index("'''") + 3
        label_end = line.rindex("'''") + 0

        const_txt[i] = ''.join([
            const_txt[i][:label_begin],
            label_replacement,
            const_txt[i][label_end:],
        ])

    with open(const_file, 'w') as f:
        f.writelines(const_txt)


def zip_dir(dir_path: str, version: str, bin_typ: str) -> str:
    zip_name = os.path.abspath(os.path.join(
        dir_path, f'../../{version}.{bin_typ}.7z'
    ))

    # Deletes old archive.
    if os.path.exists(zip_name):
        os.remove(zip_name)

    # Builds exclusion patterns.
    exclude_patterns = [
        '-xr!RFDStarterScript.lua',
        '-x!_*',
        '-xr!dxgi.dll',
        '-xr!_dxgi.dll',
        '-xr!Reshade.ini',
        '-xr!ReShade.log',
        '-xr!ReShade_RobloxPlayerBeta.log',
        '-xr!AppSettings.xml',
        '-xr!GlobalBasicSettings_13.xml',
        '-xr!AnalysticsSettings.xml',
        '-xr!ClientSettings/*.json',
        '-xr!LocalStorage',
        '-xr!minidump',
        '-xr!logs',
        '-xr!*.id1', '-xr!*.i32', '-xr!*.i64',
        '-xr!*.dd32', '-xr!*.dd64',
        '-xr!*.1337',
        '-x!*.bak'
    ]

    # Runs `7z`.
    subprocess.run([
        '7z', 'a', zip_name,
        '*', *exclude_patterns,
    ], cwd=dir_path, stdout=subprocess.DEVNULL)

    return zip_name


def create_zipped_dirs(release_name_suffixed: str):
    '''Creates zipped directories for Roblox files.'''
    files: list[str] = []

    version_data = [
        (dir_path, version, typ)
        for version in os.listdir('Roblox')
        if os.path.isdir(v_path := f'Roblox/{version}')
        for typ in os.listdir(v_path)
        if not typ.startswith('_') and os.path.isdir(dir_path := f'{v_path}/{typ}')
    ]

    thread_pool = ThreadPoolExecutor()
    for (dir_path, version, bin_typ) in version_data:
        zip_name = os.path.abspath(os.path.join(
            dir_path, f'../../{version}.{bin_typ}.7z'
        ))

        # Writes to the version-flag file.
        version_file = dir_path + '/rfd_version'
        with open(version_file, 'w') as f:
            f.write(release_name_suffixed)

        # Appends resultant zip file.
        files.append(zip_name)

    print('WILL CREATE ZIPPED DIRS...')
    with ThreadPoolExecutor() as thread_pool:
        for zip_name in thread_pool.map(lambda a: zip_dir(*a), version_data):
            print('PROCESSED  %s' % zip_name)
    return files


def mark_latest_version():
    '''Marks the most recent release on GitHub as the latest.'''
    result = subprocess.run(
        ['gh', 'release', 'list', '--json', 'tagName', '--template',
            '{{range .}}{{.tagName}}{{end}}', '--limit', '1'],
        capture_output=True, text=True
    )
    latest = result.stdout.strip()
    subprocess.run([
        'gh', 'release', 'edit', latest, '--latest',
    ])


def release_to_github(files: list[str], release_name_suffixed: str):
    '''Creates a GitHub release with specified files.'''
    subprocess.run([
        'gh', 'release', 'create',
        release_name_suffixed, *files,
        '--prerelease', '--generate-notes',
    ])


def main():
    # Checks software.
    if not check_software(['gh', '7z', 'git']):
        return
    files = []

    # Prompts user to select build mode.
    mode = input(textwrap.dedent('''
	0. Create and publish new commit
	1. Update version string only
	2. Update version string, then create and publish new commit
	3. Zip binaries and add them to a new version in GitHub Releases
	4. Zip binaries only
	'''))

    # Executes selected build mode.
    match mode:
        case '0':
            commit_name = generate_commit_name()
            update_and_push(commit_name)

        case '1':
            release_name = input_version_title()
            update_const_release_version(
                labels={
                    'GIT_RELEASE_VERSION': release_name,
                }
            )
        case '2':
            release_name = input_version_title()
            update_const_release_version(
                labels={
                    'GIT_RELEASE_VERSION': release_name,
                }
            )
            commit_name = generate_commit_name()
            update_and_push(commit_name)
        case '3':
            release_name = input_version_title()
            release_name_suffixed = release_name + '-binaries'
            update_const_release_version(
                labels={
                    'GIT_RELEASE_VERSION': release_name,
                    'ZIPPED_RELEASE_VERSION': release_name_suffixed
                }
            )
            commit_name = generate_commit_name()
            update_and_push(commit_name)
            files = create_zipped_dirs(release_name_suffixed)
            release_to_github(files, release_name_suffixed)
        case '4':
            release_name = input_version_title()
            release_name_suffixed = release_name + '-binaries'
            files = create_zipped_dirs(release_name_suffixed)
        case _:
            pass


if __name__ == '__main__':
    main()
