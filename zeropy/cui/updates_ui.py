# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn
from zeropy.cui.menu import ZeroPyPrompt, ZeroPyConfirm, show_banner, show_section_header


console = Console(highlight=False)


def _get_decompiler_status() -> dict:
    from zeropy.engines.decompiler import DecompilerEngine

    engine = DecompilerEngine()
    if hasattr(engine, "get_available_engines"):
        return engine.get_available_engines()

    # fallback if older engine interface is loaded
    return {
        "pylingual": {
            "available": engine.pylingual_path is not None,
            "versions": "3.6 - 3.13",
            "detail": str(engine.pylingual_path) if engine.pylingual_path else "not installed",
        },
        "uncompyle6": {
            "available": bool(getattr(engine, "uncompyle6_available", False)),
            "versions": "2.7 - 3.8",
            "detail": "cli binary" if getattr(engine, "uncompyle6_available", False) else "not installed",
        },
    }


def _get_extractor_status() -> dict:
    from zeropy.engines.extractor import ExtractorEngine

    engine = ExtractorEngine()
    if hasattr(engine, "get_available_extractors"):
        return engine.get_available_extractors()

    # fallback if older extractor interface is loaded
    return {
        "pyinstxtractor": {
            "available": engine.extractor_path is not None,
            "detail": str(engine.extractor_path) if engine.extractor_path else "not installed",
        },
    }


def mode_updates():
    from zeropy.engines.model_manager import get_model_manager
    from zeropy.engines.pylingual_installer import (
        get_pylingual_installer,
        PYLINGUAL_TAG,
        PYLINGUAL_COMMIT,
    )

    manager = get_model_manager()
    installer = get_pylingual_installer()

    while True:
        console.clear()
        show_banner()
        show_section_header("Updates")

        # pylingual engine status panel
        installed = installer.is_installed()
        pyl_info = installer.get_installed_info()

        pyl_table = Table(show_header=False, box=None, padding=(0, 2))
        pyl_table.add_column("Property", style="#FFD700 bold", no_wrap=True)
        pyl_table.add_column("Value", style="white")

        pyl_table.add_row(
            "Status",
            "[green]Installed[/green]" if installed else "[red]Not installed[/red]",
        )
        pyl_table.add_row(
            "Pinned Release",
            f"{PYLINGUAL_TAG} ({PYLINGUAL_COMMIT[:10]})",
        )

        if pyl_info:
            inst_tag = pyl_info.get("tag") or "custom"
            inst_commit = str(pyl_info.get("commit", ""))[:10]
            release_str = f"{inst_tag} ({inst_commit})" if inst_commit else inst_tag
            pyl_table.add_row("Installed Release", release_str)
            pyl_table.add_row(
                "Update Available",
                "[yellow]Yes[/yellow]" if installer.needs_update() else "[green]No[/green]",
            )
        elif installed:
            pyl_table.add_row("Installed Release", "[yellow]local (no metadata)[/yellow]")
            pyl_table.add_row("Update Available", "[yellow]Recommended (sync metadata)[/yellow]")
        else:
            pyl_table.add_row("Installed Release", "[dim]—[/dim]")

        pyl_table.add_row("Install Directory", f"[dim]{installer.install_dir}[/dim]")

        console.print()
        console.print(Panel(pyl_table, title="[bold]PyLingual Engine[/bold]", border_style="#FFA500"))

        # installed engines and tools table
        engines_table = Table(show_header=True, box=None, padding=(0, 2))
        engines_table.add_column("Component", style="#FFD700 bold", no_wrap=True)
        engines_table.add_column("Type", style="dim", no_wrap=True)
        engines_table.add_column("Status", style="white", no_wrap=True)
        engines_table.add_column("Versions / Detail", style="white")

        for name, info in _get_decompiler_status().items():
            status = "[green]Available[/green]" if info.get("available") else "[dim]Not installed[/dim]"
            versions = info.get("versions", "")
            detail = info.get("detail", "")
            if versions and detail:
                extra = f"{versions} [dim]({detail})[/dim]"
            else:
                extra = versions or detail or "[dim]—[/dim]"
            engines_table.add_row(name, "Decompiler", status, extra)

        for name, info in _get_extractor_status().items():
            status = "[green]Available[/green]" if info.get("available") else "[dim]Not installed[/dim]"
            detail = info.get("detail", "") or "[dim]—[/dim]"
            engines_table.add_row(name, "Extractor", status, detail)

        console.print()
        console.print(Panel(engines_table, title="[bold]Installed Engines & Tools[/bold]", border_style="#FFA500"))

        # actions menu
        actions_table = Table(show_header=False, box=None, padding=(0, 2))
        actions_table.add_column("Option", style="#FFD700 bold")
        actions_table.add_column("Description", style="white")
        actions_table.add_row("1", "Install / Update PyLingual")
        actions_table.add_row("2", "Refresh status")
        actions_table.add_row("0", "Back to main menu")

        console.print()
        console.print(Panel(actions_table, title="[bold]Actions[/bold]", border_style="#FFA500"))

        choice = ZeroPyPrompt.ask(
            "\n[bold #FFD700]Select action[/bold #FFD700]",
            choices=["0", "1", "2"],
            default="1",
            show_choices=False,
            console=console,
        )

        if choice == "0":
            break
        elif choice == "1":
            install_pylingual_ui(installer, manager)
        elif choice == "2":
            manager._invalidate_cache()
            continue


def install_pylingual_ui(installer, manager):
    from zeropy.engines.pylingual_installer import PYLINGUAL_TAG, PYLINGUAL_COMMIT

    show_section_header("Install / Update PyLingual")

    console.print(f"\n[#FFD700]Target release:[/#FFD700] {PYLINGUAL_TAG} ({PYLINGUAL_COMMIT[:10]})")
    console.print(f"[#FFD700]Install directory:[/#FFD700] {installer.install_dir}")

    if not ZeroPyConfirm.ask(
        "\n[#FFD700]Download and install PyLingual?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]",
        default=True,
        console=console,
    ):
        console.print("[#FFD700]Cancelled[/#FFD700]")
        console.print()
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    console.print()
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40, style="#FFD700", complete_style="#FFD700", finished_style="green"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
        transient=False,
        refresh_per_second=6,
    ) as progress:
        task = progress.add_task("  PyLingual", total=100)

        def on_progress(current, total, desc):
            progress.update(task, completed=current, total=total, description=f"  {desc}")

        success = installer.install(progress_callback=on_progress, force=True)
        if success:
            progress.update(task, completed=100, description="  [green]✓[/green] PyLingual ready")
        else:
            progress.update(task, completed=0, description="  [red]✗[/red] PyLingual install failed")

    manager._invalidate_cache()
    if success:
        console.print("\n[bold green]✓ PyLingual installed successfully![/bold green]")
    else:
        console.print("\n[bold red]✗ PyLingual installation failed[/bold red]")
    console.print()
    console.input("[dim]Press Enter to continue...[/dim]")
