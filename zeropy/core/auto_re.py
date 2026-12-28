# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

from pathlib import Path
from typing import List
from zeropy.utils.logger import get_logger
from zeropy.utils.file_detector import detect_file_type, FileType
from zeropy.engines.extractor import extract_executable
from zeropy.engines.decompiler import decompile_bytecode
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn


logger = get_logger()
console = Console()


class AutoReverseEngineer:

    def __init__(self, target: Path, output_dir: Path):
        self.target = target
        self.output_dir = output_dir
        self.extract_dir: Path | None = None
        self.extracted_files: List[Path] = []
        self.decompiled_files: List[Path] = []

    def analyze(self) -> FileType:
        # step 1: analyze target file type
        console.print("\n[bold cyan]Step 1:[/bold cyan] Analyzing target...")
        file_type = detect_file_type(self.target)
        console.print(f"  File type: [yellow]{file_type.value}[/yellow]")
        return file_type

    def extract(self, file_type: FileType) -> bool:
        # step 2: extract executable if needed
        if file_type not in [FileType.PE_EXECUTABLE, FileType.ELF_EXECUTABLE]:
            console.print("\n[dim]Step 2: Extraction not needed[/dim]")
            return True

        console.print("\n[bold cyan]Step 2:[/bold cyan] Extracting executable...")
        extract_dir = self.output_dir / "extracted"
        self.extract_dir = extract_dir

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Extracting...", total=None)
            success = extract_executable(self.target, extract_dir)
            progress.update(task, completed=True)

        if success:
            console.print(f"  [green]✓[/green] Extracted to: {extract_dir}")
            self._find_extracted_bytecode(extract_dir)
            return True
        else:
            console.print("  [red]✗[/red] Extraction failed")
            return False

    def _find_extracted_bytecode(self, extract_dir: Path):
        # find all .pyc files in extracted directory
        if extract_dir.exists():
            self.extracted_files = list(extract_dir.rglob("*.pyc"))
            console.print(f"  Found {len(self.extracted_files)} bytecode files")

    def decompile(self, file_type: FileType) -> bool:
        # step 3: decompile bytecode files
        console.print("\n[bold cyan]Step 3:[/bold cyan] Decompiling bytecode...")

        # determine files to decompile
        if file_type == FileType.PYTHON_BYTECODE:
            files_to_decompile = [self.target]
        else:
            files_to_decompile = self.extracted_files

        if not files_to_decompile:
            console.print("  [yellow]No bytecode files to decompile[/yellow]")
            return False

        decompile_dir = self.output_dir / "decompiled"
        decompile_dir.mkdir(parents=True, exist_ok=True)

        success_count = 0
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task(
                f"Decompiling {len(files_to_decompile)} files...",
                total=len(files_to_decompile)
            )

            for pyc_file in files_to_decompile:
                if file_type != FileType.PYTHON_BYTECODE and self.extract_dir is not None:
                    rel_path = pyc_file.relative_to(self.extract_dir).with_suffix('.py')
                    output_file = decompile_dir / rel_path
                else:
                    output_file = decompile_dir / f"{pyc_file.stem}.py"
                output_file.parent.mkdir(parents=True, exist_ok=True)
                if decompile_bytecode(pyc_file, output_file):
                    self.decompiled_files.append(output_file)
                    success_count += 1
                progress.advance(task)

        console.print(f"  [green]✓[/green] Decompiled {success_count}/{len(files_to_decompile)} files")
        return success_count > 0

    def run(self) -> bool:
        # execute full auto-RE pipeline
        console.print(f"\n[bold magenta]═══ ZeroPy Auto-RE Pipeline ═══[/bold magenta]")
        console.print(f"Target: [cyan]{self.target}[/cyan]")
        console.print(f"Output: [cyan]{self.output_dir}[/cyan]")

        try:
            # step 1: Analyze
            file_type = self.analyze()

            # step 2: Extract (if needed)
            if not self.extract(file_type):
                return False

            # step 3: Decompile
            if not self.decompile(file_type):
                return False

            console.print("\n[bold green]═══ Reverse Engineering Complete ═══[/bold green]")
            console.print(f"Decompiled files: {len(self.decompiled_files)}")
            console.print(f"Output directory: {self.output_dir}")

            return True

        except Exception as e:
            logger.error(f"Auto-RE failed: {e}")
            console.print(f"\n[bold red]✗ Error:[/bold red] {e}")
            return False


def auto_reverse_engineer(target: Path, output_dir: Path) -> bool:
    auto_re = AutoReverseEngineer(target, output_dir)
    return auto_re.run()
