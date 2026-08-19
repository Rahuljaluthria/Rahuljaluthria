"""
RAHUL 3D ASCII Wordmark
-----------------------

Generates an extruded 3D ASCII wordmark as an SVG.

Designed for GitHub README usage:
- No JavaScript
- SVG SMIL animation only
- Windows-friendly font path
- RAHUL as the default wordmark
- Subtle 3D rocking animation
"""

import argparse
import html
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont


HERE = os.path.dirname(os.path.abspath(__file__))


# ============================================================
# CONFIGURATION
# ============================================================

# More columns because RAHUL has 5 letters.
COLS = int(os.environ.get("WORDMARK_COLS", 64))

# Extra empty rows around the word.
ROW_MARGIN = int(os.environ.get("WORDMARK_ROW_MARGIN", 5))

# ASCII cell proportions.
CELL_W = 9.0
CELL_H = 15.5

# Windows font.
# Arial Bold is available on normal Windows installations.
FONT_PATH = os.environ.get(
    "WORDMARK_FONT",
    "C:/Windows/Fonts/arialbd.ttf"
)

# TTF files only have one font face.
FONT_INDEX = int(
    os.environ.get("WORDMARK_FONT_INDEX", 0)
)

# Your wordmark.
TEXT = os.environ.get(
    "WORDMARK_TEXT",
    "RAHUL"
)

# Raster resolution used before converting to 3D.
MASK_H = 320

# Letter spacing.
TRACKING = 0.10

# Vertical line spacing.
LINE_GAP = 1.15

# Extrusion depth.
# Increased from the original so the 3D effect is more visible.
DEPTH_FRAC = 0.42

# Small X tilt.
TILT_DEG = float(
    os.environ.get("WORDMARK_TILT", 3.0)
)

# Camera.
CAM_DIST = 6.5
FOCAL = 4.35

# Keep the largest rotation inside the canvas.
FIT = 0.90


# ============================================================
# ASCII SHADING
# ============================================================

# Empty -> dense.
RAMP = " .`:-=+*csS#%@"

# Direction of the light.
LIGHT = np.array([
    -0.20,
    -0.45,
    -1.00
])

LIGHT = LIGHT / np.linalg.norm(LIGHT)

# Ambient illumination.
AMBIENT = 0.20

# Depth fog.
FOG = 0.24
FOG_SPAN = 0.65


# ============================================================
# TERMINAL VISUAL STYLE
# ============================================================

BG = "#0d1117"
BG2 = "#111722"

FRAME = "#30363d"

TITLE_TEXT = "#7d8590"

INK = "#c9d1d9"


PAD = 20

TITLEBAR_H = 30


# ============================================================
# BUILD 3D WORD SHELL
# ============================================================

def build_shell():

    probe = TEXT.replace("\n", "")

    font_size = MASK_H

    # Make sure the word fits inside the raster.
    for _ in range(40):

        font = ImageFont.truetype(
            FONT_PATH,
            font_size,
            index=FONT_INDEX
        )

        left, top, right, bottom = font.getbbox(
            probe
        )

        if bottom - top <= MASK_H:
            break

        font_size = int(
            font_size * 0.92
        )

    height = bottom - top

    tracking_px = int(
        round(TRACKING * font_size)
    )

    lines = TEXT.split("\n")

    line_height = int(
        round(height * LINE_GAP)
    )

    def line_width(text):

        return (
            sum(
                font.getlength(char)
                for char in text
            )
            + tracking_px * (len(text) - 1)
        )

    total_width = (
        int(
            round(
                max(
                    line_width(line)
                    for line in lines
                )
            )
        )
        + 16
    )

    total_height = (
        line_height * (len(lines) - 1)
        + height
        + 16
    )

    # --------------------------------------------------------
    # Render text to a monochrome mask.
    # --------------------------------------------------------

    image = Image.new(
        "L",
        (
            total_width,
            total_height
        ),
        0
    )

    draw = ImageDraw.Draw(image)

    for line_index, line in enumerate(lines):

        pen = (
            8.0
            + (
                total_width
                - 16
                - line_width(line)
            ) / 2.0
        )

        baseline = (
            -top
            + 8
            + line_index * line_height
        )

        for char in line:

            draw.text(
                (
                    pen,
                    baseline
                ),
                char,
                font=font,
                fill=255
            )

            pen += (
                font.getlength(char)
                + tracking_px
            )

    mask = np.array(image) > 127

    # Trim empty edges.
    xs = np.nonzero(
        mask.any(axis=0)
    )[0]

    ys = np.nonzero(
        mask.any(axis=1)
    )[0]

    mask = mask[
        ys[0]:ys[-1] + 1,
        xs[0]:xs[-1] + 1
    ]

    H, W = mask.shape

    depth = max(
        5,
        int(
            round(
                H * DEPTH_FRAC
            )
        )
    )

    # --------------------------------------------------------
    # Front and back caps.
    # --------------------------------------------------------

    cy, cx = np.nonzero(mask)

    points = []
    normals = []

    front = np.stack(
        [
            cx,
            cy,
            np.full_like(
                cx,
                -0.6,
                dtype=float
            )
        ],
        axis=1
    )

    points.append(front)

    normals.append(
        np.tile(
            [0.0, 0.0, -1.0],
            (
                len(front),
                1
            )
        )
    )

    back = np.stack(
        [
            cx,
            cy,
            np.full_like(
                cx,
                depth,
                dtype=float
            )
        ],
        axis=1
    ).astype(float)

    points.append(back)

    normals.append(
        np.tile(
            [0.0, 0.0, 1.0],
            (
                len(back),
                1
            )
        )
    )

    # --------------------------------------------------------
    # Extruded side walls.
    # --------------------------------------------------------

    padded = np.pad(
        mask,
        1
    )

    empty_right = ~padded[
        1:-1,
        2:
    ]

    empty_left = ~padded[
        1:-1,
        :-2
    ]

    empty_down = ~padded[
        2:,
        1:-1
    ]

    empty_up = ~padded[
        :-2,
        1:-1
    ]

    edge = (
        mask
        & (
            empty_right
            | empty_left
            | empty_down
            | empty_up
        )
    )

    ey, ex = np.nonzero(edge)

    nx = (
        empty_right[ey, ex].astype(float)
        -
        empty_left[ey, ex].astype(float)
    )

    ny = (
        empty_down[ey, ex].astype(float)
        -
        empty_up[ey, ex].astype(float)
    )

    length = np.sqrt(
        nx * nx
        +
        ny * ny
    )

    length[length == 0] = 1.0

    nx /= length
    ny /= length

    z_steps = np.linspace(
        0,
        depth,
        max(
            4,
            depth // 2
        )
    )

    for z in z_steps:

        points.append(
            np.stack(
                [
                    ex,
                    ey,
                    np.full_like(
                        ex,
                        z,
                        dtype=float
                    )
                ],
                axis=1
            )
        )

        normals.append(
            np.stack(
                [
                    nx,
                    ny,
                    np.zeros_like(nx)
                ],
                axis=1
            )
        )

    P = np.concatenate(
        points
    ).astype(
        np.float32
    )

    N = np.concatenate(
        normals
    ).astype(
        np.float32
    )

    # Center.
    P[:, 0] -= W / 2.0
    P[:, 1] -= H / 2.0
    P[:, 2] -= depth / 2.0

    # Normalize width.
    P /= float(W)

    return P, N


# ============================================================
# ROTATION
# ============================================================

def rot_y(angle):

    c = math.cos(angle)
    s = math.sin(angle)

    return np.array(
        [
            [c, 0, s],
            [0, 1, 0],
            [-s, 0, c]
        ],
        dtype=np.float32
    )


def rot_x(angle):

    c = math.cos(angle)
    s = math.sin(angle)

    return np.array(
        [
            [1, 0, 0],
            [0, c, -s],
            [0, s, c]
        ],
        dtype=np.float32
    )


# ============================================================
# PROJECT 3D → 2D
# ============================================================

def project(P, N, yaw):

    matrix = (
        rot_x(
            math.radians(
                TILT_DEG
            )
        )
        @
        rot_y(yaw)
    )

    p = P @ matrix.T

    n = N @ matrix.T

    # Camera looks from negative Z.
    visible = n[:, 2] < 0.0

    p = p[visible]
    n = n[visible]

    z = p[:, 2] + CAM_DIST

    perspective = FOCAL / z

    # Lambert shading.
    lambert = n @ LIGHT

    intensity = (
        AMBIENT
        +
        (1 - AMBIENT)
        *
        np.clip(
            lambert,
            0,
            1
        )
    )

    # Depth fog.
    t = np.clip(
        (z - CAM_DIST)
        / FOG_SPAN,
        -1,
        1
    )

    intensity *= (
        1
        -
        FOG
        *
        (t + 1.0)
        / 2.0
    )

    shade_index = np.clip(
        (
            intensity
            *
            (len(RAMP) - 1)
        ).round().astype(int),
        1,
        len(RAMP) - 1
    )

    return (
        p[:, 0] * perspective,
        p[:, 1] * perspective,
        z,
        shade_index
    )


# ============================================================
# FIT ALL FRAMES
# ============================================================

def fit(projected):

    global ROWS

    xs = np.concatenate(
        [
            frame[0]
            for frame in projected
        ]
    )

    ys = np.concatenate(
        [
            frame[1]
            for frame in projected
        ]
    )

    x0 = xs.min()
    x1 = xs.max()

    y0 = ys.min()
    y1 = ys.max()

    aspect_ratio = (
        CELL_W / CELL_H
    )

    scale = (
        FIT
        *
        (COLS - 1)
        /
        (x1 - x0)
    )

    ROWS = (
        int(
            math.ceil(
                (y1 - y0)
                *
                aspect_ratio
                *
                scale
            )
        )
        + 1
        + 2 * ROW_MARGIN
    )

    center_x = (
        (COLS - 1) / 2.0
        -
        (x0 + x1) / 2.0
        * scale
    )

    center_y = (
        (ROWS - 1) / 2.0
        -
        (y0 + y1) / 2.0
        * scale
        * aspect_ratio
    )

    return (
        scale,
        center_x,
        center_y
    )


# ============================================================
# RASTERIZE FRAME INTO ASCII
# ============================================================

def rasterize(
    projected,
    scale,
    center_x,
    center_y
):

    x, y, z, shade = projected

    col = np.round(
        center_x
        +
        x * scale
    ).astype(int)

    row = np.round(
        center_y
        +
        y
        * scale
        * (CELL_W / CELL_H)
    ).astype(int)

    valid = (
        (col >= 0)
        &
        (col < COLS)
        &
        (row >= 0)
        &
        (row < ROWS)
    )

    col = col[valid]
    row = row[valid]
    z = z[valid]
    shade = shade[valid]

    grid = np.zeros(
        (
            ROWS,
            COLS
        ),
        dtype=np.int8
    )

    # Far → near.
    order = np.argsort(-z)

    grid[
        row[order],
        col[order]
    ] = shade[order]

    return [
        "".join(
            RAMP[index]
            for index in line
        )
        for line in grid
    ]


# ============================================================
# SVG GENERATOR
# ============================================================

def emit(
    frames,
    mode,
    output,
    duration,
    reveal
):

    art_width = (
        COLS * CELL_W
    )

    art_height = (
        ROWS * CELL_H
    )

    canvas_width = (
        art_width
        +
        PAD * 2
    )

    canvas_height = (
        TITLEBAR_H
        +
        art_height
        +
        PAD
    )

    art_top = (
        TITLEBAR_H
        +
        PAD * 0.3
    )

    font_size = (
        CELL_H * 0.92
    )

    frame_count = len(frames)

    parts = [

        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{canvas_width:.0f}" '
            f'height="{canvas_height:.0f}" '
            f'viewBox="0 0 '
            f'{canvas_width:.0f} '
            f'{canvas_height:.0f}" '
            f'font-family="ui-monospace, '
            f'SFMono-Regular, Menlo, Consolas, monospace">'
        ),

        '<defs>',

        (
            '<linearGradient '
            'id="wordmark-bg" '
            'x1="0" y1="0" '
            'x2="0" y2="1">'
        ),

        (
            f'<stop offset="0" '
            f'stop-color="{BG2}"/>'
        ),

        (
            f'<stop offset="1" '
            f'stop-color="{BG}"/>'
        ),

        '</linearGradient>',

        '</defs>',

        (
            f'<rect '
            f'width="{canvas_width:.0f}" '
            f'height="{canvas_height:.0f}" '
            f'rx="12" '
            f'fill="url(#wordmark-bg)"/>'
        ),

        (
            f'<rect '
            f'x="0.5" y="0.5" '
            f'width="{canvas_width - 1:.0f}" '
            f'height="{canvas_height - 1:.0f}" '
            f'rx="12" '
            f'fill="none" '
            f'stroke="{FRAME}" '
            f'stroke-width="1"/>'
        ),

        (
            f'<line '
            f'x1="0" y1="{TITLEBAR_H}" '
            f'x2="{canvas_width:.0f}" '
            f'y2="{TITLEBAR_H}" '
            f'stroke="{FRAME}"/>'
        )
    ]

    # Terminal dots.
    for i, dot_color in enumerate(
        [
            "#ff5f56",
            "#ffbd2e",
            "#27c93f"
        ]
    ):

        parts.append(
            f'<circle '
            f'cx="{PAD + i * 15}" '
            f'cy="{TITLEBAR_H / 2}" '
            f'r="4.5" '
            f'fill="{dot_color}"/>'
        )

    # Terminal title.
    parts.append(
        (
            f'<text '
            f'x="{canvas_width / 2:.0f}" '
            f'y="{TITLEBAR_H / 2 + 4:.0f}" '
            f'fill="{TITLE_TEXT}" '
            f'font-size="11.5" '
            f'text-anchor="middle">'
            f'rahul@github: ~$ ./identity --render'
            f'</text>'
        )
    )

    # --------------------------------------------------------
    # Convert ASCII frame → SVG text.
    # --------------------------------------------------------

    def frame_group(
        rows,
        extra=""
    ):

        output_rows = []

        for row_index, line in enumerate(rows):

            stripped = line.rstrip()

            if not stripped.strip():
                continue

            leading_spaces = (
                len(stripped)
                -
                len(
                    stripped.lstrip(" ")
                )
            )

            body = stripped[
                leading_spaces:
            ]

            x = (
                PAD
                +
                leading_spaces
                * CELL_W
            )

            y = (
                art_top
                +
                row_index
                * CELL_H
                +
                CELL_H
                * 0.78
            )

            output_rows.append(
                (
                    f'<text '
                    f'xml:space="preserve" '
                    f'x="{x:.1f}" '
                    f'y="{y:.1f}" '
                    f'font-size="{font_size:.1f}" '
                    f'textLength="'
                    f'{len(body) * CELL_W:.1f}" '
                    f'lengthAdjust="spacing">'
                    f'{html.escape(body)}'
                    f'</text>'
                )
            )

        return (
            f'<g fill="{INK}"{extra}>'
            +
            "".join(output_rows)
            +
            '</g>'
        )

    # --------------------------------------------------------
    # STATIC
    # --------------------------------------------------------

    if mode == "static":

        parts.append(
            frame_group(
                frames[0]
            )
        )

        parts.append(
            '</svg>'
        )

        with open(
            output,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                "".join(parts)
            )

        print(
            "wrote",
            output
        )

        return

    # --------------------------------------------------------
    # Initial left → right reveal.
    # --------------------------------------------------------

    parts.append(
        (
            f'<clipPath id="wipe">'
            f'<rect '
            f'x="{PAD}" '
            f'y="{art_top:.1f}" '
            f'height="{art_height:.1f}" '
            f'width="0">'
            f'<animate '
            f'attributeName="width" '
            f'from="0" '
            f'to="{art_width:.0f}" '
            f'begin="0s" '
            f'dur="{reveal:.2f}s" '
            f'fill="freeze"/>'
            f'</rect>'
            f'</clipPath>'
        )
    )

    parts.append(
        (
            f'<g clip-path="url(#wipe)">'
            f'{frame_group(frames[0])}'
            f'<set '
            f'attributeName="opacity" '
            f'to="0" '
            f'begin="{reveal:.2f}s"/>'
            f'</g>'
        )
    )

    # Reveal bar.
    parts.append(
        (
            f'<rect '
            f'x="{PAD}" '
            f'y="{art_top + 2:.1f}" '
            f'width="{CELL_W * 1.6:.1f}" '
            f'height="{art_height - 4:.1f}" '
            f'fill="{INK}" '
            f'opacity="0.13">'
            f'<animate '
            f'attributeName="x" '
            f'from="{PAD}" '
            f'to="{PAD + art_width:.0f}" '
            f'begin="0s" '
            f'dur="{reveal:.2f}s" '
            f'fill="freeze"/>'
            f'<set '
            f'attributeName="opacity" '
            f'to="0" '
            f'begin="{reveal:.2f}s"/>'
            f'</rect>'
        )
    )

    # --------------------------------------------------------
    # PLAY ONCE
    # --------------------------------------------------------

    if mode == "once":

        step = (
            duration
            /
            frame_count
        )

        for i, frame in enumerate(frames):

            begin = (
                reveal
                +
                i * step
            )

            commands = (
                f'<set '
                f'attributeName="opacity" '
                f'to="1" '
                f'begin="{begin:.3f}s"/>'
            )

            if i != frame_count - 1:

                commands += (
                    f'<set '
                    f'attributeName="opacity" '
                    f'to="0" '
                    f'begin="{begin + step:.3f}s"/>'
                )

            parts.append(
                frame_group(
                    frame,
                    ' opacity="0"'
                ).replace(
                    '</g>',
                    commands
                    +
                    '</g>'
                )
            )

    # --------------------------------------------------------
    # CONTINUOUS ROCK / SPIN
    # --------------------------------------------------------

    else:

        for i, frame in enumerate(frames):

            if i == 0:

                values = "1;0"

                key_times = (
                    f"0;{1 / frame_count:.5f}"
                )

            else:

                values = "0;1;0"

                key_times = (
                    f"0;"
                    f"{i / frame_count:.5f};"
                    f"{(i + 1) / frame_count:.5f}"
                )

            animation = (
                f'<animate '
                f'attributeName="opacity" '
                f'calcMode="discrete" '
                f'values="{values}" '
                f'keyTimes="{key_times}" '
                f'dur="{duration:.2f}s" '
                f'begin="{reveal:.2f}s" '
                f'repeatCount="indefinite"/>'
            )

            parts.append(
                frame_group(
                    frame,
                    ' opacity="0"'
                ).replace(
                    '</g>',
                    animation
                    +
                    '</g>'
                )
            )

    parts.append(
        '</svg>'
    )

    svg = "".join(parts)

    with open(
        output,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(svg)

    print(
        f"wrote {output} "
        f"{len(svg) / 1024:.1f} KB "
        f"{frame_count} frames "
        f"{canvas_width:.0f}x"
        f"{canvas_height:.0f}"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=[
            "spin",
            "once",
            "rock",
            "static"
        ],
        default="rock"
    )

    parser.add_argument(
        "--out",
        default=None
    )

    parser.add_argument(
        "--frames",
        type=int,
        default=None
    )

    parser.add_argument(
        "--dur",
        type=float,
        default=None
    )

    parser.add_argument(
        "--reveal",
        type=float,
        default=1.6
    )

    parser.add_argument(
        "--preview",
        action="store_true"
    )

    args = parser.parse_args()

    # Build 3D geometry.
    P, N = build_shell()

    # Resting 3/4 angle.
    rest = math.radians(-13)

    # --------------------------------------------------------
    # Animation modes.
    # --------------------------------------------------------

    if args.mode == "spin":

        frame_count = (
            args.frames
            or 36
        )

        yaws = [
            rest
            +
            2 * math.pi * i
            / frame_count
            for i in range(frame_count)
        ]

        duration = (
            args.dur
            or 8.0
        )

    elif args.mode == "once":

        frame_count = (
            args.frames
            or 36
        )

        yaws = [
            rest
            +
            2 * math.pi * i
            / frame_count
            for i in range(frame_count)
        ]

        yaws.append(rest)

        duration = (
            args.dur
            or 4.5
        )

    else:

        # Subtle rocking.
        frame_count = (
            args.frames
            or 24
        )

        amplitude = math.radians(
            8
        )

        yaws = [
            rest
            +
            amplitude
            *
            math.sin(
                2 * math.pi * i
                / frame_count
            )
            for i in range(frame_count)
        ]

        duration = (
            args.dur
            or 6.0
        )

    # --------------------------------------------------------
    # Render frames.
    # --------------------------------------------------------

    projected = [
        project(
            P,
            N,
            yaw
        )
        for yaw in yaws
    ]

    scale, center_x, center_y = fit(
        projected
    )

    frames = [
        rasterize(
            frame,
            scale,
            center_x,
            center_y
        )
        for frame in projected
    ]

    # Preview mode.
    if args.preview:

        for row in frames[0]:

            print(
                row.rstrip()
            )

        return

    output = (
        args.out
        or
        os.path.join(
            HERE,
            "..",
            f"rahul-wordmark-{args.mode}.svg"
        )
    )

    emit(
        frames,
        args.mode,
        output,
        duration,
        args.reveal
    )


if __name__ == "__main__":
    main()