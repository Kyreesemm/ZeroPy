"""Console User Interface for ZeroPy"""

from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm, PromptBase
from rich.table import Table
from rich.text import Text
from rich.columns import Columns
from rich.align import Align
from zeropy.utils.file_detector import detect_file_type, get_file_metadata
from zeropy.engines.extractor import extract_executable
from zeropy.engines.decompiler import decompile_bytecode
from zeropy.core.auto_re import auto_reverse_engineer


console = Console(highlight=False)

# Global variable to store last selected menu option
last_menu_choice = "1"


class ZeroPyPrompt(Prompt):
    """Кастомный промпт без автоматического отображения дефолта"""

    def make_prompt(self, default):
        """Переопределяем, чтобы не показывать дефолт автоматически"""
        prompt = self.prompt.copy()
        prompt.end = ""

        if self.choices and self.show_choices:
            _choices = "/".join(self.choices)
            prompt.append(f" [{_choices}]", "prompt.choices")

        prompt.append(self.prompt_suffix)
        return prompt


class ZeroPyConfirm(Confirm):
    """Кастомный Confirm без автоматического отображения [y/n]"""

    def make_prompt(self, default):
        """Переопределяем, чтобы не показывать [y/n] автоматически"""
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
    """Display ZeroPy banner with yellow gradient"""
    # Создаём градиент от оранжевого к жёлтому
    gradient_colors = ["#FF8C00", "#FFA500", "#FFB700", "#FFC700", "#FFD700", "#FFED00"]

    banner_text = Text()

    # Применяем градиент к каждой строке
    for i, line in enumerate(BANNER_LINES):
        color = gradient_colors[i % len(gradient_colors)]
        banner_text.append(line + "\n", style=f"bold {color}")

    # Добавляем подзаголовок и версию (без лишнего отступа)
    banner_text.append("\nSwiss Army Knife for Python Reverse Engineering\n", style="dim")
    banner_text.append("Version 0.1.3", style="#FFD700")

    console.print(banner_text)


def show_main_menu() -> str:
    """Display main menu and get user choice"""
    global last_menu_choice

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Option", style="#FFD700 bold")
    table.add_column("Description", style="white")

    table.add_row("1", "Auto Reverse Engineering")
    table.add_row("2", "Extract Executable")
    table.add_row("3", "Decompile Bytecode")
    table.add_row("4", "Analyze File")
    table.add_row("5", "Model Manager")
    table.add_row("0", "Exit")

    console.print("\n")  # Только 1 строка отступа
    console.print(Panel(table, title="[bold]Main Menu[/bold]", border_style="#FFA500"))

    choice = ZeroPyPrompt.ask(
        f"\n[bold #FFD700]Select option[/bold #FFD700] [dim #FFA500]({last_menu_choice})[/dim #FFA500]",
        choices=["0", "1", "2", "3", "4", "5"],
        default=last_menu_choice,
        show_choices=False,
        console=console
    )

    # Запоминаем выбор пользователя
    last_menu_choice = choice

    return choice


def get_file_path() -> Path:
    """Prompt user for file path"""
    while True:
        path_str = ZeroPyPrompt.ask("\n[#FFD700]Enter file path[/#FFD700]", console=console)
        path = Path(path_str).expanduser().resolve()

        if path.exists():
            return path
        else:
            console.print(f"[red]✗[/red] File not found: {path}")


def get_output_path(default_name: str) -> Path:
    """Prompt user for output directory"""
    default_path = Path.cwd() / default_name
    path_str = ZeroPyPrompt.ask(
        f"\n[#FFD700]Output directory[/#FFD700] [dim #FFA500]({default_path})[/dim #FFA500]",
        default=str(default_path),
        show_default=False,
        console=console
    )
    return Path(path_str).expanduser().resolve()


def show_section_header(title: str):
    """Display section header centered on full terminal width"""
    terminal_width = console.width
    # Создаём строку из символов ═
    separator = "═" * terminal_width
    # Центрируем заголовок
    centered_title = title.center(terminal_width)

    console.print(f"\n[bold #FF8C00]{separator}[/bold #FF8C00]")
    console.print(f"[bold #FF8C00]{centered_title}[/bold #FF8C00]")
    console.print(f"[bold #FF8C00]{separator}[/bold #FF8C00]")


def mode_auto_re():
    """Auto reverse engineering mode"""
    console.clear()
    show_banner()
    show_section_header("Auto Reverse Engineering")
    console.print("\nThis mode will automatically analyze, extract, and decompile your target.\n")

    target = get_file_path()
    output = get_output_path(f"{target.stem}_reversed")

    if ZeroPyConfirm.ask(f"\n[#FFD700]Proceed with auto-RE?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]", default=True, console=console):
        auto_reverse_engineer(target, output)
    else:
        console.print("[#FFD700]Cancelled[/#FFD700]")

    console.print("\n")
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_extract():
    """Extract executable mode"""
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

    console.print("\n")
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_decompile():
    """Decompile bytecode mode"""
    console.clear()
    show_banner()
    show_section_header("Decompile Bytecode")

    target = get_file_path()

    # Engine selection
    engine = ZeroPyPrompt.ask(
        "\n[#FFD700]Select decompiler engine[/#FFD700] [dim #FFA500](auto)[/dim #FFA500]",
        choices=["auto", "pylingual", "uncompyle6"],
        default="auto",
        show_choices=False,
        show_default=False,
        console=console
    )

    output = get_output_path(f"{target.stem}_decompiled.py")

    console.print(f"\n[#FFD700]Target:[/#FFD700] {target}")
    console.print(f"[#FFD700]Engine:[/#FFD700] {engine}")
    console.print(f"[#FFD700]Output:[/#FFD700] {output}")

    if ZeroPyConfirm.ask("\n[#FFD700]Start decompilation?[/#FFD700] [dim #FFA500](y)[/dim #FFA500]", default=True, console=console):
        if decompile_bytecode(target, output, engine):
            console.print(f"\n[bold green]✓ Decompilation complete:[/bold green] {output}")
        else:
            console.print("\n[red]✗[/red] Decompilation failed")

    console.print("\n")
    console.input("[dim]Press Enter to continue...[/dim]")


def mode_analyze():
    """Analyze file mode"""
    console.clear()
    show_banner()
    show_section_header("Analyze File")

    target = get_file_path()

    try:
        metadata = get_file_metadata(target)

        # Create two tables for two-column layout
        left_table = Table(show_header=False, box=None, padding=(0, 1))
        left_table.add_column("Property", style="#FFD700 bold", no_wrap=True)
        left_table.add_column("Value", style="#FFA500")

        right_table = Table(show_header=False, box=None, padding=(0, 1))
        right_table.add_column("Property", style="#FFD700 bold", no_wrap=True)
        right_table.add_column("Value", style="#FFA500")

        # Basic info in left column
        left_table.add_row("File Name", metadata['name'])
        left_table.add_row("File Type", metadata['type'].value)
        left_table.add_row("File Size", metadata['size_human'])
        left_table.add_row("Path", metadata['path'])

        # Dates and additional info in right column
        right_table.add_row("Created", metadata['created'])
        right_table.add_row("Modified", metadata['modified'])

        # Add type-specific metadata
        if 'python_version' in metadata:
            right_table.add_row("Python Version", metadata['python_version'])

        if 'compiler' in metadata:
            compiler_info = metadata['compiler']
            if 'compiler_version' in metadata:
                compiler_info += f" {metadata['compiler_version']}"
            right_table.add_row("Compiler", compiler_info)

        if 'packer' in metadata:
            right_table.add_row("Packer", metadata['packer'])

        if 'architecture' in metadata:
            right_table.add_row("Architecture", metadata['architecture'])

        if 'compiled' in metadata:
            right_table.add_row("Compiled", metadata['compiled'])

        if 'lines' in metadata:
            right_table.add_row("Lines of Code", str(metadata['lines']))

        if 'encoding' in metadata:
            right_table.add_row("Encoding", metadata['encoding'])

        # Display in two columns
        console.print("\n")
        columns = Columns([left_table, right_table], equal=True, expand=True)
        console.print(Panel(columns, title="[bold]File Information[/bold]", border_style="#FFA500"))

    except Exception as e:
        console.print(f"\n[red]Error analyzing file:[/red] {e}")

    console.print("\n")
    console.input("[dim]Press Enter to continue...[/dim]")



def launch_cui():
    """Launch the Console User Interface"""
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

            # После выполнения функции возвращаемся к главному меню
            console.clear()
            show_banner()

        except KeyboardInterrupt:
            console.print("\n\n[#FFD700]Interrupted by user[/#FFD700]")
            break
        except Exception as e:
            console.print(f"\n[red]Error:[/red] {e}")
            console.print("\n")
            console.input("[dim]Press Enter to continue...[/dim]")
            console.clear()
            show_banner()


if __name__ == "__main__":
    launch_cui()
