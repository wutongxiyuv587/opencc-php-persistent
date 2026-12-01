#!/usr/bin/env python3
"""Install OpenCC and its process-local persistent PHP8.5 NTS binding."""
from pathlib import Path
import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys, tempfile

PACKAGE = Path(__file__).resolve().parent
VERSION = '1.4.2'
ARCHIVE_SHA256 = 'a1862de88b38bb825ce73b4852be4159668b83a1a0821249c749769df79b5018'

def run(args, **kwargs):
    p = subprocess.run([str(x) for x in args], capture_output=True, text=True, **kwargs)
    if p.returncode:
        raise RuntimeError('命令执行失败：' + str(args[0]) + '\n' + (p.stdout + p.stderr)[-4000:])
    return p.stdout.strip()

def atomic_write(path, data, mode=0o644):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.' + path.name + '-', delete=False) as f:
        temp = Path(f.name)
        f.write(data);f.flush();os.fsync(f.fileno())
    os.chmod(temp, mode)
    if path.exists():
        st = path.stat();os.chown(temp, st.st_uid, st.st_gid)
    os.replace(temp, path)

def main():
    parser = argparse.ArgumentParser(description='OpenCC1.4.2 + PHP8.5 NTS持久复用扩展安装器；不会自动重启PHP。')
    parser.add_argument('--php-config', help='例如 /www/server/php/85/bin/php-config')
    parser.add_argument('--prefix', default='/opt/opencc/1.4.2', help='OpenCC安装根目录')
    parser.add_argument('--ini', action='append', help='需要启用扩展的php.ini，可多次指定；默认检测对应PHP目录')
    parser.add_argument('--check', action='store_true', help='只检查安装条件，不编译、不写系统文件')
    args = parser.parse_args()
    candidates = ['/www/server/php/85/bin/php-config', '/usr/bin/php-config8.5', '/usr/local/bin/php-config']
    config = Path(args.php_config or next((p for p in candidates if Path(p).is_file()), ''))
    if not config.is_file():
        raise RuntimeError('没有找到PHP开发工具，请使用 --php-config 指定PHP8.5的php-config。')
    php_version = run([config, '--version'])
    if not php_version.startswith('8.5.'):
        raise RuntimeError('本安装包目前只验证PHP8.5 NTS，检测到：' + php_version)
    php = next((p for p in [config.parent/'php', config.parent/'php8.5']
                if p.is_file() and run([p, '-n', '-r', 'echo PHP_VERSION;']) == php_version), None)
    if php is None or run([php, '-n', '-r', 'echo PHP_ZTS ? "ZTS" : "NTS";']) != 'NTS':
        raise RuntimeError('未找到与php-config匹配的PHP8.5 NTS执行文件。')
    prefix = Path(args.prefix).expanduser().absolute()
    if prefix == Path('/') or len(prefix.parts) < 3:
        raise RuntimeError('请指定独立安装目录，例如 /opt/opencc/1.4.2。')
    extdir = Path(run([config, '--extension-dir']))
    headers = Path(run([config, '--include-dir']))
    if not (headers/'main/php.h').is_file():
        raise RuntimeError('PHP开发头文件未安装。')
    tools = ['cc', 'cmake', 'make', 'tar', 'ldconfig']
    missing = [p for p in tools if shutil.which(p) is None]
    if missing:
        raise RuntimeError('缺少构建工具：' + ', '.join(missing) + '；参见中文安装说明。')
    default_ini = Path(run([config, '--ini-path']))/'php.ini'
    inis = [Path(p).absolute() for p in args.ini] if args.ini else [default_ini]
    if not args.ini and default_ini.with_name('php-cli.ini').exists():
        inis.append(default_ini.with_name('php-cli.ini'))
    if not all(p.is_file() for p in inis):
        raise RuntimeError('PHP配置文件未找到，请通过 --ini 明确指定对应的php.ini。')
    for p in inis:
        if p.is_symlink():
            raise RuntimeError('配置是符号链接，请 --ini 指定实际目标：' + str(p.resolve()))
    extension_pattern = re.compile(r'^\s*extension\s*=\s*[^;\r\n]*opencc\.so[^\r\n]*$', re.M|re.I)
    enable_targets = {}
    for ini in inis:
        scanned = sorted((ini.parent/'conf.d').glob('*.ini')) if (ini.parent/'conf.d').is_dir() else []
        existing = [p for p in [ini, *scanned] if extension_pattern.search(p.read_text())]
        if len(existing) > 1:
            raise RuntimeError('已有多处OpenCC扩展加载配置，请先确认避免重复加载：' + str(ini))
        target = existing[0].resolve() if existing else ini
        enable_targets[str(target)] = target
    conf = Path('/etc/ld.so.conf.d/opencc.conf')
    if conf.exists() and conf.read_text().strip() != str(prefix/'lib'):
        raise RuntimeError('已有不同的 /etc/ld.so.conf.d/opencc.conf，停止避免覆盖其他安装。')
    archive = PACKAGE/'sources/opencc-1.4.2.tar.xz'
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise RuntimeError('OpenCC源码校验失败。')
    manifest = json.loads((PACKAGE/'dictionaries/SHA256.json').read_text())
    for name, expected in manifest.items():
        if hashlib.sha256((PACKAGE/'dictionaries'/name).read_bytes()).hexdigest() != expected:
            raise RuntimeError('定制字典校验失败：' + name)
    reuse = prefix.exists()
    if reuse:
        if not (prefix/'include/opencc/opencc.h').is_file() or not (prefix/'lib/libopencc.so').exists():
            raise RuntimeError('目标目录已存在，但不是完整的OpenCC安装；停止覆盖。')
        if not (prefix/'bin/opencc').is_file() or VERSION not in run([prefix/'bin/opencc', '--version']):
            raise RuntimeError('已有目录不是本安装包要求的OpenCC1.4.2。')
        # Reusing an installation never overlays its dictionaries.
        for filename in ['s2twp.json', 'tw2sp.json']:
            if not (prefix/'share/opencc'/filename).is_file():
                raise RuntimeError('现有安装缺少配置：' + filename)
    plan = {'PHP': php_version, 'PHP_CONFIG': str(config), 'OpenCC': str(prefix),
            '扩展': str(extdir/'opencc.so'), 'PHP配置': [str(p) for p in inis],
            '实际扩展配置': list(enable_targets),
            '复用现有OpenCC和字典': reuse, '自动重启': False}
    print(json.dumps(plan, ensure_ascii=False, indent=2), flush=True)
    if args.check:
        return
    if os.geteuid() != 0:
        raise RuntimeError('安装系统库需要root权限；--check可由普通用户执行。')
    scratch = Path(tempfile.mkdtemp(prefix='opencc-build-'))
    changed = {}
    created_prefix = False
    backups = []
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    def save_and_write(p, data, mode=0o644):
        changed[p] = (p.read_bytes(), p.stat().st_mode & 0o777) if p.exists() else None
        if p.exists():
            backup = p.with_name(p.name + '.original-' + stamp)
            if backup.exists():raise RuntimeError('备份文件已存在：' + str(backup))
            shutil.copy2(p, backup);backups.append(str(backup))
        p.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(p, data, mode)
    try:
        if not reuse:
            source = scratch/'source';source.mkdir()
            run(['tar', '-xJf', archive, '--strip-components=1', '-C', source])
            run(['cmake', '-S', source, '-B', scratch/'build', '-DCMAKE_BUILD_TYPE=Release',
                 '-DCMAKE_INSTALL_PREFIX='+str(prefix), '-DCMAKE_INSTALL_LIBDIR=lib',
                 '-DENABLE_GTEST=OFF', '-DBUILD_TESTING=OFF'])
            print('正在编译OpenCC1.4.2……', flush=True)
            run(['cmake', '--build', scratch/'build', '--parallel', '2'])
            if not prefix.parent.exists():
                prefix.parent.mkdir(parents=True);prefix.parent.chmod(0o755)
            prefix.mkdir();prefix.chmod(0o755);created_prefix = True
            run(['cmake', '--install', scratch/'build'])
            for name in manifest:
                shutil.copyfile(PACKAGE/'dictionaries'/name, prefix/'share/opencc'/name)
                (prefix/'share/opencc'/name).chmod(0o644)
        save_and_write(conf, (str(prefix/'lib')+'\n').encode())
        run(['ldconfig'])
        includes = run([config, '--includes']).split()
        candidate = scratch/'opencc.so'
        # No absolute RPATH: the installer registers the library directory above.
        run(['cc', '-O2', '-shared', '-fPIC', *includes, '-I'+str(prefix/'include/opencc'),
             PACKAGE/'sources/opencc_persistent.c', '-L'+str(prefix/'lib'), '-lopencc', '-o', candidate])
        php_test = r'''$root=$argv[1];$out=[];foreach(['s2twp','tw2sp']as$c){$h=opencc_open($root.'/share/opencc/'.$c.'.json');if($h===false)throw new Exception(opencc_error());$out[$c]=opencc_convert('他的士兵坐的士，鼠标和软件，漢語小說',$h);$out[$c.'_variants']=opencc_convert('ㄧ妳砲竉茍蠂褔覇涷踫満',$h);opencc_close($h);}echo json_encode(['version'=>phpversion('opencc'),'diagnostics'=>function_exists('opencc_experiment_stats'),'output'=>$out],JSON_UNESCAPED_UNICODE);'''
        env = dict(os.environ);env.pop('LD_LIBRARY_PATH', None);env['PHP_INI_SCAN_DIR'] = ''
        result = json.loads(run([php, '-n', '-d', 'extension='+str(candidate), '-r', php_test, str(prefix)], env=env))
        if result['version'] != '1.0.0-persistent' or result['diagnostics']:
            raise RuntimeError('扩展自检失败。')
        if not reuse and result['output']['s2twp'] != '他的士兵坐計程車，滑鼠和軟體，漢語小說':
            raise RuntimeError('新安装的定制字典输出不匹配。')
        if not reuse and result['output']['tw2sp_variants'] != '一你炮宠苟蝶福霸冻碰满':
            raise RuntimeError('补充字典未生效。')
        extdir.mkdir(parents=True, exist_ok=True)
        save_and_write(extdir/'opencc.so', candidate.read_bytes(), 0o755)
        for ini in enable_targets.values():
            text = ini.read_text()
            text, count = extension_pattern.subn('extension = opencc.so', text)
            if not count:text = text.rstrip()+'\n\n[openCC]\nextension = opencc.so\n'
            save_and_write(ini, text.encode(), ini.stat().st_mode & 0o777)
        for ini in inis:
            env['PHP_INI_SCAN_DIR'] = str(ini.parent/'conf.d') if (ini.parent/'conf.d').is_dir() else ''
            actual = json.loads(run([php, '-c', ini, '-r', php_test, str(prefix)], env=env))
            if actual != result:raise RuntimeError('PHP配置启用后自检结果不一致：'+str(ini))
        (prefix/'php-extension-source').mkdir(exist_ok=True)
        shutil.copyfile(PACKAGE/'sources/opencc_persistent.c', prefix/'php-extension-source/opencc_persistent.c')
        receipt = dict(plan, 安装时间=stamp, 原文件=backups, 自检=result,
                       字典说明='沿用现有字典，未覆盖' if reuse else '安装包内现有定制字典',
                       生效说明='尚未重载PHP-FPM，请按自己的服务管理方式平滑重载。已运行的CLI进程保持原状。')
        (prefix/'installation.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2))
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
    except BaseException:
        for p, old in reversed(list(changed.items())):
            if old is None:p.unlink(missing_ok=True)
            else:atomic_write(p, old[0], old[1])
        if created_prefix:
            assert prefix != Path('/') and len(prefix.parts) >= 3
            shutil.rmtree(prefix)
        subprocess.run(['ldconfig'], capture_output=True)
        raise
    finally:
        assert scratch.parent == Path('/tmp') and scratch.name.startswith('opencc-build-')
        shutil.rmtree(scratch)

if __name__ == '__main__':
    try:main()
    except Exception as error:
        print('安装未完成：'+str(error), file=sys.stderr);sys.exit(1)
