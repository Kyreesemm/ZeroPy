# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import os
import sys
from pathlib import Path
from typing import Optional

# critical: set environment variables BEFORE any imports
MODELS_DIR = Path(__file__).parent.parent.parent / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# set all possible environment variables for HuggingFace
os.environ['HF_HOME'] = str(MODELS_DIR)
os.environ['TRANSFORMERS_CACHE'] = str(MODELS_DIR)
os.environ['HF_HUB_CACHE'] = str(MODELS_DIR)
os.environ['TORCH_HOME'] = str(MODELS_DIR)
os.environ['HF_DATASETS_CACHE'] = str(MODELS_DIR)
os.environ['HUGGINGFACE_HUB_CACHE'] = str(MODELS_DIR)
os.environ['XDG_CACHE_HOME'] = str(MODELS_DIR)

# disable telemetry and progress bars
os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ.setdefault('HF_HUB_OFFLINE', '1')

# add PyLingual to path AFTER setting environment variables
PYLINGUAL_PATH = Path(__file__).parent.parent.parent / "sources" / "pylingual"
if PYLINGUAL_PATH.exists():
    sys.path.insert(0, str(PYLINGUAL_PATH))


def decompile_file(pyc_path: Path, output_path: Path) -> bool:
    try:
        print("[1/5] Loading PyLingual modules...", file=sys.stderr, flush=True)

        # import necessary modules
        from pylingual.decompiler import Decompiler
        from pylingual.editable_bytecode import PYCFile
        from pylingual.models import load_models

        print("[2/5] Loading .pyc file...", file=sys.stderr, flush=True)

        # patch PYCFile to work with new xdis version
        import pylingual.editable_bytecode.PYCFile as pyc_module
        from xdis.load import load_module, load_module_from_file_object

        original_init = PYCFile.__init__

        def patched_init(self, source, name_prefix=None):
            from pylingual.utils.version import PythonVersion
            from pylingual.editable_bytecode import EditableBytecode
            import xdis.opcodes
            from io import BytesIO
            import pathlib

            self.pyc_path = None
            self.source = source
            source_tuple = (None, None, None, None, None, None, None)

            if isinstance(source, bytes):
                source = BytesIO(source)
                result = load_module_from_file_object(source)
            elif isinstance(source, pathlib.Path) or isinstance(source, str):
                result = load_module(str(source))
                self.pyc_path = source if isinstance(source, pathlib.Path) else pathlib.Path(source)
            elif source is not None:
                result = load_module(source)

            # handle any number of returned values
            if len(result) >= 7:
                version, self.timestamp, self.magic, self.code, self.ispypy, self.source_size, self.sip_hash = result[:7]
            else:
                raise ValueError(f"Unexpected result length: {len(result)}")

            self.version = PythonVersion(version)
            opcode = getattr(xdis.opcodes, f"opcode_{self.version[0]}{self.version[1]}")

            EditableBytecode.__init__(
                self,
                self.code,
                opcode,
                self.version,
                name_prefix=name_prefix,
            )

        # apply patch
        PYCFile.__init__ = patched_init

        # patch CFG to fix bugs with removing non-existent edges
        from pylingual.control_flow_reconstruction.cfg import CFG
        import networkx as nx
        import itertools
        from pylingual.control_flow_reconstruction.cfg import EdgeKind

        def patched_create_dominator_tree(self):
            self._dt = nx.create_empty_copy(self)
            self._dt.add_edges_from(nx.immediate_dominators(self, self.start).items())

            # check if edge exists before removing
            if self._dt.has_edge(self.start, self.start):
                self._dt.remove_edge(self.start, self.start)

            self._dr = nx.transitive_closure_dag(self._dt.reverse())

        def patched_cdg(self):
            self.add_nodes_from([self.start, self.end])
            self.add_edges_from((self.start, n, EdgeKind.Meta.prop()) for n in self.nodes if self.in_degree(n) == 0)
            self.add_edges_from((n, self.end, EdgeKind.Meta.prop()) for n in self.nodes if all(e["kind"] is EdgeKind.Exception for _, _, e in self.out_edges(n, data=True)))
            pdt = nx.create_empty_copy(self)
            pdt.add_edges_from((B, A) for A, B in nx.immediate_dominators(self.reverse(), self.end).items())

            # check if edge exists before removing
            if pdt.has_edge(self.end, self.end):
                pdt.remove_edge(self.end, self.end)

            pdr = nx.transitive_closure_dag(pdt)
            postdominates = lambda A, B: pdr.has_edge(A, B) or A == B
            control_dependent = lambda A, B: 0 < sum(postdominates(A, succ) for succ in self.successors(B)) < self.out_degree(B)
            cdg = nx.create_empty_copy(self)
            cdg.add_edges_from((B, A, {"kind": EdgeKind.Fall}) for A, B in itertools.product(self.nodes, self.nodes) if A != B and control_dependent(A, B))
            cdg.remove_node(self.end)
            start_nodes = [n for n in cdg.nodes if cdg.in_degree(n) == 0 and n != self.start]
            cdg.add_edges_from(((self.start, n) for n in start_nodes), kind=EdgeKind.Fall)
            return cdg

        CFG._create_dominator_tree = patched_create_dominator_tree
        CFG.cdg = patched_cdg

        # load .pyc file
        pyc = PYCFile(str(pyc_path))

        print(f"    Detected Python version: {pyc.version}", file=sys.stderr, flush=True)

        print("[3/5] Loading ML models from local cache...", file=sys.stderr, flush=True)
        print(f"    Models directory: {MODELS_DIR}", file=sys.stderr, flush=True)

        # check for cached models matching the detected Python version
        version_tag = f"py{pyc.version[0]}{pyc.version[1]}"
        expected_model_dirs = [
            d for d in MODELS_DIR.glob(f"models--*--{version_tag}-*")
            if (d / "snapshots").exists() and any((d / "snapshots").iterdir())
        ]
        if expected_model_dirs:
            print(f"    Found {len(expected_model_dirs)} cached model component(s) for Python {pyc.version[0]}.{pyc.version[1]}", file=sys.stderr, flush=True)
        elif os.environ.get('HF_HUB_OFFLINE') == '1':
            print(
                f"    ERROR: No cached models found for Python {pyc.version[0]}.{pyc.version[1]}. "
                f"Run 'zeropy models download {pyc.version[0]}.{pyc.version[1]}' first (or use Model Manager in CUI).",
                file=sys.stderr,
                flush=True,
            )
            return False
        else:
            print(f"    WARNING: No cached models found for Python {pyc.version[0]}.{pyc.version[1]}; attempting download.", file=sys.stderr, flush=True)

        # path to PyLingual config
        config_path = PYLINGUAL_PATH / "pylingual" / "decompiler_config.yaml"

        # load models (should use local cache)
        segmenter, translator = load_models(config_file=config_path, version=pyc.version)

        print("    Models loaded successfully", file=sys.stderr, flush=True)

        print("[4/5] Decompiling bytecode...", file=sys.stderr, flush=True)

        # create decompiler
        decompiler = Decompiler(
            pyc=pyc,
            segmenter=segmenter,
            translator=translator,
            version=pyc.version,
            top_k=5,
            trust_lnotab=True
        )

        # decompile (use __call__, not decompile)
        result = decompiler()

        print("[5/5] Saving result...", file=sys.stderr, flush=True)

        # save result
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(result.decompiled_source)

        print("✓ Decompilation complete!", file=sys.stderr, flush=True)
        return True

    except Exception as e:
        import traceback
        print(f"\n✗ PyLingual wrapper error: {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return False


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python pylingual_wrapper.py <input.pyc> <output.py>")
        sys.exit(1)

    input_file = Path(sys.argv[1])
    output_file = Path(sys.argv[2])

    success = decompile_file(input_file, output_file)
    sys.exit(0 if success else 1)
