<?php
$root = $argv[1] ?? '/opt/opencc/1.4.2';
if (!extension_loaded('opencc')) {
    fwrite(STDERR, "OpenCC extension is not loaded.\n");
    exit(1);
}
foreach (['s2twp', 'tw2sp'] as $config) {
    $path = $root . '/share/opencc/' . $config . '.json';
    $a = opencc_open($path);
    $b = opencc_open($path);
    if ($a === false || $b === false) throw new RuntimeException(opencc_error());
    $input = '简体中文與繁體中文';
    $expected = opencc_convert($input, $a);
    if (!is_string($expected) || !opencc_close($a)) throw new RuntimeException('Conversion/close failed');
    if (opencc_convert($input, $b) !== $expected) throw new RuntimeException('Closing one handle affected another');
    opencc_close($b);
}
echo "OpenCC smoke test passed.\n";
