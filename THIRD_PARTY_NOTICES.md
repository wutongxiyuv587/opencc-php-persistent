# Third-party sources

## OpenCC 1.4.2

Upstream: https://github.com/BYVoid/OpenCC

The unmodified official source archive is included as `sources/opencc-1.4.2.tar.xz`.
SHA-256: `a1862de88b38bb825ce73b4852be4159668b83a1a0821249c749769df79b5018`.
Its LICENSE, AUTHORS and bundled dependency notices remain inside that archive.
`LICENSE.OpenCC` is a convenience copy of the upstream license.

Binary dictionaries and optimized phrase data are derived from OpenCC data
and remain subject to its upstream license and notices. They are not relicensed
under the MIT license of the newly written installer and PHP binding.

## PHP binding design

API reference: https://github.com/nauxliu/opencc4php

Prior community persistence proposal: https://github.com/nauxliu/opencc4php/pull/27

The PHP 8.5 process-local implementation in this repository was independently
implemented around the OpenCC C API. The older community persistence patch is
not bundled or presented as the implementation tested by this project.
