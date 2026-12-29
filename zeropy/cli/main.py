# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import click
from pathlib import Path
from rich.console import Console
from zeropy import __version__
from zeropy.utils.logger import setup_logger, get_logger
from zeropy.utils.file_detector import detect_file_type, FileType


console = Console()
logger = get_logger()


@click.group()
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.option('--log-file', type=click.Path(), help='Log to file')
@click.version_option(version=__version__, prog_name='ZeroPy')
def cli(verbose: bool, log_file: str):
    """ZeroPy - Swiss Army Knife for Python Reverse Engineering"""
    import logging
    level = logging.DEBUG if verbose else logging.INFO
    log_path = Path(log_file) if log_file else None
    setup_logger(level=level, log_file=log_path)


@cli.command()
@click.argument('target', type=click.Path(exists=True))
@click.option('--engine', '-e',
              type=click.Choice(['auto', 'pylingual', 'pycdc', 'decompyle3', 'uncompyle6', 'disasm']),
              default='auto', help='Decompiler engine to use')
@click.option('--output', '-o', type=click.Path(), help='Output file path')
def decompile(target: str, engine: str, output: str):
    target_path = Path(target)
    logger.info(f"[bold cyan]Decompiling:[/bold cyan] {target_path}")

    file_type = detect_file_type(target_path)
    logger.info(f"Detected file type: {file_type.value}")

    if file_type == FileType.PYTHON_BYTECODE:
        from zeropy.engines.decompiler import decompile_bytecode
        output_path = Path(output) if output else target_path.parent / f"{target_path.stem}_decompiled.py"
        if decompile_bytecode(target_path, output_path, engine):
            console.print(f"[green]✓[/green] Decompiled to: {output_path}")
        else:
            console.print("[red]✗[/red] Decompilation failed")
            raise SystemExit(1)
    else:
        console.print(f"[red]✗[/red] File type {file_type.value} is not bytecode. Use 'extract' first.")


@cli.command()
@click.argument('target', type=click.Path(exists=True))
@click.option('--output', '-o', type=click.Path(), help='Output directory')
def extract(target: str, output: str):
    target_path = Path(target)
    logger.info(f"[bold cyan]Extracting:[/bold cyan] {target_path}")

    file_type = detect_file_type(target_path)
    logger.info(f"Detected file type: {file_type.value}")

    if file_type in [FileType.PE_EXECUTABLE, FileType.ELF_EXECUTABLE]:
        from zeropy.engines.extractor import extract_executable
        output_path = Path(output) if output else target_path.parent / f"{target_path.stem}_extracted"
        if extract_executable(target_path, output_path):
            console.print(f"[green]✓[/green] Extracted to: {output_path}")
        else:
            console.print("[red]✗[/red] Extraction failed")
            raise SystemExit(1)
    else:
        console.print(f"[red]✗[/red] File type {file_type.value} is not an executable.")


@cli.command()
@click.argument('target', type=click.Path(exists=True))
@click.option('--output', '-o', type=click.Path(), help='Output directory')
def auto(target: str, output: str):
    target_path = Path(target)
    console.print(f"[bold magenta]ZeroPy Auto-RE Mode[/bold magenta]")
    console.print(f"Target: {target_path}\n")

    from zeropy.core.auto_re import auto_reverse_engineer
    output_path = Path(output) if output else target_path.parent / f"{target_path.stem}_reversed"
    auto_reverse_engineer(target_path, output_path)


@cli.command()
def cui():
    from zeropy.cui.menu import launch_cui
    launch_cui()


@cli.command()
def engines():
    """List available decompiler and extractor engines"""
    from rich.table import Table
    from zeropy.engines.decompiler import DecompilerEngine
    from zeropy.engines.extractor import ExtractorEngine

    decompiler = DecompilerEngine()
    extractor = ExtractorEngine()

    if hasattr(decompiler, "get_available_engines"):
        decomp_map = decompiler.get_available_engines()
    else:
        decomp_map = {
            "pylingual": {
                "available": decompiler.pylingual_path is not None,
                "versions": "3.6 - 3.13",
                "detail": str(decompiler.pylingual_path) if decompiler.pylingual_path else "not installed",
            },
            "uncompyle6": {
                "available": bool(getattr(decompiler, "uncompyle6_available", False)),
                "versions": "2.7 - 3.8",
                "detail": "cli binary" if getattr(decompiler, "uncompyle6_available", False) else "not installed",
            },
        }

    if hasattr(extractor, "get_available_extractors"):
        extract_map = extractor.get_available_extractors()
    else:
        extract_map = {
            "pyinstxtractor": {
                "available": extractor.extractor_path is not None,
                "detail": str(extractor.extractor_path) if extractor.extractor_path else "not installed",
            },
        }

    table = Table(title="ZeroPy Engines & Extractors", show_header=True)
    table.add_column("Name", style="cyan bold")
    table.add_column("Type", style="yellow")
    table.add_column("Status", style="white")
    table.add_column("Python Versions", style="magenta")
    table.add_column("Detail", style="dim")

    for name, info in decomp_map.items():
        status = "[green]Available[/green]" if info.get("available") else "[red]Not installed[/red]"
        table.add_row(
            name,
            "Decompiler",
            status,
            info.get("versions", "-"),
            info.get("detail", "-"),
        )

    for name, info in extract_map.items():
        status = "[green]Available[/green]" if info.get("available") else "[red]Not installed[/red]"
        table.add_row(
            name,
            "Extractor",
            status,
            "-",
            info.get("detail", "-"),
        )

    console.print(table)


@cli.group()
def pylingual():
    """Manage upstream PyLingual engine installation"""
    pass


@pylingual.command('status')
def pylingual_status():
    from zeropy.engines.pylingual_installer import get_pylingual_installer, PYLINGUAL_TAG, PYLINGUAL_COMMIT
    from zeropy.engines.model_manager import get_model_manager, sort_python_versions

    installer = get_pylingual_installer()
    installed = installer.is_installed()
    info = installer.get_installed_info()

    console.print("\n[bold cyan]PyLingual Engine Status[/bold cyan]\n")
    console.print(f"[bold]Installed:[/bold] {'[green]Yes[/green]' if installed else '[red]No[/red]'}")
    console.print(f"[bold]Directory:[/bold] {installer.install_dir}")
    console.print(f"[bold]Pinned release:[/bold] {PYLINGUAL_TAG} ({PYLINGUAL_COMMIT[:10]})")

    if info:
        console.print(f"[bold]Installed release:[/bold] {info.get('tag') or 'custom'} ({str(info.get('commit', ''))[:10]})")
        console.print(f"[bold]Installed at:[/bold] {info.get('installed_at', 'unknown')}")
        console.print(f"[bold]Update available:[/bold] {'[yellow]Yes[/yellow]' if installer.needs_update() else '[green]No[/green]'}")
    elif installed:
        console.print("[yellow]Installed without ZeroPy metadata (run 'zeropy pylingual update' to sync).[/yellow]")

    if installed:
        manager = get_model_manager()
        console.print(f"[bold]Model architecture:[/bold] {manager.get_config_architecture()}")
        versions = sort_python_versions({m.python_version for m in manager.get_available_models()})
        console.print(f"[bold]Configured targets:[/bold] {', '.join(versions) if versions else 'none'}")
    console.print()


@pylingual.command('install')
@click.option('--ref', default=None, help='Git tag, branch, or commit SHA (defaults to pinned release)')
@click.option('--force', is_flag=True, help='Reinstall even if already up to date')
def pylingual_install(ref, force):
    from zeropy.engines.pylingual_installer import get_pylingual_installer
    from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn

    installer = get_pylingual_installer()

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

        success = installer.install(ref=ref, progress_callback=on_progress, force=force)
        if success:
            progress.update(task, completed=100, description="  [green]✓[/green] PyLingual ready")
        else:
            progress.update(task, completed=0, description="  [red]✗[/red] PyLingual install failed")

    if not success:
        raise SystemExit(1)


@pylingual.command('update')
def pylingual_update():
    from zeropy.engines.pylingual_installer import get_pylingual_installer
    from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn

    installer = get_pylingual_installer()
    if not installer.needs_update():
        removed = installer.cleanup_extra_files()
        console.print(f"[green]✓[/green] PyLingual is already up to date (removed {removed} extra file(s))")
        return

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
            progress.update(task, completed=100, description="  [green]✓[/green] PyLingual updated")
        else:
            progress.update(task, completed=0, description="  [red]✗[/red] PyLingual update failed")

    if not success:
        raise SystemExit(1)


@cli.group()
def models():
    pass


@models.command('list')
def models_list():
    from zeropy.engines.model_manager import get_model_manager, sort_python_versions
    from rich.table import Table

    manager = get_model_manager()
    all_models = manager.get_available_models()

    if not all_models:
        console.print("[yellow]No PyLingual models config found. Run 'zeropy pylingual install' first.[/yellow]")
        return

    # group by Python version
    versions = {}
    for model in all_models:
        if model.python_version not in versions:
            versions[model.python_version] = []
        versions[model.python_version].append(model)

    table = Table(title=f"PyLingual Models ({manager.get_config_architecture()})", show_header=True)
    table.add_column("Python Version", style="cyan bold")
    table.add_column("Model Type", style="yellow")
    table.add_column("Status", style="white")
    table.add_column("Size", style="magenta")

    # sort versions by order
    sorted_versions = sort_python_versions(versions.keys())

    for version in sorted_versions:
        for model in versions[version]:
            if model.status.value == "downloaded":
                status = "[green]Downloaded[/green]"
            else:
                status = "[dim]Not Downloaded[/dim]"

            size = f"{manager.get_model_size(model):.1f} MB" if model.status.value == "downloaded" else "-"
            label = "Shared Backbone" if model.python_version == "shared" else f"Python {model.python_version}"
            table.add_row(
                label,
                model.model_type.title(),
                status,
                size
            )

    console.print(table)

    summary = manager.get_summary()
    console.print(f"\n[bold]Total:[/bold] {summary['downloaded_models']}/{summary['total_models']} models downloaded")
    console.print(f"[bold]Total size:[/bold] {summary['total_size_mb']:.1f} MB")
    console.print(f"[bold]Models directory:[/bold] {summary['models_dir']}")


@models.command('download')
@click.argument('versions', nargs=-1, required=True)
def models_download(versions):
    from zeropy.engines.model_manager import get_model_manager
    from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn
    import logging
    import sys
    import os
    import time

    manager = get_model_manager()

    # collect models to download
    to_download = []
    for version in versions:
        models = manager.get_models_by_python_version(version)
        if not models:
            console.print(f"[red]✗[/red] No models found for Python {version}")
            continue

        for model in models:
            if model.status.value != "downloaded":
                to_download.append(model)

    if not to_download:
        console.print("[yellow]All specified models are already downloaded[/yellow]")
        return

    console.print(f"[bold]Downloading {len(to_download)} models...[/bold]\n")

    start_time = time.time()

    succeeded = 0
    failed = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40, style="#FFD700", complete_style="#FFD700", finished_style="green"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
        transient=False,
        refresh_per_second=4
    ) as progress:
        for model in to_download:
            task = progress.add_task(f"  {model.display_name}", total=100)

            def update_progress(current, total, desc):
                progress.update(task, completed=current, total=total, description=f"  {desc}")

            success = manager.download_model(model, progress_callback=update_progress)

            if success:
                succeeded += 1
                progress.update(task, completed=100, description=f"  [green]✓[/green] {model.display_name}")
            else:
                failed += 1
                progress.update(task, completed=0, description=f"  [red]✗[/red] {model.display_name} failed")

    elapsed_time = time.time() - start_time
    minutes = int(elapsed_time // 60)
    seconds = int(elapsed_time % 60)
    time_str = f"{minutes}m {seconds}s" if minutes > 0 else f"{seconds}s"

    if failed == 0:
        console.print(f"\n[bold green]✓ Download complete: {succeeded} model(s) downloaded in {time_str}![/bold green]")
    elif succeeded > 0:
        console.print(f"\n[bold yellow]⚠ Partial download: {succeeded} succeeded, {failed} failed ({time_str})[/bold yellow]")
    else:
        console.print(f"\n[bold red]✗ Download failed: {failed} model(s) failed ({time_str})[/bold red]")


@models.command('delete')
@click.argument('versions', nargs=-1, required=True)
@click.option('--yes', '-y', is_flag=True, help='Skip confirmation')
def models_delete(versions, yes):
    """Delete models for specific Python versions"""
    from zeropy.engines.model_manager import get_model_manager

    manager = get_model_manager()

    # collect models to delete
    to_delete = []
    for version in versions:
        models = manager.get_models_by_python_version(version)
        for model in models:
            if model.status.value == "downloaded":
                to_delete.append(model)

    if not to_delete:
        console.print("[yellow]No downloaded models found for specified versions[/yellow]")
        return

    # show what will be deleted
    console.print("[bold]Models to delete:[/bold]")
    for model in to_delete:
        size = manager.get_model_size(model)
        console.print(f"  • {model.display_name} ({size:.1f} MB)")

    if not yes:
        if not click.confirm("\nProceed with deletion?"):
            console.print("[yellow]Cancelled[/yellow]")
            return

    # delete models
    for model in to_delete:
        if manager.delete_model(model):
            console.print(f"[green]✓[/green] Deleted {model.display_name}")
        else:
            console.print(f"[red]✗[/red] Failed to delete {model.display_name}")


@models.command('info')
def models_info():
    from zeropy.engines.model_manager import get_model_manager

    manager = get_model_manager()
    summary = manager.get_summary()

    console.print("\n[bold cyan]PyLingual Models Summary[/bold cyan]\n")
    console.print(f"[bold]Models directory:[/bold] {summary['models_dir']}")
    console.print(f"[bold]Total models:[/bold] {summary['total_models']}")
    console.print(f"[bold]Downloaded:[/bold] {summary['downloaded_models']}")
    console.print(f"[bold]Not downloaded:[/bold] {summary['total_models'] - summary['downloaded_models']}")
    console.print(f"[bold]Total size:[/bold] {summary['total_size_mb']:.1f} MB\n")

    # per-version breakdown
    console.print("[bold]By Python version:[/bold]")
    for version, stats in sorted(summary['versions'].items()):
        status = f"{stats['downloaded']}/{stats['total']}"
        console.print(f"  Python {version}: {status} models")


def main():
    cli()


if __name__ == '__main__':
    main()
