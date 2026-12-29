# Third-party notices

The MIT license in `LICENSE` applies only to this project's own material. It does not relicense third-party wheels, native libraries, certificate data or fonts.

The Windows offline archive contains unmodified official PyPI wheels. SHA256 hashes and source-distribution URLs are recorded in `DEPENDENCIES.json`; `requirements-win-py312.lock` pins the exact wheel hashes. Original license and notice bytes are preserved under `THIRD_PARTY_LICENSES/<package>-<version>/`, retaining each path from its wheel.

## Dependency inventory

| Package | Version | Metadata license summary | Official release |
| --- | --- | --- | --- |
| certifi | 2025.4.26 | MPL-2.0 | [PyPI](https://pypi.org/project/certifi/2025.4.26/) |
| charset-normalizer | 3.4.2 | MIT | [PyPI](https://pypi.org/project/charset-normalizer/3.4.2/) |
| colorama | 0.4.6 | BSD License | [PyPI](https://pypi.org/project/colorama/0.4.6/) |
| ezdxf | 1.4.4 | MIT License | [PyPI](https://pypi.org/project/ezdxf/1.4.4/) |
| fonttools | 4.58.1 | MIT | [PyPI](https://pypi.org/project/fonttools/4.58.1/) |
| idna | 3.10 | BSD License | [PyPI](https://pypi.org/project/idna/3.10/) |
| imageio | 2.37.0 | BSD-2-Clause | [PyPI](https://pypi.org/project/imageio/2.37.0/) |
| iniconfig | 2.1.0 | MIT | [PyPI](https://pypi.org/project/iniconfig/2.1.0/) |
| lazy-loader | 0.6 | BSD-3-Clause | [PyPI](https://pypi.org/project/lazy-loader/0.6/) |
| networkx | 3.3 | BSD License | [PyPI](https://pypi.org/project/networkx/3.3/) |
| numpy | 2.2.6 | BSD License | [PyPI](https://pypi.org/project/numpy/2.2.6/) |
| opencv-python-headless | 4.12.0.88 | Apache 2.0 | [PyPI](https://pypi.org/project/opencv-python-headless/4.12.0.88/) |
| packaging | 24.2 | Apache Software License; BSD License | [PyPI](https://pypi.org/project/packaging/24.2/) |
| pillow | 11.2.1 | MIT-CMU | [PyPI](https://pypi.org/project/pillow/11.2.1/) |
| pluggy | 1.6.0 | MIT | [PyPI](https://pypi.org/project/pluggy/1.6.0/) |
| pygments | 2.19.2 | BSD-2-Clause | [PyPI](https://pypi.org/project/pygments/2.19.2/) |
| pyparsing | 3.2.3 | MIT License | [PyPI](https://pypi.org/project/pyparsing/3.2.3/) |
| pypdf | 6.16.2 | BSD-3-Clause | [PyPI](https://pypi.org/project/pypdf/6.16.2/) |
| pytest | 8.4.2 | MIT | [PyPI](https://pypi.org/project/pytest/8.4.2/) |
| reportlab | 4.5.1 | BSD license (see license.txt for details), Copyright (c) 2000-2025, ReportLab Inc. | [PyPI](https://pypi.org/project/reportlab/4.5.1/) |
| requests | 2.32.3 | Apache-2.0 | [PyPI](https://pypi.org/project/requests/2.32.3/) |
| scikit-image | 0.25.2 | BSD License | [PyPI](https://pypi.org/project/scikit-image/0.25.2/) |
| scipy | 1.15.3 | BSD License | [PyPI](https://pypi.org/project/scipy/1.15.3/) |
| shapely | 2.1.2 | BSD 3-Clause | [PyPI](https://pypi.org/project/shapely/2.1.2/) |
| tifffile | 2026.9.20 | BSD-3-Clause | [PyPI](https://pypi.org/project/tifffile/2026.9.20/) |
| typing-extensions | 4.14.0 | PSF-2.0 | [PyPI](https://pypi.org/project/typing-extensions/4.14.0/) |
| urllib3 | 2.4.0 | MIT | [PyPI](https://pypi.org/project/urllib3/2.4.0/) |

License summaries are metadata, not a replacement for the complete original texts. A Python package's main license may differ from licenses of its bundled native components.

## Bundled native libraries and corresponding sources

- **certifi**: The CA bundle is distributed under MPL-2.0. The exact official source distribution URL and SHA256 are recorded in DEPENDENCIES.json; any mirrored source is indexed in third_party_sources/SOURCES.json.
- **fonttools**: LICENSE.external contains additional third-party/font licensing notices and accompanies the main license.
- **numpy**: The wheel license also covers OpenBLAS, LAPACK, GCC runtime material and the GCC Runtime Library Exception. Retain the entire license, including the exception; the Python project's headline license is not the complete native-library notice.
- **opencv-python-headless**: The wheel includes OpenCV and a separately loaded FFmpeg DLL. Preserve both LICENSE.txt and the complete LICENSE-3RD-PARTY.txt. FFmpeg corresponding source/build evidence is supplied under third_party_sources in the offline archive; this is not an MIT-only binary.
- **pillow**: The wheel license includes native image/font library notices (including FreeType and libjpeg-turbo). Preserve its full bundled license, not only the MIT-CMU heading.
- **scipy**: The wheel includes OpenBLAS/LAPACK and GCC runtime notices with the GCC Runtime Library Exception, plus component licenses for pocketfft, ARPACK, Qhull and uarray.
- **shapely**: Includes dynamically linked GEOS (LGPL-2.1) and a Microsoft runtime notice; retain LICENSE_GEOS and LICENSE_win32. GEOS corresponding source/build evidence is in the offline archive's third_party_sources directory.

The offline archive includes `third_party_sources/SOURCES.json` and the source/build materials it indexes, with individual SHA256 hashes. The small source-only skill archive omits these archives and all wheel binaries; obtain the offline archive for the bundled corresponding sources.

GEOS and FFmpeg remain separately supplied libraries under their upstream licenses. This project does not prohibit replacement or modification of those libraries, or reverse engineering for debugging such modifications. Consult the preserved LGPL texts for the applicable terms.

No personal drawing, local account path, API key, model weight or user-installed font is part of this release. Optional recognition services are not dependencies of the offline vector workflow.

## Original license files

### certifi 2025.4.26

- [LICENSE](THIRD_PARTY_LICENSES/certifi-2025.4.26/certifi-2025.4.26.dist-info/licenses/LICENSE)

### charset-normalizer 3.4.2

- [LICENSE](THIRD_PARTY_LICENSES/charset-normalizer-3.4.2/charset_normalizer-3.4.2.dist-info/licenses/LICENSE)

### colorama 0.4.6

- [LICENSE.txt](THIRD_PARTY_LICENSES/colorama-0.4.6/colorama-0.4.6.dist-info/licenses/LICENSE.txt)

### ezdxf 1.4.4

- [LICENSE](THIRD_PARTY_LICENSES/ezdxf-1.4.4/ezdxf-1.4.4.dist-info/licenses/LICENSE)

### fonttools 4.58.1

- [LICENSE](THIRD_PARTY_LICENSES/fonttools-4.58.1/fonttools-4.58.1.dist-info/licenses/LICENSE)
- [LICENSE.external](THIRD_PARTY_LICENSES/fonttools-4.58.1/fonttools-4.58.1.dist-info/licenses/LICENSE.external)

### idna 3.10

- [LICENSE.md](THIRD_PARTY_LICENSES/idna-3.10/idna-3.10.dist-info/LICENSE.md)

### imageio 2.37.0

- [LICENSE](THIRD_PARTY_LICENSES/imageio-2.37.0/imageio-2.37.0.dist-info/LICENSE)

### iniconfig 2.1.0

- [LICENSE](THIRD_PARTY_LICENSES/iniconfig-2.1.0/iniconfig-2.1.0.dist-info/licenses/LICENSE)

### lazy-loader 0.6

- [LICENSE.md](THIRD_PARTY_LICENSES/lazy-loader-0.6/lazy_loader-0.6.dist-info/licenses/LICENSE.md)

### networkx 3.3

- [LICENSE.txt](THIRD_PARTY_LICENSES/networkx-3.3/networkx-3.3.dist-info/LICENSE.txt)

### numpy 2.2.6

- [LICENSE.txt](THIRD_PARTY_LICENSES/numpy-2.2.6/numpy-2.2.6.dist-info/LICENSE.txt)
- [LICENSE.txt](THIRD_PARTY_LICENSES/numpy-2.2.6/numpy/_core/include/numpy/random/LICENSE.txt)
- [LICENSE](THIRD_PARTY_LICENSES/numpy-2.2.6/numpy/ma/LICENSE)
- [LICENSE.md](THIRD_PARTY_LICENSES/numpy-2.2.6/numpy/random/LICENSE.md)

### opencv-python-headless 4.12.0.88

- [LICENSE-3RD-PARTY.txt](THIRD_PARTY_LICENSES/opencv-python-headless-4.12.0.88/cv2/LICENSE-3RD-PARTY.txt)
- [LICENSE.txt](THIRD_PARTY_LICENSES/opencv-python-headless-4.12.0.88/cv2/LICENSE.txt)
- [LICENSE-3RD-PARTY.txt](THIRD_PARTY_LICENSES/opencv-python-headless-4.12.0.88/opencv_python_headless-4.12.0.88.dist-info/LICENSE-3RD-PARTY.txt)
- [LICENSE.txt](THIRD_PARTY_LICENSES/opencv-python-headless-4.12.0.88/opencv_python_headless-4.12.0.88.dist-info/LICENSE.txt)

### packaging 24.2

- [LICENSE](THIRD_PARTY_LICENSES/packaging-24.2/packaging-24.2.dist-info/LICENSE)
- [LICENSE.APACHE](THIRD_PARTY_LICENSES/packaging-24.2/packaging-24.2.dist-info/LICENSE.APACHE)
- [LICENSE.BSD](THIRD_PARTY_LICENSES/packaging-24.2/packaging-24.2.dist-info/LICENSE.BSD)

### pillow 11.2.1

- [LICENSE](THIRD_PARTY_LICENSES/pillow-11.2.1/pillow-11.2.1.dist-info/licenses/LICENSE)

### pluggy 1.6.0

- [LICENSE](THIRD_PARTY_LICENSES/pluggy-1.6.0/pluggy-1.6.0.dist-info/licenses/LICENSE)

### pygments 2.19.2

- [AUTHORS](THIRD_PARTY_LICENSES/pygments-2.19.2/pygments-2.19.2.dist-info/licenses/AUTHORS)
- [LICENSE](THIRD_PARTY_LICENSES/pygments-2.19.2/pygments-2.19.2.dist-info/licenses/LICENSE)

### pyparsing 3.2.3

- [LICENSE](THIRD_PARTY_LICENSES/pyparsing-3.2.3/pyparsing-3.2.3.dist-info/LICENSE)

### pypdf 6.16.2

- [LICENSE](THIRD_PARTY_LICENSES/pypdf-6.16.2/pypdf-6.16.2.dist-info/licenses/LICENSE)

### pytest 8.4.2

- [AUTHORS](THIRD_PARTY_LICENSES/pytest-8.4.2/pytest-8.4.2.dist-info/licenses/AUTHORS)
- [LICENSE](THIRD_PARTY_LICENSES/pytest-8.4.2/pytest-8.4.2.dist-info/licenses/LICENSE)

### reportlab 4.5.1

- [LICENSE](THIRD_PARTY_LICENSES/reportlab-4.5.1/reportlab-4.5.1.dist-info/licenses/LICENSE)

### requests 2.32.3

- [LICENSE](THIRD_PARTY_LICENSES/requests-2.32.3/requests-2.32.3.dist-info/LICENSE)

### scikit-image 0.25.2

- [LICENSE.txt](THIRD_PARTY_LICENSES/scikit-image-0.25.2/scikit_image-0.25.2.dist-info/LICENSE.txt)

### scipy 1.15.3

- [LICENSE.txt](THIRD_PARTY_LICENSES/scipy-1.15.3/scipy-1.15.3.dist-info/LICENSE.txt)
- [LICENSE](THIRD_PARTY_LICENSES/scipy-1.15.3/scipy/_lib/_uarray/LICENSE)
- [LICENSE.md](THIRD_PARTY_LICENSES/scipy-1.15.3/scipy/fft/_pocketfft/LICENSE.md)
- [COPYING](THIRD_PARTY_LICENSES/scipy-1.15.3/scipy/sparse/linalg/_eigen/arpack/COPYING)
- [COPYING.txt](THIRD_PARTY_LICENSES/scipy-1.15.3/scipy/spatial/qhull_src/COPYING.txt)

### shapely 2.1.2

- [LICENSE.txt](THIRD_PARTY_LICENSES/shapely-2.1.2/shapely-2.1.2.dist-info/licenses/LICENSE.txt)
- [LICENSE_GEOS](THIRD_PARTY_LICENSES/shapely-2.1.2/shapely-2.1.2.dist-info/licenses/LICENSE_GEOS)
- [LICENSE_win32](THIRD_PARTY_LICENSES/shapely-2.1.2/shapely-2.1.2.dist-info/licenses/LICENSE_win32)

### tifffile 2026.9.20

- [LICENSE](THIRD_PARTY_LICENSES/tifffile-2026.9.20/tifffile-2026.9.20.dist-info/licenses/LICENSE)

### typing-extensions 4.14.0

- [LICENSE](THIRD_PARTY_LICENSES/typing-extensions-4.14.0/typing_extensions-4.14.0.dist-info/licenses/LICENSE)

### urllib3 2.4.0

- [LICENSE.txt](THIRD_PARTY_LICENSES/urllib3-2.4.0/urllib3-2.4.0.dist-info/licenses/LICENSE.txt)
