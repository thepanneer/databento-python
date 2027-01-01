import os
from pathlib import Path

import pytest
import zstandard

from databento.common.dbnstore import DBNStore


DATA = Path(__file__).parent / "data" / "GLBX.MDP3" / "test_data.trades.dbn.zst"


def make_source(tmp_path: Path, source_compressed: bool) -> Path:
    data = DATA.read_bytes()
    if not source_compressed:
        data = zstandard.ZstdDecompressor().decompress(data, max_output_size=100_000_000)
    source = tmp_path / "source.dbn"
    source.write_bytes(data)
    return source


@pytest.mark.parametrize("source_compressed", [False, True])
@pytest.mark.parametrize("compression", [None, "none", "zstd"])
@pytest.mark.parametrize("alias", ["same", "symlink", "hardlink"])
def test_to_file_rejects_source_file(
    tmp_path: Path,
    source_compressed: bool,
    compression: str | None,
    alias: str,
) -> None:
    source = make_source(tmp_path, source_compressed)
    original = source.read_bytes()
    target = source
    if alias != "same":
        target = tmp_path / "alias.dbn"
        if alias == "symlink":
            target.symlink_to(source)
        else:
            os.link(source, target)

    store = DBNStore.from_file(source)
    with pytest.raises(ValueError, match="input file cannot be the same"):
        store.to_file(target, compression=compression)

    assert source.read_bytes() == original


def test_to_file_other_path_and_memory(tmp_path: Path) -> None:
    source = make_source(tmp_path, True)
    original = source.read_bytes()
    target = tmp_path / "output.dbn"

    DBNStore.from_file(source).to_file(target)
    assert target.read_bytes() == original

    target.write_bytes(b"previous contents")
    DBNStore.from_file(source).to_file(target)
    assert target.read_bytes() == original

    with pytest.raises(FileExistsError):
        DBNStore.from_file(source).to_file(source, mode="x")

    DBNStore.from_bytes(original).to_file(source)
    assert source.read_bytes() == original
