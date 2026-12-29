# ZeroPy Project

<a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/License-GPL--3.0-orange.svg"></a>
<img alt="Python" src="https://img.shields.io/badge/Python-3.12+-FFD43B?logo=python&logoColor=3776AB">
<img alt="Platform" src="https://img.shields.io/badge/Windows-Planned-0078D6?logo=windows&logoColor=white">
<img alt="Linux" src="https://img.shields.io/badge/Linux-Arch_Tested-1793D1?logo=arch-linux&logoColor=white">
<img alt="Status" src="https://img.shields.io/badge/Status-In_Development-E65100">

<p align="center">
  <img src="docs/resources/ZeroPy-logo.png" alt="ZeroPy Logo" width="800">
</p>

---

## Documentation languages

Documentation for this project (including README.md) is provided in two languages:
- English version (this is the main one)
- Russian version — [*Click to go*](docs/README-ru.md)

---

## The Swiss Army Knife for Python Reverse Engineering

ZeroPy is a toolkit for analyzing, unpacking, and reconstructing Python-based software. It brings multiple extraction and decompilation engines together behind a unified CLI and interactive CUI workflow.

> [!WARNING]
> **This project is still under active development (v0.1.4).**
> Many features are incomplete or subject to change, and stability is not guaranteed. The author takes **no responsibility** if something breaks, fails to work as expected, or causes unexpected behavior while running this software. Use it at your own risk (and preferably in an isolated environment when analyzing unknown binaries).

---

### Key Features
* **Multi-Engine Decompilation:** `PyLingual` (external auto-installer, Python 3.6–3.15 config), `pycdc` (optional C++ binary), `decompyle3` (optional), `uncompyle6` (legacy 1.5–3.8), and built-in `xdis` disassembly fallback (`disasm`).
* **Executable Extraction:** Support for `PyInstaller` (`pyinstxtractor-ng` / `pyinstxtractor`), `cx_Freeze` (`library.zip`), `py2exe` (embedded zip payloads), plus informative `Nuitka` detection.
* **File Analysis:** Python version detection across PE, ELF, `.pyc` (1.5–3.15), `.pyd` (PEP 3149), and `.py` files, along with `PyInstaller`, `Cython`, packer, and `PyArmor` detection.
* **CLI & Interactive CUI:** Compact console UI with `Analyze File`, `Decompile Bytecode`, `Extract Executable`, `Model Manager`, `Updates`, and `Settings` tabs (with `Deobfuscation` and `LLM Assistant` planned).
* **Cross-Platform Vision:** Native support for both Linux and Windows environments (in progress).

---

## Trying ZeroPy from Source

> [!NOTE]
> At the moment, ZeroPy is developed and tested **exclusively on Arch Linux** (rolling release) with **Python 3.12**. Running on other Linux distributions, macOS, or Windows has not been tested yet.

If you want to **try** running the current development version from source:

```bash
git clone https://github.com/Kyreesemm/ZeroPy.git
cd ZeroPy

python3.12 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
```

To fetch the external **PyLingual** runtime and check available engines:

```bash
python -m zeropy pylingual install
python -m zeropy engines
```

Launch the interactive CUI or check CLI commands:

```bash
python -m zeropy cui
python -m zeropy --help
```

*(Optionally, download PyLingual ML models for a specific Python version with `python -m zeropy models download 3.12`, or manage them inside the CUI Model Manager.)*

**Compatibility & Notes:**
* **Optional Engines:** `pycdc` (e.g., an updated fork like `zrsx/pycdc`) and `decompyle3` are detected automatically if installed in your `PATH` / environment (or `sources/pycdc/` for `pycdc`).
* **No Guarantees:** This is an early development build (`v0.1.4`), not a finished release. See [CHANGELOG.md](CHANGELOG.md) for recent changes.

---

## License and Credits

Licensed under the **GPL-3.0 License**.

ZeroPy incorporates, wraps, or integrates with the following open-source projects:
* [PyLingual](https://github.com/syssec-utd/pylingual) — neural Python bytecode decompiler (downloaded separately)
* [pyinstxtractor-ng](https://github.com/pyinstxtractor/pyinstxtractor-ng) — PyInstaller archive extractor using `xdis`
* [pyinstxtractor](https://github.com/extremecoders-re/pyinstxtractor) — classic PyInstaller archive extractor
* [xdis](https://github.com/rocky/python-xdis) — cross-version Python bytecode disassembler and loader
* [uncompyle6](https://github.com/rocky/python-uncompyle6) — classic Python bytecode decompiler (Python 1.5–3.8)
* [decompyle3](https://github.com/rocky/python-decompile3) — Python 3.7–3.8 bytecode decompiler (optional)
* [Decompyle++ (`pycdc`)](https://github.com/zrax/pycdc) (and active community forks such as [zrsx/pycdc](https://github.com/zrsx/pycdc)) — C++ Python bytecode decompiler (optional)
