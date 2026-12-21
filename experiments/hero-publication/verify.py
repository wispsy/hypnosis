"""Verify an allowlisted native HERO distribution without writing to the Hub."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path

from thoughtform import GenerationConfig
from thoughtform.artifacts import load_artifact
from thoughtformula import parameter_count


REQUIRED = {"README.md", "provenance.json", "evaluation.json"}
OPTIONAL = {"LICENSE.md", "NOTICE.md", "training-curves.json"}
HUB_FILES = {".gitattributes", ".cache"}


def release_manifest(directory, sidecar_name):
    if Path(sidecar_name).name != sidecar_name or not sidecar_name.endswith(".json"):
        raise ValueError("Select the native sidecar by its filename")
    sidecar = directory / sidecar_name
    if sidecar.is_symlink() or not sidecar.is_file():
        raise ValueError("Select an ordinary native sidecar")
    artifact = load_artifact(sidecar)
    checkpoint = artifact.receipt["checkpoint"]["file"]
    if not checkpoint.endswith(".tft"):
        raise ValueError("Expected a native TFT checkpoint")
    required = REQUIRED | {sidecar_name, checkpoint}
    present = {path.name for path in directory.iterdir()} - HUB_FILES - {"SHA256SUMS"}
    if not required <= present <= required | OPTIONAL:
        raise ValueError(f"Missing files {sorted(required - present)}, extra files {sorted(present - required - OPTIONAL)}")
    lines = []
    for name in sorted(present):
        path = directory / name
        if path.is_symlink() or not path.is_file() or not name.isascii() or not all(
            char.isalnum() or char in "-_." for char in name
        ):
            raise ValueError(f"Unexpected artifact filename or file type {name!r}")
        with path.open("rb") as stream:
            lines.append(f"{file_digest(stream, 'sha256').hexdigest()}  {name}\n")
    generation = GenerationConfig(max_new_tokens=8, temperature=0)
    first = list(artifact.adapter(generation=generation).stream("The "))
    second = list(artifact.adapter(generation=generation).stream("The "))
    if first != second:
        raise ValueError("Greedy inference differed between repeated runs")
    result = {
        "model_id": artifact.recipe.model_id,
        "recipe_version": artifact.recipe.version,
        "artifact_schema": artifact.receipt["schema"],
        "parameter_count": parameter_count(artifact.model),
        "checkpoint_sha256": artifact.receipt["checkpoint"]["sha256"],
        "tokenizer_sha256": artifact.receipt["tokenizer_sha256"],
        "optimizer_step": artifact.state.step,
        "smoke_prompt": "The ",
        "smoke_token_ids": [token.token_id for token in first],
    }
    return "".join(lines), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("sidecar")
    parser.add_argument("--write-checksums", action="store_true")
    args = parser.parse_args()
    manifest, result = release_manifest(args.directory, args.sidecar)
    checksums = args.directory / "SHA256SUMS"
    if args.write_checksums:
        with checksums.open("x", encoding="ascii", newline="\n") as stream:
            stream.write(manifest)
    elif checksums.is_symlink() or checksums.read_bytes() != manifest.encode("ascii"):
        raise ValueError("SHA256SUMS differs from the verified release bytes")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
