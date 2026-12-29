# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

from pathlib import Path
from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.text import Text
from zeropy import __version__
from zeropy.utils.file_detector import detect_file_type, get_file_metadata
from zeropy.engines.extractor import extract_executable
from zeropy.engines.decompiler import decompile_bytecode
from zeropy.core.auto_re import auto_reverse_engineer


console = Console(highlight=False)

# global variable to store last selected menu option
last_menu_choice = "1"


class ZeroPyPrompt(Prompt):

    def make_prompt(self, default):
        prompt = self.prompt.copy()
        prompt.end = ""

        if self.choices and self.show_choices:
            _choices = "/".join(self.choices)
            prompt.append(f" [{_choices}]", "prompt.choices")

        prompt.append(self.prompt_suffix)
        return prompt


class ZeroPyConfirm(Confirm):

    def make_prompt(self, default):
        prompt = self.prompt.copy()
        prompt.end = ""
        prompt.append(self.prompt_suffix)
        return prompt


BANNER_LINES = [
    "███████╗███████╗██████╗  ██████╗ ██████╗ ██╗   ██╗     ██████╗ ███████╗",
    "╚══███╔╝██╔════╝██╔══██╗██╔═══██╗██╔══██╗╚██╗ ██╔╝     ██╔══██╗██╔════╝",
    "  ███╔╝ █████╗  ██████╔╝██║   ██║██████╔╝ ╚████╔╝      ██████╔╝█████╗  ",
    " ███╔╝  ██╔══╝  ██╔══██╗██║   ██║██╔═══╝   ╚██╔╝       ██╔══██╗██╔══╝  ",
    "███████╗███████╗██║  ██║╚██████╔╝██║        ██║        ██║  ██║███████╗",
    "╚══════╝╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚═╝        ╚═╝        ╚═╝  ╚═╝╚══════╝",
]


def show_banner():
    # create gradient from orange to yellow
    gradient_colors = ["#FF8C00", "#FFA500", "#FFB700", "#FFC700", "#FFD700", "#FFED00"]

    banner_text = Text()

    # apply gradient to each line
    for i, line in enumerate(BANNER_LINES):
        color = gradient_colors[i % len(gradient_colors)]
        banner_text.append(line + "\n", style=f"bold {color}")

    banner_text.append("\nSwiss Army Knife for Python Reverse Engineering\n", style="dim")
    banner_text.append(f"Version {__version__}", style="#FFD700")

    console.print(banner_text)


def show_main_menu() -> str:
    global last_menu_choice

    left_table = Table(show_header=False, box=None, padding=(0, 2))
    left_table.add_column("Option", style="#FFD700 bold", no_wrap=True)
    left_table.add_column("Description", style="white")
    left_table.add_row("1", "Auto Reverse Engineering")
    left_table.add_row("2", "Extract Executable")
    left_table.add_row("3", "Decompile Bytecode")
    left_table.add_row("4", "Analyze File")
    left_table.add_row("5", "Model Manager")

    right_table = Table(show_header=False, box=None, padding=(0, 2))
    right_table.add_column("Option", style="#FFD700 bold", no_wrap=True)
    right_table.add_column("Description", style="white")
    right_table.add_row("6", "Deobfuscation [dim](Coming Soon)[/dim]")
    right_table.add_row("7", "LLM Assistant [dim](Coming Soon)[/dim]")
    right_table.add_row("8", "Updates")
    right_table.add_row("9", "Settings")
    right_table.add_row("0", "Exit")

    menu_columns = Columns([left_table, right_table], equal=True, expand=True)

    console.print()
    console.print(Panel(menu_columns, title="[bold]Main Menu[/bold]", border_style="#FFA500"))

    choice = ZeroPyPrompt.ask(
        f"\n[bold #FFD700]Select option[/bold #FFD700] [dim #FFA500]({last_menu_choice})[/dim #FFA500]",
        choices=["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
        default=last_menu_choice,
        show_choices=False,
        console=console
    )

    last_menu_choice = choice

    return choice


def get_file_path() -> Path:
    while True:
        path_str = ZeroPyPrompt.ask("\n[#FFD700]Enter file path[/#FFD700]", console=console)
        path = Path(path_str).expanduser().resolve()

        if path.exists():
            return path
        else:
            console.print(f"[red]✗[/red] File not found: {path}")


def get_output_path(default_name: str, label: str = "Output directory") -> Path:
    default_path = Path.cwd() / default_name
    path_str = ZeroPyPrompt.ask(
        f"\n[#FFD700]{label}[/#FFD700] [dim #FFA500]({default_path})[/dim #FFA500]",
        default=str(default_path),
        show_default=False,
        console=console
    )
    return Path(path_str).expanduser().resolve()


def show_section_header(title: str):
    # display section header centered on full terminal width
    terminal_width = console.width
    separator = "═" * terminal_width
    centered_title = title.center(terminal_width)

    console.print(f"\n[bold #FF8C00]{separator}[/bold #FF8C00]")
    console.print(f"[bold #FF8C00]{centered_title}[/bold #FF8C00]")
    console.print(f"[bold #FF8C00]{separator}[/bold #FF8C00]")


def mode_auto_re():
    console.clear()
    show_banner()
    show_section_header("Auto Reverse Engineering")
    console.print("\nThis mode will automatically analyze, extract, and decompile your target.")

    target = get_file_path()
    output = get_output_path(f"{target.stem}_reversed")

    if ZeroPyConfirm.ask(f"\n[#FFD700]Proceed with auto-RE?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]", default=True, console=console):
        auto_reverse_engineer(target, output)
    else:
        console.print("[#FFD700]Cancelled[/#FFD700]")

    console.print()
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_extract():
    console.clear()
    show_banner()
    show_section_header("Extract Executable")

    target = get_file_path()
    output = get_output_path(f"{target.stem}_extracted")

    console.print(f"\n[#FFD700]Target:[/#FFD700] {target}")
    console.print(f"[#FFD700]Output:[/#FFD700] {output}")

    if ZeroPyConfirm.ask("\n[#FFD700]Start extraction?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]", default=True, console=console):
        if extract_executable(target, output):
            console.print(f"\n[bold green]✓ Extraction complete:[/bold green] {output}")
        else:
            console.print("\n[red]✗[/red] Extraction failed")

    console.print()
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_decompile():
    console.clear()
    show_banner()
    show_section_header("Decompile Bytecode")

    target = get_file_path()

    # engine selection
    engine_choices = ["auto", "pylingual", "pycdc", "decompyle3", "uncompyle6", "disasm"]
    default_engine = "auto"
    try:
        from zeropy.cui.settings_ui import load_settings
        configured = load_settings().get("general", {}).get("default_engine", "auto")
        if configured in engine_choices:
            default_engine = configured
    except Exception:
        pass

    console.print(f"\n[dim]Available engines: {', '.join(engine_choices)}[/dim]")
    engine = ZeroPyPrompt.ask(
        f"[#FFD700]Select decompiler engine[/#FFD700] [dim #FFA500]({default_engine})[/dim #FFA500]",
        choices=engine_choices,
        default=default_engine,
        show_choices=False,
        show_default=False,
        console=console
    )

    output = get_output_path(f"{target.stem}_decompiled.py", label="Output file")

    console.print(f"\n[#FFD700]Target:[/#FFD700] {target}")
    console.print(f"[#FFD700]Engine:[/#FFD700] {engine}")
    console.print(f"[#FFD700]Output:[/#FFD700] {output}")

    if ZeroPyConfirm.ask("\n[#FFD700]Start decompilation?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]", default=True, console=console):
        if decompile_bytecode(target, output, engine):
            console.print(f"\n[bold green]✓ Decompilation complete:[/bold green] {output}")
        else:
            console.print("\n[red]✗[/red] Decompilation failed")

    console.print()
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_analyze():
    console.clear()
    show_banner()
    show_section_header("Analyze File")

    target = get_file_path()

    try:
        metadata = get_file_metadata(target)

        # single unified table so all rows align cleanly at any terminal width
        info_table = Table(show_header=False, box=None, padding=(0, 2))
        info_table.add_column("Property", style="#FFD700 bold", no_wrap=True)
        info_table.add_column("Value", style="#FFA500")

        # basic file metadata
        info_table.add_row("File Name", metadata['name'])
        info_table.add_row("File Type", metadata['type'].value)
        info_table.add_row("File Size", metadata['size_human'])
        info_table.add_row("Path", metadata['path'])
        info_table.add_row("Created", metadata['created'])
        info_table.add_row("Modified", metadata['modified'])

        # add type-specific metadata
        if 'python_version' in metadata:
            info_table.add_row("Python Version", metadata['python_version'])

        if 'compiler' in metadata:
            compiler_info = metadata['compiler']
            if 'compiler_version' in metadata:
                compiler_info += f" {metadata['compiler_version']}"
            info_table.add_row("Compiler", compiler_info)

        if 'packer' in metadata:
            info_table.add_row("Packer", metadata['packer'])

        if 'obfuscator' in metadata:
            info_table.add_row("Obfuscator", metadata['obfuscator'])

        if 'architecture' in metadata:
            info_table.add_row("Architecture", metadata['architecture'])

        if 'compiled' in metadata:
            info_table.add_row("Compiled", metadata['compiled'])

        if 'lines' in metadata:
            info_table.add_row("Lines of Code", str(metadata['lines']))

        if 'encoding' in metadata:
            info_table.add_row("Encoding", metadata['encoding'])

        console.print()
        console.print(Panel(info_table, title="[bold]File Information[/bold]", border_style="#FFA500"))

    except Exception as e:
        console.print(f"\n[red]Error analyzing file:[/red] {e}")

    console.print()
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_deobfuscation():
    console.clear()
    show_banner()
    show_section_header("Deobfuscation")

    content = (
        "[bold #FFD700]Planned Features:[/bold #FFD700]\n"
        "  • PyArmor & Python obfuscator detection\n"
        "  • String, constant, and control-flow recovery\n"
        "  • Automated bytecode deobfuscation pipelines\n\n"
        "[dim]Status: Coming Soon[/dim]"
    )
    console.print()
    console.print(Panel(content, title="[bold]Deobfuscation (Coming Soon)[/bold]", border_style="#FFA500"))
    console.print()
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_llm_assistant():
    console.clear()
    show_banner()
    show_section_header("LLM Assistant")

    content = (
        "[bold #FFD700]Planned Features:[/bold #FFD700]\n"
        "  • LLM-assisted bytecode and decompiler output cleanup\n"
        "  • Semantic variable, function, and class renaming\n"
        "  • Interactive reverse-engineering analysis & summaries\n\n"
        "[dim]Status: Coming Soon[/dim]"
    )
    console.print()
    console.print(Panel(content, title="[bold]LLM Assistant (Coming Soon)[/bold]", border_style="#FFA500"))
    console.print()
    console.input("[dim]Press Enter to continue...[/dim]")



def launch_cui():
    console.clear()
    show_banner()

    while True:
        try:
            choice = show_main_menu()

            if choice == "0":
                console.print("\n[#FFD700]Goodbye![/#FFD700]\n")
                break
            elif choice == "1":
                mode_auto_re()
            elif choice == "2":
                mode_extract()
            elif choice == "3":
                mode_decompile()
            elif choice == "4":
                mode_analyze()
            elif choice == "5":
                from zeropy.cui.models_ui import mode_model_manager
                mode_model_manager()
            elif choice == "6":
                mode_deobfuscation()
            elif choice == "7":
                mode_llm_assistant()
            elif choice == "8":
                from zeropy.cui.updates_ui import mode_updates
                mode_updates()
            elif choice == "9":
                from zeropy.cui.settings_ui import mode_settings
                mode_settings()

            console.clear()
            show_banner()

        except KeyboardInterrupt:
            console.print("\n[#FFD700]Interrupted by user[/#FFD700]")
            break
        except Exception as e:
            console.print(f"\n[red]Error:[/red] {e}")
            console.print()
            console.input("[dim]Press Enter to continue...[/dim]")
            console.clear()
            show_banner()


if __name__ == "__main__":
    launch_cui()
