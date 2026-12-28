# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn
from zeropy.cui.menu import ZeroPyPrompt, ZeroPyConfirm, show_section_header

console = Console(highlight=False)


def mode_model_manager():
    from zeropy.engines.model_manager import get_model_manager, sort_python_versions
    from zeropy.engines.pylingual_installer import get_pylingual_installer, PYLINGUAL_TAG

    manager = get_model_manager()
    installer = get_pylingual_installer()

    while True:
        console.clear()
        from zeropy.cui.menu import show_banner
        show_banner()
        show_section_header("PyLingual Model Manager")

        pyl_info = installer.get_installed_info()
        if installer.is_installed():
            pyl_tag = pyl_info.get("tag", "unknown") if pyl_info else "local (no metadata)"
            pyl_status = f"[green]Installed[/green] ({pyl_tag})"
            if installer.needs_update():
                pyl_status += f" [yellow]— update to {PYLINGUAL_TAG} available[/yellow]"
        else:
            pyl_status = "[red]Not installed[/red] (select action 4 to install)"
        console.print(f"\n[#FFD700]PyLingual engine:[/#FFD700] {pyl_status}")

        # Get summary
        summary = manager.get_summary()
        all_models = manager.get_available_models()

        # Group models by Python version
        versions = {}
        for model in all_models:
            if model.python_version not in versions:
                versions[model.python_version] = {
                    'models': [],
                    'downloaded': 0,
                    'total': 0
                }
            versions[model.python_version]['models'].append(model)
            versions[model.python_version]['total'] += 1
            if model.status.value == "downloaded":
                versions[model.python_version]['downloaded'] += 1

        # Display models table
        table = Table(show_header=True, box=None, padding=(0, 2))
        table.add_column("Python Version", style="#FFD700 bold")
        table.add_column("Segmenter", style="white")
        table.add_column("Statement", style="white")
        table.add_column("Status", style="white")

        sorted_versions = sort_python_versions(versions.keys())

        for version in sorted_versions:
            version_data = versions[version]
            models = version_data['models']

            # Find segmenter and statement models
            seg_model = next((m for m in models if m.model_type == "segmenter"), None)
            stmt_model = next((m for m in models if m.model_type == "statement"), None)

            if seg_model and seg_model.status.value == "downloaded":
                seg_status = "[green]Downloaded[/green]"
            else:
                seg_status = "[dim]Not Downloaded[/dim]"

            if stmt_model and stmt_model.status.value == "downloaded":
                stmt_status = "[green]Downloaded[/green]"
            else:
                stmt_status = "[dim]Not Downloaded[/dim]"

            overall_status = f"{version_data['downloaded']}/{version_data['total']}"
            row_label = "Shared Backbone" if version == "shared" else f"Python {version}"

            table.add_row(
                row_label,
                seg_status,
                stmt_status,
                overall_status
            )

        console.print("\n")
        console.print(Panel(table, title=f"[bold]Available Models ({summary['architecture']})[/bold]", border_style="#FFA500"))

        # Summary info
        console.print(f"\n[#FFD700]Total:[/#FFD700] {summary['downloaded_models']}/{summary['total_models']} models downloaded")
        console.print(f"[#FFD700]Total size:[/#FFD700] {summary['total_size_mb']:.1f} MB")
        console.print(f"[#FFD700]Models directory:[/#FFD700] {summary['models_dir']}")

        # two-column action menu
        from rich.columns import Columns

        left_menu = Table(show_header=False, box=None, padding=(0, 2))
        left_menu.add_column("Option", style="#FFD700 bold")
        left_menu.add_column("Description", style="white")
        left_menu.add_row("1", "Download models")
        left_menu.add_row("2", "Delete models")
        left_menu.add_row("3", "Refresh")

        right_menu = Table(show_header=False, box=None, padding=(0, 2))
        right_menu.add_column("Option", style="#FFD700 bold")
        right_menu.add_column("Description", style="white")
        right_menu.add_row("4", "Install / Update PyLingual")
        right_menu.add_row("0", "Back to main menu")

        menu_columns = Columns([left_menu, right_menu], equal=True, expand=True)

        console.print("\n")
        console.print(Panel(menu_columns, title="[bold]Actions[/bold]", border_style="#FFA500"))

        choice = ZeroPyPrompt.ask(
            "\n[bold #FFD700]Select action[/bold #FFD700]",
            choices=["0", "1", "2", "3", "4"],
            default="1",
            show_choices=False,
            console=console
        )

        if choice == "0":
            break
        elif choice == "1":
            download_models_ui(manager, versions)
        elif choice == "2":
            delete_models_ui(manager, versions)
        elif choice == "3":
            manager._invalidate_cache()
            continue
        elif choice == "4":
            install_pylingual_ui(installer, manager)


def install_pylingual_ui(installer, manager):
    from zeropy.engines.pylingual_installer import PYLINGUAL_TAG, PYLINGUAL_COMMIT

    console.print("\n")
    show_section_header("Install / Update PyLingual")

    console.print(f"\n[#FFD700]Target release:[/#FFD700] {PYLINGUAL_TAG} ({PYLINGUAL_COMMIT[:10]})")
    console.print(f"[#FFD700]Install directory:[/#FFD700] {installer.install_dir}")

    if not ZeroPyConfirm.ask(
        "\n[#FFD700]Download and install PyLingual?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]",
        default=True,
        console=console,
    ):
        console.print("[#FFD700]Cancelled[/#FFD700]")
        console.print("\n")
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    console.print("\n")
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
    console.print("\n")
    console.input("[dim]Press Enter to continue...[/dim]")


def download_models_ui(manager, versions):
    console.print("\n")
    show_section_header("Download Models")

    # Show available versions
    console.print("\n[#FFD700]Available Python versions:[/#FFD700]")
    available = []

    from zeropy.engines.model_manager import sort_python_versions
    sorted_versions = sort_python_versions(versions.keys())

    for version in sorted_versions:
        version_data = versions[version]
        if version_data['downloaded'] < version_data['total']:
            status = f"({version_data['downloaded']}/{version_data['total']} downloaded)"
            label = "Shared Backbone" if version == "shared" else f"Python {version}"
            console.print(f"  • {label} {status}")
            available.append(version)

    if not available:
        console.print("\n[green]✓[/green] All models are already downloaded!")
        console.print("\n")
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    # Ask which versions to download
    console.print("\n[dim]Enter Python versions separated by space (e.g., 3.10 3.11)[/dim]")
    versions_input = ZeroPyPrompt.ask(
        "\n[#FFD700]Python versions to download[/#FFD700]",
        console=console
    )

    selected_versions = versions_input.strip().split()

    # Collect models to download
    to_download = []
    for version in selected_versions:
        models = manager.get_models_by_python_version(version)
        if not models:
            console.print(f"[red]✗[/red] No models found for Python {version}")
            continue

        for model in models:
            if model.status.value != "downloaded":
                to_download.append(model)

    if not to_download:
        console.print("\n[yellow]No models to download[/yellow]")
        console.print("\n")
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    # Show what will be downloaded
    console.print(f"\n[bold]Models to download:[/bold]")
    for model in to_download:
        console.print(f"  • {model.display_name}")

    if not ZeroPyConfirm.ask("\n[#FFD700]Start download?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]", default=True, console=console):
        console.print("[#FFD700]Cancelled[/#FFD700]")
        console.print("\n")
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    # Download with progress bar
    console.print("\n")

    import time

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
    console.print("\n")
    console.input("[dim]Press Enter to continue...[/dim]")


def delete_models_ui(manager, versions):
    console.print("\n")
    show_section_header("Delete Models")

    # Show downloaded versions
    console.print("\n[#FFD700]Downloaded Python versions:[/#FFD700]")
    available = []

    from zeropy.engines.model_manager import sort_python_versions
    sorted_versions = sort_python_versions(versions.keys())

    for version in sorted_versions:
        version_data = versions[version]
        if version_data['downloaded'] > 0:
            size = sum(manager.get_model_size(m) or 0 for m in version_data['models'] if m.status.value == "downloaded")
            label = "Shared Backbone" if version == "shared" else f"Python {version}"
            console.print(f"  • {label} ({version_data['downloaded']} models, {size:.1f} MB)")
            available.append(version)

    if not available:
        console.print("\n[yellow]No models downloaded yet[/yellow]")
        console.print("\n")
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    # Ask which versions to delete
    console.print("\n[dim]Enter Python versions separated by space (e.g., 3.10 3.11)[/dim]")
    versions_input = ZeroPyPrompt.ask(
        "\n[#FFD700]Python versions to delete[/#FFD700]",
        console=console
    )

    selected_versions = versions_input.strip().split()

    # Collect models to delete
    to_delete = []
    for version in selected_versions:
        models = manager.get_models_by_python_version(version)
        for model in models:
            if model.status.value == "downloaded":
                to_delete.append(model)

    if not to_delete:
        console.print("\n[yellow]No models to delete[/yellow]")
        console.print("\n")
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    # Show what will be deleted
    console.print(f"\n[bold red]Models to delete:[/bold red]")
    total_size = 0
    for model in to_delete:
        size = manager.get_model_size(model) or 0
        total_size += size
        console.print(f"  • {model.display_name} ({size:.1f} MB)")

    console.print(f"\n[bold]Total size to free:[/bold] {total_size:.1f} MB")

    if not ZeroPyConfirm.ask("\n[#FFD700]Proceed with deletion?[/#FFD700] [dim #FFA500](n)[/dim #FFA500]", default=False, console=console):
        console.print("[#FFD700]Cancelled[/#FFD700]")
        console.print("\n")
        console.input("[dim]Press Enter to continue...[/dim]")
        return

    # Delete models
    console.print("\n")
    for model in to_delete:
        if manager.delete_model(model):
            console.print(f"[green]✓[/green] Deleted {model.display_name}")
        else:
            console.print(f"[red]✗[/red] Failed to delete {model.display_name}")

    console.print("\n[bold green]✓ Deletion complete![/bold green]")
    console.print("\n")
    console.input("[dim]Press Enter to continue...[/dim]")
