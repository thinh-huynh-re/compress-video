#!/usr/bin/env python3
"""
Video trimming and compression script using FFmpeg (optional audio, reduced resolution).
Usage: python trim_compress_video.py <input> <start_time> <end_time> <output> [--ext mp4 mkv ...]

Supports both single file and folder (batch) mode.
"""

import sys
import subprocess
import os
import argparse
from pathlib import Path


DEFAULT_EXTENSIONS = {'.mp4', '.mkv', '.avi', '.mov', '.webm', '.flv', '.ts'}


def get_video_dimensions(input_path):
    """Return effective (width, height) after accounting for rotation metadata."""
    import json
    result = subprocess.run(
        [
            'ffprobe', '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height:stream_side_data=rotation',
            '-of', 'json',
            input_path,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    data = json.loads(result.stdout)
    stream = data['streams'][0]
    w, h = stream['width'], stream['height']
    rotation = 0
    for side_data in stream.get('side_data_list', []):
        if 'rotation' in side_data:
            rotation = side_data['rotation']
            break
    if abs(rotation) % 180 == 90:
        w, h = h, w
    return w, h


def get_video_fps(input_path):
    """Return the frame rate (frames per second) of the video using ffprobe."""
    from fractions import Fraction
    result = subprocess.run(
        [
            'ffprobe', '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=r_frame_rate',
            '-of', 'csv=p=0',
            input_path,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    fps_str = result.stdout.strip().split(',')[0]
    return float(Fraction(fps_str))


def get_video_duration(input_path):
    """Return duration in seconds of the video using ffprobe."""
    result = subprocess.run(
        [
            'ffprobe', '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'csv=p=0',
            input_path,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return float(result.stdout.strip())


def trim_and_compress_video(input_path, start_time, end_time, output_path, disable_audio=False, preserve_resolution=False):
    """
    Trim and compress a single video using FFmpeg with reduced resolution and optional audio.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")

    if start_time is None:
        start_time = 0
    if end_time is None:
        end_time = get_video_duration(input_path)

    duration = end_time - start_time
    if duration <= 0:
        raise ValueError("End time must be greater than start time")

    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    command = [
        'ffmpeg',
        '-ss', str(start_time),
        '-i', input_path,
        '-t', str(duration),
    ]

    if not preserve_resolution:
        width, height = get_video_dimensions(input_path)
        scale = 'scale=720:1280' if height > width else 'scale=1280:720'
        command.extend(['-vf', scale])

    fps = get_video_fps(input_path)
    if fps > 60:
        command.extend(['-r', '60'])

    command.extend([
        '-c:v', 'libx264',
        '-crf', '23',
        '-preset', 'medium'
    ])

    if disable_audio:
        command.append('-an')
    else:
        command.extend(['-c:a', 'aac'])

    command.extend(['-y', output_path])

    print(f"\n  Input : {input_path}")
    print(f"  Range : {start_time}s → {end_time}s ({duration}s)")
    print(f"  Output: {output_path}")

    try:
        subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True
        )
        print("  ✓ Done")
        return True

    except subprocess.CalledProcessError as e:
        print(f"  ✗ FFmpeg error:\n{e.stderr}")
        return False

    except FileNotFoundError:
        print("  ✗ FFmpeg not found. Install it:")
        print("      Ubuntu/Debian : sudo apt-get install ffmpeg")
        print("      macOS         : brew install ffmpeg")
        print("      Windows       : https://ffmpeg.org/download.html")
        raise


def collect_videos(folder, extensions):
    """Recursively collect video files matching given extensions."""
    exts = {e if e.startswith('.') else f'.{e}' for e in extensions}
    return sorted(p for p in Path(folder).rglob('*') if p.suffix.lower() in exts)


def process_folder(input_folder, start_time, end_time, output_folder, extensions, disable_audio=False, preserve_resolution=False):
    videos = collect_videos(input_folder, extensions)

    if not videos:
        print(f"No video files found in: {input_folder}")
        print(f"Extensions searched: {', '.join(sorted(extensions))}")
        return

    print(f"Found {len(videos)} video(s) in '{input_folder}'")
    print(f"Output folder: '{output_folder}'\n{'─'*50}")

    success, failed = 0, []
    for video in videos:
        # Preserve relative folder structure under output_folder
        rel = video.relative_to(input_folder)
        out_path = Path(output_folder) / rel.with_name('compressed_' + rel.stem + '.mp4')

        ok = trim_and_compress_video(str(video), start_time, end_time, str(out_path), disable_audio, preserve_resolution)
        if ok:
            success += 1
        else:
            failed.append(str(video))

    print(f"\n{'─'*50}")
    print(f"✓ Success: {success}/{len(videos)}")
    if failed:
        print(f"✗ Failed  ({len(failed)}):")
        for f in failed:
            print(f"    {f}")


def main():
    parser = argparse.ArgumentParser(
        description="Trim & compress video(s) — single file or entire folder.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            "Examples:\n"
            "  # Single file (full video)\n"
            "  python trim_compress_video.py input.mp4 output.mp4\n\n"
            "  # Single file with trim\n"
            "  python trim_compress_video.py input.mp4 output.mp4 --start 5 --end 30\n\n"
            "  # Folder (all default extensions)\n"
            "  python trim_compress_video.py videos/ out/\n\n"
            "  # Folder with specific extensions\n"
            "  python trim_compress_video.py videos/ out/ --ext mp4 mkv mov\n"
        )
    )
    parser.add_argument('input',  help="Input video file or folder path")
    parser.add_argument('output', help="Output video file or folder path")
    parser.add_argument('--start', type=float, default=None, metavar='S', help="Start time in seconds (default: 0)")
    parser.add_argument('--end',   type=float, default=None, metavar='S', help="End time in seconds (default: end of video)")
    parser.add_argument('--disable-audio', action='store_true', help="Disable audio stream (default: enabled)")
    parser.add_argument('--preserve-resolution', action='store_true', help="Preserve the current resolution (without scaling up or down)")
    parser.add_argument(
        '--ext', nargs='+', metavar='EXT',
        help=(
            "File extensions to process when input is a folder.\n"
            f"Defaults: {' '.join(sorted(DEFAULT_EXTENSIONS))}"
        )
    )
    args = parser.parse_args()

    extensions = set(args.ext) if args.ext else DEFAULT_EXTENSIONS

    input_path = Path(args.input)

    try:
        if input_path.is_dir():
            process_folder(
                str(input_path),
                args.start,
                args.end,
                args.output,
                extensions,
                args.disable_audio,
                args.preserve_resolution
            )
        elif input_path.is_file():
            trim_and_compress_video(str(input_path), args.start, args.end, args.output, args.disable_audio, args.preserve_resolution)
        else:
            print(f"Error: '{args.input}' is not a valid file or folder.")
            sys.exit(1)

    except Exception as e:
        print(f"\nFailed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
