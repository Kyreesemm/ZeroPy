# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import struct
import os
import re
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum


class FileType(Enum):
    PE_EXECUTABLE = "PE Executable (Windows)"
    ELF_EXECUTABLE = "ELF Executable (Linux)"
    PYTHON_BYTECODE = "Python Bytecode (.pyc)"
    PYTHON_EXTENSION = "Python Extension (.pyd)"
    PYTHON_SOURCE = "Python Source (.py)"
    PYTHON_ARCHIVE = "Python Archive"
    UNKNOWN = "Unknown"


def detect_file_type(file_path: Path) -> FileType:
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # check extension first for .py and .pyd
    if file_path.suffix.lower() == '.py':
        return FileType.PYTHON_SOURCE
    elif file_path.suffix.lower() == '.pyd':
        return FileType.PYTHON_EXTENSION

    with open(file_path, 'rb') as f:
        magic = f.read(4)

    # PE executable (Windows) - also covers .pyd files without extension
    if magic[:2] == b'MZ':
        if file_path.suffix.lower() in ['.pyd', '.dll']:
            return FileType.PYTHON_EXTENSION
        return FileType.PE_EXECUTABLE

    # ELF executable (Linux)
    if magic[:4] == b'\x7fELF':
        return FileType.ELF_EXECUTABLE

    # Python bytecode (.pyc)
    if _is_python_bytecode(magic):
        return FileType.PYTHON_BYTECODE

    # check for PyInstaller archive
    if _is_pyinstaller_archive(file_path):
        return FileType.PYTHON_ARCHIVE

    return FileType.UNKNOWN


def _is_python_bytecode(magic: bytes) -> bool:
    return get_python_version_from_magic(magic) is not None


def _is_pyinstaller_archive(file_path: Path) -> bool:
    try:
        with open(file_path, 'rb') as f:
            data = f.read()
            # PyInstaller uses "MEI" marker
            return b'MEI\x0c\x0b\x0a\x0b\x0e' in data or b'python' in data.lower()
    except Exception:
        return False


def get_python_version_from_magic(magic: bytes) -> Optional[str]:
    """
    Extract Python version from bytecode magic number.

    Args:
        magic: First 4 bytes of .pyc file

    Returns:
        Python version string or None if unknown
    """
    if len(magic) < 2:
        return None

    magic_to_version = {
        b'\x52\x0e': '3.15',   # 3666
        b'\x2b\x0e': '3.14',   # 3627
        b'\xf3\x0d': '3.13',   # 3571
        b'\xcb\x0d': '3.12',   # 3531
        b'\xa7\x0d': '3.11',   # 3495
        b'\x61\x0d': '3.10',   # 3425
        b'\x1b\x0d': '3.9',
        b'\x16\x0d': '3.8',
        b'\x42\x0d': '3.7',
        b'\x17\x0d': '3.5',
        b'\xee\x0c': '3.4',
        b'\x9e\x0d': '3.3',
        b'\x6c\x0d': '3.2',
        b'\x4f\x0d': '3.1',
        b'\x33\x0d': '3.6/3.0',
        # python 1.5 - 2.7 magic numbers
        b'\x03\xf3': '2.7',    # 62211 (cpython 2.7)
        b'\xf3\x03': '2.7',    # 0x03f3 alternate byte order
        b'\xd1\xf2': '2.6',    # 62161
        b'\xb3\xf2': '2.5',    # 62131
        b'\x6d\xf2': '2.4',    # 62061
        b'\x45\xf2': '2.3',    # 62021
        b'\x3b\xf2': '2.3',    # 62011 (2.3a0)
        b'\x2d\xed': '2.2',    # 60717
        b'\xed\xf1': '2.2',    # 61933
        b'\x2a\xeb': '2.1',    # 60202
        b'\x87\xc6': '2.0',    # 50823
        b'\xc6\x87': '2.0',    # alternate byte order
        b'\xfc\xc4': '1.6',    # 50428
        b'\xc4\xc4': '1.6',    # 50372
        b'\x99\x4e': '1.5',    # 20121
    }
    exact = magic_to_version.get(magic[:2])
    if exact is not None:
        return exact

    # fallback to CPython magic ranges for pre-release 3.13-3.15 builds
    magic_int = struct.unpack('<H', magic[:2])[0]
    if 3550 <= magic_int <= 3599:
        return '3.13'
    if 3600 <= magic_int <= 3649:
        return '3.14'
    if 3650 <= magic_int <= 3699:
        return '3.15'
    return None


def get_file_metadata(file_path: Path) -> Dict[str, Any]:
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    stat = file_path.stat()
    metadata = {
        'name': file_path.name,
        'path': str(file_path.parent),
        'size': stat.st_size,
        'size_human': _format_size(stat.st_size),
        'created': datetime.fromtimestamp(stat.st_ctime).strftime('%Y-%m-%d %H:%M:%S'),
        'modified': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
        'type': detect_file_type(file_path),
    }

    # add type-specific metadata
    file_type = metadata['type']

    if file_type == FileType.PE_EXECUTABLE:
        metadata.update(_analyze_pe_file(file_path))
    elif file_type == FileType.ELF_EXECUTABLE:
        metadata.update(_analyze_elf_file(file_path))
    elif file_type == FileType.PYTHON_BYTECODE:
        metadata.update(_analyze_pyc_file(file_path))
    elif file_type == FileType.PYTHON_EXTENSION:
        metadata.update(_analyze_pyd_file(file_path))
    elif file_type == FileType.PYTHON_SOURCE:
        metadata.update(_analyze_py_file(file_path))

    return metadata


def _format_size(size: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def _has_pyarmor_markers(data: bytes) -> bool:
    return (
        b'pyarmor_runtime' in data
        or b'__pyarmor__' in data
        or b'PYARMOR' in data
    )


def _analyze_pe_file(file_path: Path) -> Dict[str, Any]:
    info = {}

    try:
        with open(file_path, 'rb') as f:
            # read entire file for string searches
            data = f.read()

            # detect compiler and version
            if b'PyInstaller' in data or b'MEI\x0c\x0b\x0a\x0b\x0e' in data:
                info['compiler'] = 'PyInstaller'
                # try to detect PyInstaller version
                pyinst_version = _extract_pyinstaller_version(data)
                if pyinst_version:
                    info['compiler_version'] = pyinst_version
            # detect Nuitka
            elif b'Nuitka' in data or b'__nuitka__' in data:
                info['compiler'] = 'Nuitka'
            # detect py2exe
            elif b'py2exe' in data:
                info['compiler'] = 'py2exe'
            # detect cx_Freeze
            elif b'cx_Freeze' in data:
                info['compiler'] = 'cx_Freeze'
            else:
                info['compiler'] = 'Unknown'

            # detect python version from dll imports
            python_version = _extract_python_version_from_pe(data)
            if python_version:
                info['python_version'] = python_version

            # detect pyarmor obfuscation
            if _has_pyarmor_markers(data):
                info['obfuscator'] = 'PyArmor'

            # detect common packers
            if b'UPX' in data[:1024]:
                info['packer'] = 'UPX'
            elif b'MPRESS' in data[:1024]:
                info['packer'] = 'MPRESS'
            elif b'PECompact' in data[:1024]:
                info['packer'] = 'PECompact'
            else:
                # check entropy to detect compression
                entropy = _calculate_entropy(data[:min(8192, len(data))])
                if entropy > 7.2:
                    info['packer'] = 'Likely packed/compressed'
                else:
                    info['packer'] = 'None detected'

            # try to detect architecture from PE header
            try:
                if len(data) > 0x3c + 4:
                    pe_offset = struct.unpack('<I', data[0x3c:0x3c+4])[0]
                    if pe_offset < len(data) - 6:
                        # read machine type from COFF header (PE signature + 4 bytes)
                        machine = struct.unpack('<H', data[pe_offset+4:pe_offset+6])[0]

                        if machine == 0x014c:
                            info['architecture'] = 'x86 (32-bit)'
                        elif machine == 0x8664:
                            info['architecture'] = 'x64 (64-bit)'
                        elif machine == 0x01c4:
                            info['architecture'] = 'ARM'
                        else:
                            info['architecture'] = f'Unknown (0x{machine:04x})'
                    else:
                        info['architecture'] = 'Unknown'
                else:
                    info['architecture'] = 'Unknown'
            except Exception:
                info['architecture'] = 'Unknown'

    except Exception as e:
        info['compiler'] = 'Error analyzing'
        info['packer'] = 'Error analyzing'
        info['architecture'] = 'Unknown'

    return info


def _analyze_elf_file(file_path: Path) -> Dict[str, Any]:
    info = {}

    try:
        with open(file_path, 'rb') as f:
            data = f.read()

            # detect compiler
            if b'PyInstaller' in data or b'MEI\x0c\x0b\x0a\x0b\x0e' in data:
                info['compiler'] = 'PyInstaller'
                # try to detect PyInstaller version
                pyinst_version = _extract_pyinstaller_version(data)
                if pyinst_version:
                    info['compiler_version'] = pyinst_version
            # detect Nuitka
            elif b'Nuitka' in data or b'__nuitka__' in data:
                info['compiler'] = 'Nuitka'
            else:
                info['compiler'] = 'Unknown'

            # detect python version from shared library dependencies
            python_version = _extract_python_version_from_elf(data)
            if python_version:
                info['python_version'] = python_version

            # detect pyarmor obfuscation
            if _has_pyarmor_markers(data):
                info['obfuscator'] = 'PyArmor'

            # detect UPX packer
            if b'UPX!' in data[:1024]:
                info['packer'] = 'UPX'
            else:
                entropy = _calculate_entropy(data[:min(8192, len(data))])
                if entropy > 7.2:
                    info['packer'] = 'Likely packed/compressed'
                else:
                    info['packer'] = 'None detected'

            # detect architecture from ELF header
            f.seek(4)
            ei_class = f.read(1)[0]
            if ei_class == 1:
                info['architecture'] = 'x86 (32-bit)'
            elif ei_class == 2:
                info['architecture'] = 'x64 (64-bit)'
            else:
                info['architecture'] = 'Unknown'

    except Exception as e:
        info['compiler'] = 'Error analyzing'
        info['packer'] = 'Error analyzing'
        info['architecture'] = 'Unknown'

    return info


def _analyze_pyc_file(file_path: Path) -> Dict[str, Any]:
    info = {}

    try:
        with open(file_path, 'rb') as f:
            data = f.read()

        magic = data[:4]
        python_version = get_python_version_from_magic(magic)
        info['python_version'] = python_version if python_version else 'Unknown'

        # read timestamp (bytes 4-8 in older formats, or 8-12 in newer)
        timestamp_bytes = data[4:8]
        if len(timestamp_bytes) == 4:
            try:
                timestamp = struct.unpack('<I', timestamp_bytes)[0]
                if timestamp > 0 and timestamp < 2**31:
                    compiled_date = datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
                    info['compiled'] = compiled_date
            except Exception:
                info['compiled'] = 'Unknown'

        # detect pyarmor obfuscation
        if _has_pyarmor_markers(data):
            info['obfuscator'] = 'PyArmor'

    except Exception:
        info['python_version'] = 'Error analyzing'

    return info


def _analyze_pyd_file(file_path: Path) -> Dict[str, Any]:
    info = {}

    try:
        with open(file_path, 'rb') as f:
            data = f.read()

        # .pyd is essentially a dll, so analyze as pe
        if data[:2] == b'MZ':
            pe_info = _analyze_pe_file(file_path)
            info.update(pe_info)

        # try to extract version from filename (pep 3149)
        # pattern: name.cp<major><minor>-<platform>.pyd
        filename = file_path.name
        match = re.search(r'\.cp(\d)(\d+)-', filename)
        if match:
            major = match.group(1)
            minor = match.group(2)
            info['python_version'] = f"{major}.{minor}"
        elif 'python_version' not in info and data[:2] == b'MZ':
            # if pe analysis did not find python version, try exports
            if b'PyInit_' in data:
                info['python_version'] = '3.x'
            elif b'init' in data and b'Py_' in data:
                info['python_version'] = '2.x'
            else:
                info['python_version'] = 'Unknown'

        # detect cython markers
        if b'__pyx_' in data or b'Cython' in data:
            if info.get('compiler') in (None, 'Unknown'):
                info['compiler'] = 'Cython'

    except Exception:
        info['python_version'] = 'Error analyzing'

    return info


def _analyze_py_file(file_path: Path) -> Dict[str, Any]:
    info = {}

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

            # count lines
            lines = content.count('\n') + 1
            info['lines'] = lines

            # detect encoding
            encoding_match = re.search(r'coding[=:]\s*([-\w.]+)', content[:200])
            if encoding_match:
                info['encoding'] = encoding_match.group(1)
            else:
                info['encoding'] = 'utf-8 (default)'

            # heuristic python version detection based on syntax features
            min_version = _detect_python_version_heuristic(content)
            if min_version:
                info['python_version'] = f"{min_version}+ (presumably)"

            # detect pyarmor obfuscation
            if 'pyarmor_runtime' in content or '__pyarmor__' in content or 'PYARMOR' in content:
                info['obfuscator'] = 'PyArmor'

    except Exception as e:
        info['lines'] = 'Error analyzing'

    return info


def _detect_python_version_heuristic(code: str) -> Optional[str]:
    """
    detect minimum Python version based on syntax features
    returns minimum required version or None if only basic syntax
    """
    # check for version-specific features (from newest to oldest)

    # Python 3.13+: copy.replace() for named tuples (hard to detect reliably)

    # Python 3.12+: f-strings with nested quotes of same type
    if re.search(r'f["\'].*f["\'].*["\'].*["\']', code):
        return "3.12"

    # Python 3.11+: Exception Groups (except*)
    if re.search(r'\bexcept\s*\*', code):
        return "3.11"

    # Python 3.10+: match/case statement
    if re.search(r'\bmatch\s+\w+.*:\s*\n\s*case\s+', code, re.MULTILINE):
        return "3.10"

    # Python 3.9+: dict merge operators | and |=
    if re.search(r'\w+\s*\|\s*\w+\s*(?:=|\)|\])', code) or re.search(r'\w+\s*\|=\s*\{', code):
        return "3.9"

    # Python 3.8+: walrus operator :=
    if re.search(r'\w+\s*:=\s*', code):
        return "3.8"

    # Python 3.6+: f-strings
    if re.search(r'f["\']', code):
        return "3.6"

    # Python 3.5+: async/await
    if re.search(r'\basync\s+(def|with|for)\b', code) or re.search(r'\bawait\s+', code):
        return "3.5"

    # If no specific features detected, return None (basic Python 3 syntax)
    return None


def _calculate_entropy(data: bytes) -> float:
    if not data:
        return 0.0

    import math
    entropy = 0.0
    byte_counts = [0] * 256

    for byte in data:
        byte_counts[byte] += 1

    data_len = len(data)
    for count in byte_counts:
        if count == 0:
            continue
        probability = count / data_len
        entropy -= probability * math.log2(probability)

    return entropy


def _extract_python_version_from_pe(data: bytes) -> Optional[str]:
    # Extract Python version from PE file by analyzing DLL imports
    try:
        # Search for pythonXX.dll or pythonXXX.dll patterns
        patterns = [
            (rb'python(\d)(\d+)\.dll', lambda m: f"{m.group(1).decode()}.{m.group(2).decode()}"),
            (rb'python(\d)\.dll', lambda m: f"{m.group(1).decode()}.x"),
        ]

        for pattern, formatter in patterns:
            match = re.search(pattern, data, re.IGNORECASE)
            if match:
                return formatter(match)

        return None
    except Exception:
        return None


def _extract_pyinstaller_version(data: bytes) -> Optional[str]:
    # Extract PyInstaller version from PE file
    try:
        patterns = [
            rb'PyInstaller[:\s]+(\d+\.\d+(?:\.\d+)?)',
            rb'pyinstaller[:\s]+(\d+\.\d+(?:\.\d+)?)',
        ]

        for pattern in patterns:
            match = re.search(pattern, data, re.IGNORECASE)
            if match:
                return match.group(1).decode('ascii', errors='ignore')

        return None
    except Exception:
        return None


def _extract_python_version_from_elf(data: bytes) -> Optional[str]:
    # Extract Python version from ELF file by analyzing shared library dependencies
    try:
        pattern = rb'libpython(\d)\.(\d+)(?:m)?\.so'
        match = re.search(pattern, data)
        if match:
            major = match.group(1).decode()
            minor = match.group(2).decode()
            return f"{major}.{minor}"

        return None
    except Exception:
        return None
