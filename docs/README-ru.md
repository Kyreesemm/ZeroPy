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

## «Швейцарский нож» для реверс-инжиниринга Python

ZeroPy — это комплексный набор инструментов, предназначенный для глубокого анализа и восстановления программного обеспечения на базе Python. Проект объединяет продвинутую логику декомпиляции и распаковки в единую среду для специалистов по информационной безопасности.

### Основные возможности
* **Автоматическая распаковка:** Интегрированная поддержка pyinstxtractor и pyinstxtractor-ng.
* **Продвинутая декомпиляция:** Использование модифицированной логики PyLingual для высокоточного восстановления исходного кода.
* **Кроссплатформенность:** Нативная поддержка сред Linux и Windows (в процессе).
* **Профессиональный интерфейс:** Продуманный CUI, ориентированный на эффективность и четкость работы.

---

## Статус проекта: Ранняя разработка (v0.1.3)

> [!IMPORTANT]
> Данный репозиторий находится на стадии ранней разработки.

**Среда разработки:**
На данный момент проект разрабатывается и тестируется исключительно на **Arch Linux** (актуальные обновления). Все тесты проводятся путем запуска напрямую из исходного кода.

**Заметки о совместимости:**
* **Windows:** Поддержка Windows запланирована, но на данной ОС тестирование еще не проводилось.
* **Самостоятельный запуск:** Вы можете попробовать запустить проект из исходников самостоятельно, если обладаете соответствующими навыками, однако стабильность и работоспособность на данном этапе не гарантируются.

---

## Лицензия и благодарности

Распространяется под лицензией **GPL-3.0**.

ZeroPy использует и модифицирует логику следующих проектов:
* [pyinstxtractor](https://github.com/extremecoders-re/pyinstxtractor)
* [pyinstxtractor-ng](https://github.com/pyinstxtractor/pyinstxtractor-ng)
* [PyLingual](https://github.com/syssec-utd/pylingual)