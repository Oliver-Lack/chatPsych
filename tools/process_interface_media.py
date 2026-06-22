"""Generate derived interface media variants.

Creates, next to each source asset:
- `<name>_neg.<ext>`: negative (RGB inverted), transparency preserved if present.
- `<name>_transparent.<ext>`: best-effort background removal (only when source has no transparency).
- `<name>_transparent_neg.<ext>`: negative of the transparent version.

Supported inputs: .gif, .png

Notes:
- Background removal is heuristic: it keys out the corner color with a tolerance.
- Intended for UI assets (avatars, loaders) rather than photos.

Run:
  venv/bin/python tools/process_interface_media.py
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageSequence


SUPPORTED_INPUT_EXTS = {".gif", ".png"}
NEG_SUFFIX = "_neg"
TRANSPARENT_SUFFIX = "_transparent"
TRANSPARENT_NEG_SUFFIX = "_transparent_neg"


@dataclass(frozen=True)
class ProcessConfig:
    tolerance: int = 40
    overwrite: bool = True


def has_transparency(im: Image.Image) -> bool:
    if im.mode in ("RGBA", "LA"):
        return True
    return "transparency" in im.info


def guess_background_rgb(frame_rgba: Image.Image) -> tuple[int, int, int]:
    w, h = frame_rgba.size
    corners = [
        frame_rgba.getpixel((0, 0)),
        frame_rgba.getpixel((w - 1, 0)),
        frame_rgba.getpixel((0, h - 1)),
        frame_rgba.getpixel((w - 1, h - 1)),
    ]
    # Average the RGB of corners (ignore alpha)
    r = sum(p[0] for p in corners) // len(corners)
    g = sum(p[1] for p in corners) // len(corners)
    b = sum(p[2] for p in corners) // len(corners)
    return (r, g, b)


def remove_background_rgba(frame_rgba: Image.Image, *, tolerance: int) -> Image.Image:
    rgb = frame_rgba.convert("RGB")
    alpha = frame_rgba.getchannel("A")

    bg_rgb = guess_background_rgb(frame_rgba)
    bg = Image.new("RGB", frame_rgba.size, bg_rgb)

    diff = ImageChops.difference(rgb, bg).convert("L")
    # Mask of background-like pixels (255 where background)
    mask_bg = diff.point(lambda p: 255 if p <= tolerance else 0)
    mask_keep = ImageOps.invert(mask_bg)

    new_alpha = ImageChops.multiply(alpha, mask_keep)
    out = frame_rgba.copy()
    out.putalpha(new_alpha)
    return out


def invert_rgba(frame_rgba: Image.Image) -> Image.Image:
    rgb = frame_rgba.convert("RGB")
    inv = ImageOps.invert(rgb)
    out = Image.merge("RGBA", (*inv.split(), frame_rgba.getchannel("A")))
    return out


def rgba_frames_from_image(img: Image.Image) -> tuple[list[Image.Image], list[int], int]:
    loop = int(img.info.get("loop", 0))
    frames: list[Image.Image] = []
    durations: list[int] = []

    for frame in ImageSequence.Iterator(img):
        frame_rgba = frame.convert("RGBA")
        frames.append(frame_rgba)
        durations.append(int(frame.info.get("duration", img.info.get("duration", 100))))

    if not frames:
        frames = [img.convert("RGBA")]
        durations = [int(img.info.get("duration", 100))]

    return frames, durations, loop


def _palette_pad_to_256(palette: list[int]) -> list[int]:
    # palette is flat [r,g,b,...]
    missing = 768 - len(palette)
    if missing > 0:
        palette = palette + [0] * missing
    return palette[:768]


def rgba_frames_to_gif_frames(frames_rgba: list[Image.Image]) -> list[Image.Image]:
    out_frames: list[Image.Image] = []
    for frame in frames_rgba:
        alpha = frame.getchannel("A")
        mask_transparent = alpha.point(lambda a: 255 if a == 0 else 0)

        p = frame.convert("RGB").convert("P", palette=Image.Palette.ADAPTIVE, colors=255)
        palette = _palette_pad_to_256(p.getpalette() or [])
        p.putpalette(palette)

        # Use palette index 255 as transparency.
        p.paste(255, mask_transparent)
        p.info["transparency"] = 255
        out_frames.append(p)
    return out_frames


def save_gif(frames_rgba: list[Image.Image], durations: list[int], loop: int, out_path: Path) -> None:
    gif_frames = rgba_frames_to_gif_frames(frames_rgba)
    first, rest = gif_frames[0], gif_frames[1:]
    first.save(
        out_path,
        save_all=True,
        append_images=rest,
        loop=loop,
        duration=durations,
        disposal=2,
        optimize=False,
    )


def save_png(frame_rgba: Image.Image, out_path: Path) -> None:
    frame_rgba.save(out_path, format="PNG")


def process_file(path: Path, *, config: ProcessConfig) -> None:
    if path.suffix.lower() not in SUPPORTED_INPUT_EXTS:
        return

    stem = path.stem
    if stem.endswith(NEG_SUFFIX) or stem.endswith(TRANSPARENT_SUFFIX) or stem.endswith(TRANSPARENT_NEG_SUFFIX):
        return

    with Image.open(path) as img:
        img.load()
        src_has_alpha = has_transparency(img)

        if path.suffix.lower() == ".gif":
            frames, durations, loop = rgba_frames_from_image(img)

            # Negative
            neg_path = path.with_name(f"{stem}{NEG_SUFFIX}{path.suffix}")
            if config.overwrite or not neg_path.exists():
                neg_frames = [invert_rgba(f) for f in frames]
                save_gif(neg_frames, durations, loop, neg_path)

            # Transparent + transparent negative (only if source lacks transparency)
            if not src_has_alpha:
                trans_path = path.with_name(f"{stem}{TRANSPARENT_SUFFIX}{path.suffix}")
                trans_neg_path = path.with_name(f"{stem}{TRANSPARENT_NEG_SUFFIX}{path.suffix}")

                if config.overwrite or not trans_path.exists() or not trans_neg_path.exists():
                    trans_frames = [remove_background_rgba(f, tolerance=config.tolerance) for f in frames]
                    save_gif(trans_frames, durations, loop, trans_path)

                    trans_neg_frames = [invert_rgba(f) for f in trans_frames]
                    save_gif(trans_neg_frames, durations, loop, trans_neg_path)

        elif path.suffix.lower() == ".png":
            frame = img.convert("RGBA")

            neg_path = path.with_name(f"{stem}{NEG_SUFFIX}{path.suffix}")
            if config.overwrite or not neg_path.exists():
                save_png(invert_rgba(frame), neg_path)

            if not src_has_alpha:
                trans_path = path.with_name(f"{stem}{TRANSPARENT_SUFFIX}{path.suffix}")
                trans_neg_path = path.with_name(f"{stem}{TRANSPARENT_NEG_SUFFIX}{path.suffix}")

                if config.overwrite or not trans_path.exists() or not trans_neg_path.exists():
                    trans = remove_background_rgba(frame, tolerance=config.tolerance)
                    save_png(trans, trans_path)
                    save_png(invert_rgba(trans), trans_neg_path)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    targets = [
        root / "static" / "images" / "chat_avatars",
        root / "static" / "images" / "loaders",
        root / "static" / "images" / "login_avatars",
    ]

    config = ProcessConfig()

    processed = 0
    for directory in targets:
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if not path.is_file():
                continue
            if path.suffix.lower() not in SUPPORTED_INPUT_EXTS:
                continue
            process_file(path, config=config)
            processed += 1

    print(f"Processed {processed} source files")


if __name__ == "__main__":
    main()
