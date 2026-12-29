# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import json
from copy import deepcopy
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from zeropy.cui.menu import ZeroPyPrompt, ZeroPyConfirm, show_banner, show_section_header


console = Console(highlight=False)

ENGINE_CHOICES = ["auto", "pylingual", "pycdc", "decompyle3", "uncompyle6", "disasm"]
OUTPUT_LAYOUT_CHOICES = ["flat", "structured"]

DEFAULT_SETTINGS = {
    "general": {
        "default_engine": "auto",
        "offline_mode": False,
    },
    "auto_re": {
        "skip_stdlib": True,
        "max_workers": 4,
        "output_layout": "flat",
    },
}


def get_config_path() -> Path:
    return Path.home() / ".config" / "zeropy" / "config.json"


def load_settings() -> dict:
    settings = deepcopy(DEFAULT_SETTINGS)
    config_path = get_config_path()

    if not config_path.is_file():
        return settings

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for section, defaults in DEFAULT_SETTINGS.items():
                section_data = raw.get(section)
                if isinstance(section_data, dict):
                    for key, default_val in defaults.items():
                        if key in section_data:
                            settings[section][key] = section_data[key]
    except Exception:
        pass

    # validate engine value
    if settings["general"]["default_engine"] not in ENGINE_CHOICES:
        settings["general"]["default_engine"] = "auto"

    # validate layout value
    if settings["auto_re"]["output_layout"] not in OUTPUT_LAYOUT_CHOICES:
        settings["auto_re"]["output_layout"] = "flat"

    return settings


def save_settings(settings: dict) -> bool:
    config_path = get_config_path()
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        return True
    except Exception as e:
        console.print(f"\n[red]✗[/red] Failed to save settings: {e}")
        return False


def _get_models_dir_display() -> str:
    try:
        from zeropy.engines.model_manager import get_model_manager
        return str(get_model_manager().models_dir)
    except Exception:
        return "unknown"


def mode_settings():
    settings = load_settings()

    while True:
        console.clear()
        show_banner()
        show_section_header("Settings")

        # overview table
        overview = Table(show_header=False, box=None, padding=(0, 2))
        overview.add_column("Property", style="#FFD700 bold", no_wrap=True)
        overview.add_column("Value", style="#FFA500")

        general = settings["general"]
        auto_re = settings["auto_re"]

        overview.add_row("Default Engine", general["default_engine"])
        overview.add_row("Offline Mode", "[green]Enabled[/green]" if general["offline_mode"] else "[dim]Disabled[/dim]")
        overview.add_row("Models Directory", f"[dim]{_get_models_dir_display()}[/dim]")
        overview.add_row("Auto-RE Skip Stdlib", "[green]Enabled[/green]" if auto_re["skip_stdlib"] else "[dim]Disabled[/dim]")
        overview.add_row("Auto-RE Max Workers", str(auto_re["max_workers"]))
        overview.add_row("Auto-RE Output Layout", auto_re["output_layout"])
        overview.add_row("Config File", f"[dim]{get_config_path()}[/dim]")

        console.print()
        console.print(Panel(overview, title="[bold]Current Configuration[/bold]", border_style="#FFA500"))

        # sub-section menu
        menu_table = Table(show_header=False, box=None, padding=(0, 2))
        menu_table.add_column("Option", style="#FFD700 bold")
        menu_table.add_column("Description", style="white")
        menu_table.add_row("1", "General Settings")
        menu_table.add_row("2", "Auto-RE Settings")
        menu_table.add_row("0", "Back to main menu")

        console.print()
        console.print(Panel(menu_table, title="[bold]Sections[/bold]", border_style="#FFA500"))

        choice = ZeroPyPrompt.ask(
            "\n[bold #FFD700]Select section[/bold #FFD700]",
            choices=["0", "1", "2"],
            default="1",
            show_choices=False,
            console=console,
        )

        if choice == "0":
            break
        elif choice == "1":
            _edit_general_settings(settings)
        elif choice == "2":
            _edit_auto_re_settings(settings)


def _edit_general_settings(settings: dict):
    while True:
        console.clear()
        show_banner()
        show_section_header("General Settings")

        general = settings["general"]

        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column("Property", style="#FFD700 bold", no_wrap=True)
        table.add_column("Value", style="#FFA500")
        table.add_row("Default Decompiler Engine", general["default_engine"])
        table.add_row("Offline Mode", "[green]Enabled[/green]" if general["offline_mode"] else "[dim]Disabled[/dim]")
        table.add_row("Models Directory", f"[dim]{_get_models_dir_display()}[/dim]")

        console.print()
        console.print(Panel(table, title="[bold]General[/bold]", border_style="#FFA500"))

        actions = Table(show_header=False, box=None, padding=(0, 2))
        actions.add_column("Option", style="#FFD700 bold")
        actions.add_column("Description", style="white")
        actions.add_row("1", "Change default decompiler engine")
        actions.add_row("2", "Toggle offline mode")
        actions.add_row("3", "Reset general settings to defaults")
        actions.add_row("0", "Back")

        console.print()
        console.print(Panel(actions, title="[bold]Actions[/bold]", border_style="#FFA500"))

        choice = ZeroPyPrompt.ask(
            "\n[bold #FFD700]Select action[/bold #FFD700]",
            choices=["0", "1", "2", "3"],
            default="0",
            show_choices=False,
            console=console,
        )

        if choice == "0":
            break
        elif choice == "1":
            console.print(f"\n[dim]Available engines: {', '.join(ENGINE_CHOICES)}[/dim]")
            new_engine = ZeroPyPrompt.ask(
                f"\n[#FFD700]Default decompiler engine[/#FFD700] [dim #FFA500]({general['default_engine']})[/dim #FFA500]",
                choices=ENGINE_CHOICES,
                default=general["default_engine"],
                show_choices=False,
                show_default=False,
                console=console,
            )
            general["default_engine"] = new_engine
            save_settings(settings)
        elif choice == "2":
            general["offline_mode"] = not general["offline_mode"]
            save_settings(settings)
        elif choice == "3":
            if ZeroPyConfirm.ask(
                "\n[#FFD700]Reset general settings to defaults?[/#FFD700] [dim #FFA500](n)[/dim #FFA500]",
                default=False,
                console=console,
            ):
                settings["general"] = deepcopy(DEFAULT_SETTINGS["general"])
                save_settings(settings)


def _edit_auto_re_settings(settings: dict):
    while True:
        console.clear()
        show_banner()
        show_section_header("Auto-RE Settings")
        console.print("\n[dim]Configurable defaults for the Auto-RE pipeline.[/dim]")

        auto_re = settings["auto_re"]

        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column("Property", style="#FFD700 bold", no_wrap=True)
        table.add_column("Value", style="#FFA500")
        table.add_row("Skip Standard Library", "[green]Enabled[/green]" if auto_re["skip_stdlib"] else "[dim]Disabled[/dim]")
        table.add_row("Max Workers", str(auto_re["max_workers"]))
        table.add_row("Output Layout", auto_re["output_layout"])

        console.print()
        console.print(Panel(table, title="[bold]Auto-RE Defaults[/bold]", border_style="#FFA500"))

        actions = Table(show_header=False, box=None, padding=(0, 2))
        actions.add_column("Option", style="#FFD700 bold")
        actions.add_column("Description", style="white")
        actions.add_row("1", "Toggle skip standard library")
        actions.add_row("2", "Set max workers (1-16)")
        actions.add_row("3", "Change output layout (flat / structured)")
        actions.add_row("4", "Reset Auto-RE settings to defaults")
        actions.add_row("0", "Back")

        console.print()
        console.print(Panel(actions, title="[bold]Actions[/bold]", border_style="#FFA500"))

        choice = ZeroPyPrompt.ask(
            "\n[bold #FFD700]Select action[/bold #FFD700]",
            choices=["0", "1", "2", "3", "4"],
            default="0",
            show_choices=False,
            console=console,
        )

        if choice == "0":
            break
        elif choice == "1":
            auto_re["skip_stdlib"] = not auto_re["skip_stdlib"]
            save_settings(settings)
        elif choice == "2":
            raw = ZeroPyPrompt.ask(
                f"\n[#FFD700]Max workers (1-16)[/#FFD700] [dim #FFA500]({auto_re['max_workers']})[/dim #FFA500]",
                default=str(auto_re["max_workers"]),
                show_default=False,
                console=console,
            )
            try:
                val = int(raw.strip())
                if 1 <= val <= 16:
                    auto_re["max_workers"] = val
                    save_settings(settings)
                else:
                    console.print("[red]✗[/red] Value must be between 1 and 16")
                    console.input("\n[dim]Press Enter to continue...[/dim]")
            except ValueError:
                console.print("[red]✗[/red] Invalid integer")
                console.input("\n[dim]Press Enter to continue...[/dim]")
        elif choice == "3":
            console.print(f"\n[dim]Available layouts: {', '.join(OUTPUT_LAYOUT_CHOICES)}[/dim]")
            new_layout = ZeroPyPrompt.ask(
                f"\n[#FFD700]Output layout[/#FFD700] [dim #FFA500]({auto_re['output_layout']})[/dim #FFA500]",
                choices=OUTPUT_LAYOUT_CHOICES,
                default=auto_re["output_layout"],
                show_choices=False,
                show_default=False,
                console=console,
            )
            auto_re["output_layout"] = new_layout
            save_settings(settings)
        elif choice == "4":
            if ZeroPyConfirm.ask(
                "\n[#FFD700]Reset Auto-RE settings to defaults?[/#FFD700] [dim #FFA500](n)[/dim #FFA500]",
                default=False,
                console=console,
            ):
                settings["auto_re"] = deepcopy(DEFAULT_SETTINGS["auto_re"])
                save_settings(settings)
