# Проект ZeroPy

<a href="LICENSE"><img alt="Лицензия" src="https://img.shields.io/badge/License-GPL--3.0-orange.svg"></a>
<img alt="Python" src="https://img.shields.io/badge/Python-3.12+-FFD43B?logo=python&logoColor=3776AB">
<img alt="Платформа" src="https://img.shields.io/badge/Windows-Planned-0078D6?logo=windows&logoColor=white">
<img alt="Linux" src="https://img.shields.io/badge/Linux-Arch_Tested-1793D1?logo=arch-linux&logoColor=white">
<img alt="Статус" src="https://img.shields.io/badge/Status-In_Development-E65100">

<p align="center">
  <img src="resources/ZeroPy-logo.png" alt="ZeroPy Logo" width="800">
</p>

---

## Языки документации

Документация по этому проекту (включая README.md) представлена на двух языках:
- Английская версия — [*Клик для перехода*](../README.md)
- Русская версия (текущая)

---

## «Швейцарский нож» для реверс-инжиниринга Python

ZeroPy — это набор инструментов для анализа, распаковки и восстановления программного обеспечения на базе Python. Проект объединяет несколько движков распаковки и декомпиляции в единый CLI и интерактивный CUI.

> [!WARNING]
> **Проект всё ещё находится в активной разработке (v0.1.4).**
> Многие функции ещё не завершены или могут меняться, стабильность не гарантируется. Автор **не несёт никакой ответственности**, если у вас что-то не заработает, сломается или поведёт себя неожиданно. Используйте проект на свой страх и риск (при анализе неизвестных файлов рекомендуется изолированная среда).

---

### Основные возможности
* **Несколько движков декомпиляции:** `PyLingual` (внешний автоустановщик, конфиг под Python 3.6–3.15), `pycdc` (опциональный C++-бинарник), `decompyle3` (опционально), `uncompyle6` (legacy 1.5–3.8) и встроенный fallback-дизассемблер `disasm` на базе `xdis`.
* **Распаковка исполняемых файлов:** поддержка `PyInstaller` (`pyinstxtractor-ng` / `pyinstxtractor`), `cx_Freeze` (`library.zip`), `py2exe` (встроенные zip-архивы), а также информативная диагностика `Nuitka`.
* **Анализ файлов:** определение версии Python из PE, ELF, `.pyc` (1.5–3.15), `.pyd` (PEP 3149) и `.py`, а также определение `PyInstaller`, `Cython`, упаковщиков и `PyArmor`.
* **CLI и интерактивный CUI:** компактный консольный интерфейс с вкладками `Analyze File`, `Decompile Bytecode`, `Extract Executable`, `Model Manager`, `Updates` и `Settings` (пункты `Deobfuscation` и `LLM Assistant` в планах).
* **Кроссплатформенность:** нативная поддержка сред Linux и Windows (в процессе).

---

## Как попробовать запустить из исходников

> [!NOTE]
> На данный момент проект разрабатывается и проверяется **исключительно на Arch Linux** (актуальные обновления) с **Python 3.12**. Работа на других дистрибутивах Linux, macOS и Windows пока не тестировалась.

Если вы хотите **попробовать** запустить текущую версию из исходного кода:

```bash
git clone https://github.com/Kyreesemm/ZeroPy.git
cd ZeroPy

python3.12 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
```

Чтобы скачать внешний движок **PyLingual** и проверить доступные инструменты:

```bash
python -m zeropy pylingual install
python -m zeropy engines
```

Запуск интерактивного CUI или просмотр команд CLI:

```bash
python -m zeropy cui
python -m zeropy --help
```

*(Опционально: скачать ML-модели PyLingual для нужной версии Python можно командой `python -m zeropy models download 3.12` либо через Model Manager в CUI.)*

**Примечания о совместимости:**
* **Опциональные движки:** `pycdc` (например, активный форк `zrsx/pycdc`) и `decompyle3` подхватываются автоматически, если установлены в `PATH` / окружении (или в `sources/pycdc/` для `pycdc`).
* **Без гарантий:** это ранняя версия в разработке (`v0.1.4`), а не финальный релиз. Список изменений смотрите в [CHANGELOG.md](../CHANGELOG.md).

---

## Лицензия и благодарности

Распространяется под лицензией **GPL-3.0**.

ZeroPy использует, оборачивает или интегрируется со следующими проектами с открытым исходным кодом:
* [PyLingual](https://github.com/syssec-utd/pylingual) — нейросетевой декомпилятор байткода Python (скачивается отдельно)
* [pyinstxtractor-ng](https://github.com/pyinstxtractor/pyinstxtractor-ng) — распаковщик архивов PyInstaller на базе `xdis`
* [pyinstxtractor](https://github.com/extremecoders-re/pyinstxtractor) — классический распаковщик архивов PyInstaller
* [xdis](https://github.com/rocky/python-xdis) — кросс-версионный дизассемблер и загрузчик байткода Python
* [uncompyle6](https://github.com/rocky/python-uncompyle6) — классический декомпилятор байткода Python (1.5–3.8)
* [decompyle3](https://github.com/rocky/python-decompile3) — декомпилятор байткода Python 3.7–3.8 (опционально)
* [Decompyle++ (`pycdc`)](https://github.com/zrax/pycdc) (и активные форки сообщества, например [zrsx/pycdc](https://github.com/zrsx/pycdc)) — C++-декомпилятор байткода Python (опционально)
