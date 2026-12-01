# OpenCC PHP Persistent

为 PHP 8.5 NTS 提供与 opencc4php 常用接口兼容的持久复用扩展。同一 PHP 工作进程复用已加载的 OpenCC 转换器，减少每次请求加载和释放字典的开销。包含 OpenCC 1.4.2 源码、优化字典和安装脚本。

这是独立的社区实现，不是 OpenCC 官方发布的 PHP 扩展。设计参考 [opencc4php](https://github.com/nauxliu/opencc4php) 和其社区提出的[持久复用方案](https://github.com/nauxliu/opencc4php/pull/27)，针对 PHP 8.5 重新实现和测试；没有直接采用旧版持久化补丁。

## 支持范围

- Linux、PHP **8.5 NTS**，需要已经安装 PHP 及与之匹配的开发头文件和 `php-config`。
- Ubuntu 26.04 x86_64 已完成原生 PHP-FPM 测试。其他 Linux 发行版可尝试源码编译，但不视为已验证支持。
- PHP 8.6、其他 PHP 次版本、ZTS 和 Windows 尚未验证，安装器会拒绝不匹配的 PHP 版本。
- 无需额外的 HTTP 转换服务、常驻守护程序或 PHP 业务框架。

## 一条命令安装

**先安装好 PHP 8.5。** 安装脚本不会替你更换 PHP 版本。系统包安装的 PHP 通常还需要对应的 `php8.5-dev`；面板安装的 PHP 需要有自己的 `php-config` 和头文件。

以 root 执行，或使用 sudo：

```bash
curl -fsSL https://raw.githubusercontent.com/wutongxiyuv587/opencc-php-persistent/v1.0.2/install.sh | sudo bash
```

脚本自动安装构建工具，下载固定版本，编译安装 OpenCC 和 PHP 扩展，配置库搜索及扩展加载，完成转换自检并清理临时文件。Python 仅使用标准库，不需要 pip、虚拟环境或手工运行多个 Python 步骤。

默认自动检测 PHP 8.5 的 `php-config`。如果有多套 PHP，建议明确指定：

```bash
curl -fsSL https://raw.githubusercontent.com/wutongxiyuv587/opencc-php-persistent/v1.0.2/install.sh \
  | sudo bash -s -- --php-config /www/server/php/85/bin/php-config
```

**安装脚本不会重启或重载 PHP-FPM。** 完成后按自己的运行方式平滑重载 PHP，例如系统安装的 PHP 可执行 `sudo systemctl reload php8.5-fpm`；面板用户使用面板提供的重载操作。已运行的 CLI 进程需在之后重新启动才会加载新扩展。

## 下载后安装

也可以下载此仓库的版本压缩包，解压后进入项目目录：

```bash
bash install.sh --check
sudo bash install.sh
```

`--check` 只检查条件，不安装依赖或修改系统。系统安装的 PHP 可能需要分别指定 CLI 与 FPM 配置：

```bash
sudo bash install.sh --php-config /usr/bin/php-config8.5 \
  --ini /etc/php/8.5/cli/php.ini --ini /etc/php/8.5/fpm/php.ini
```

如依赖已预装，可使用 `sudo env OPENCC_SKIP_DEPENDENCIES=1 bash install.sh` 跳过包管理器步骤。

## 安装目录

```text
/opt/opencc/1.4.2/                 OpenCC 库、工具和安装记录
/opt/opencc/1.4.2/lib/             动态库
/opt/opencc/1.4.2/share/opencc/    转换配置和字典
/etc/ld.so.conf.d/opencc.conf     系统动态库搜索配置
PHP 的 extension_dir/opencc.so   PHP 扩展
```

扩展不写入固定的绝对 RPATH。安装器登记系统库目录并运行 `ldconfig`；PHP 配置使用 `extension = opencc.so`。可用 `--prefix /其他目录/opencc/1.4.2` 自定义安装根目录，相关安装步骤自动同步。

项目面向新服务器。若遇到已有完整的 OpenCC 1.4.2，安装器复用现有字典，不覆盖其内容。原扩展与被修改的少量配置文件会保留 `.original-时间` 文件，安装记录写入 `installation.json`。

## PHP 用法

```php
<?php
$converter = opencc_open('/opt/opencc/1.4.2/share/opencc/s2twp.json');
if ($converter === false) {
    throw new RuntimeException(opencc_error());
}
echo opencc_convert('简体中文转换测试', $converter);
opencc_close($converter);
```

支持 `opencc_open()`、`opencc_convert()`、`opencc_close()`、`opencc_error()`。关闭请求句柄不会破坏同进程内其他有效句柄；底层缓存转换器在进程退出时释放。每个工作进程独立缓存，最多保留 16 个配置，额外配置按请求创建和释放。相对路径按当前工作目录区分。

修改字典或配置文件后，需重载相关 PHP 进程才会读取新内容。扩展缓存的是转换器，不是用户文本或转换结果。

## 优化字典

保留通用词组及地区用词修正，详见 [字典说明](dictionaries/README.md)。补充异体字映射由 `CustomVariants.ocd2` 在分词前执行，已接入 `tw2s.json` 和 `tw2sp.json`。直接调用 OpenCC 即可生效，无需 PHP 额外替换。已有安装默认保留原字典，升级字典时请先核对并保留自己的其他词条。

## 验证范围

原生 PHP-FPM 中验证了转换结果、多句柄、跨请求复用、工作进程回收、优雅重载、并发工作进程以及与 OPcache、Swoole、Redis 等扩展共存。有限压力测试不等于长期运行绝无问题，也不保证所有网站都有相同的性能收益。

基础安装自检：

```bash
php tests/smoke.php /opt/opencc/1.4.2
```

## 来源与许可

本项目的新扩展和安装脚本采用 MIT 许可；OpenCC 源码和派生字典遵循其上游许可，不因打包改变。详见 [LICENSE](LICENSE) 和 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
