# Corresponding third-party sources

`SOURCES.json` records the official URL, SHA256, component, version, license and version-matching evidence for each retained source archive or build file. It also records the OpenCV FFmpeg DLL hash and matching upstream build commits, and the GEOS version evidence.

The Windows offline release includes every file indexed there. The Git repository and small skill source release include this explanation and the source index; the large upstream archives are omitted from Git. To retrieve missing files from their recorded official URLs and build the release:

```console
python scripts/build_release.py --fetch-sources
```

Run this command from the repository root after populating the pinned `wheelhouse` as described in the main README. Existing source files must match the index. Missing files are downloaded over HTTPS and verified against the pre-recorded SHA256 before use. A mismatch fails the build; downloaded scripts are never executed.

Included source components are GEOS 3.13.1, FFmpeg 4.4.6, the matching OpenCV FFmpeg wrapper and build recipes, libvpx 1.15.2, libaom 3.12.1, OpenH264 1.8.0 headers/source, Shapely 2.1.2 build sources and certifi 2025.4.26 sources. Consult the individual records for precise upstream revisions and licensing.

The source/build records identify the corresponding upstream versions. A byte-for-byte rebuild of the distributed native DLLs has not been performed. These upstream projects retain their original licenses; the skill's MIT license does not replace those terms. Original wheel licenses and notices are preserved separately in `THIRD_PARTY_LICENSES`.
