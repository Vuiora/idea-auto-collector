"""Create a platform-appropriate archive for a desktop release asset."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def _archive_stem(output: Path, archive_format: str) -> Path:
    name = output.name
    suffix = ".zip" if archive_format == "zip" else ".tar.gz"
    if not name.endswith(suffix):
        raise ValueError(f"输出文件应以 {suffix} 结尾")
    return output.with_name(name[: -len(suffix)])


def create_archive(source: Path, output: Path, archive_format: str) -> Path:
    source = source.resolve()
    output = output.resolve()
    if not source.is_dir():
        raise FileNotFoundError(f"打包目录不存在: {source}")
    if archive_format not in {"zip", "gztar"}:
        raise ValueError("archive_format 必须是 zip 或 gztar")

    output.parent.mkdir(parents=True, exist_ok=True)
    generated = Path(
        shutil.make_archive(
            str(_archive_stem(output, archive_format)),
            archive_format,
            root_dir=source.parent,
            base_dir=source.name,
        )
    )
    if generated != output:
        if output.exists():
            output.unlink()
        generated.replace(output)
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="创建桌面发布压缩包")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--format", choices=("zip", "gztar"), required=True)
    args = parser.parse_args(argv)
    archive = create_archive(args.source, args.output, args.format)
    print(f"Created release archive: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
