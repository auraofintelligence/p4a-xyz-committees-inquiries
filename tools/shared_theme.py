"""Verified local sources and shared P4A theme delivery.

The stylesheet query is a cache-version token, not an immutable resource pin.
Publishing must separately verify the expected live stylesheet and font bytes,
MIME types and font CORS. CI performs no network requests.
"""
from pathlib import Path
import hashlib

SOURCE_ASSETS = {
    "styles.css": (138760, "0752bea9d7592efc15e93de411b508b9a2379b66e63c3b837808ca05114b1a7f"),
    "assets/fonts/archivo-var.woff2": (90104, "e3a28eade21a900c7155a247757f4b2834c07bb7ef07ad7efa55cebaac1e8f5e"),
    "assets/fonts/jetbrains-mono-var.woff2": (40404, "18be452724bfdc236c074ca94a249a7f41a86752c7d04ab258ce9ed5651f6a7e"),
    "assets/fonts/archivo-OFL.txt": (4388, "108b4e57c9c796d3d38d0428ca7ee39de47ad93187302718d9b2d8864b9b716b"),
    "assets/fonts/jetbrains-mono-OFL.txt": (4399, "b2fe5e8987594e9ffd1d2ca52a2f5d73eb8335243893c5d6254b5ad69269591d"),
}
FONT_PATHS = ("assets/fonts/archivo-var.woff2", "assets/fonts/jetbrains-mono-var.woff2")
LICENSE_PATHS = ("assets/fonts/archivo-OFL.txt", "assets/fonts/jetbrains-mono-OFL.txt")
EXPECTED_MAIN_CSS_SHA256 = "52c466b91e473ceea7501f0dcfb76c9440684cd1bce8c170db9221776791f7eb"
SHARED_STYLESHEET_URL = "https://p4a.xyz/styles.css?theme=" + EXPECTED_MAIN_CSS_SHA256[:12]
STYLESHEET_STUB = ('@import url("' + SHARED_STYLESHEET_URL + '");\n').encode("ascii")

def checked_source_assets(root):
    """Reject source drift without changing any source file."""
    values = {}
    for relative, (length, digest) in SOURCE_ASSETS.items():
        raw = (Path(root) / relative).read_bytes()
        assert len(raw) == length and hashlib.sha256(raw).hexdigest() == digest, "Reviewed theme source changed: " + relative
        values[relative] = raw
    return values

def write_shared_theme(root, out):
    """Write a fixed import and omit only reviewed duplicate font outputs."""
    values = checked_source_assets(root)
    out = Path(out)
    obsolete = []
    for relative in FONT_PATHS:
        target = out / relative
        if target.exists() or target.is_symlink():
            assert target.is_file() and not target.is_symlink(), "Unexpected font output type: " + relative
            assert target.read_bytes() == values[relative], "Unreviewed generated font output: " + relative
            obsolete.append(target)
    for target in obsolete:
        target.unlink()
    (out / "styles.css").write_bytes(STYLESHEET_STUB)

def validate_shared_theme(root, out, theme_sha256):
    """Check the explicit shared-delivery contract without network access."""
    values = checked_source_assets(root)
    out = Path(out)
    assert theme_sha256 == SOURCE_ASSETS["styles.css"][1], "Registry theme source pin changed"
    assert (out / "styles.css").read_bytes() == STYLESHEET_STUB, "Generated shared stylesheet import changed"
    for relative in FONT_PATHS:
        target = out / relative
        assert not target.exists() and not target.is_symlink(), "Duplicate font remains in artifact: " + relative
    for relative in LICENSE_PATHS:
        assert (out / relative).read_bytes() == values[relative], "Font licence changed: " + relative
