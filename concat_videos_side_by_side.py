"""
Concatenate multiple videos side-by-side using imageio.
Videos of differing lengths are truncated to the shortest one.

Usage:
    python concat_videos_side_by_side.py output.mp4 video1.mp4 video2.mp4 [video3.mp4 ...]
"""

import sys
import numpy as np
import imageio.v3 as iio
from fractions import Fraction


def get_video_meta(path: str) -> dict:
    props = iio.improps(path, plugin="pyav")
    meta = iio.immeta(path, plugin="pyav")
    return {
        "shape": props.shape,       # (n_frames, height, width, channels)
        "fps": meta.get("fps", 30),
    }


def concat_side_by_side(output_path: str, input_paths: list[str]) -> None:
    if len(input_paths) < 2:
        raise ValueError("Provide at least two input videos.")

    metas = [get_video_meta(p) for p in input_paths]

    # Use the shortest video's frame count; validate heights match
    n_frames = min(m["shape"][0] for m in metas)
    height = metas[0]["shape"][1]
    fps = metas[0]["fps"]

    for i, m in enumerate(metas[1:], start=1):
        if m["shape"][1] != height:
            raise ValueError(
                f"Height mismatch: '{input_paths[0]}' has height {height} "
                f"but '{input_paths[i]}' has height {m['shape'][1]}."
            )

    frame_counts = {p: m["shape"][0] for p, m in zip(input_paths, metas)}
    if len(set(frame_counts.values())) > 1:
        print(f"Note: videos have differing lengths {frame_counts}; "
              f"truncating to {n_frames} frames.")

    fps_value = float(Fraction(fps).limit_denominator(1000))

    readers = [iio.imiter(p, plugin="pyav") for p in input_paths]

    with iio.imopen(output_path, "w", plugin="pyav") as writer:
        writer.init_video_stream("libx264", fps=fps_value)

        for frames in zip(*readers):
            # frames is a tuple of (H, W, C) arrays — stack horizontally
            combined = np.concatenate(frames, axis=1)
            writer.write_frame(combined)

    print(f"Saved: {output_path}  ({n_frames} frames, {fps_value} fps, "
          f"{len(input_paths)} videos side-by-side)")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(1)

    output = sys.argv[1]
    inputs = sys.argv[2:]
    concat_side_by_side(output, inputs)
