
import cv2
from sys import path
import pygame
import numpy as np
import math

pygame.init()

screen_info = pygame.display.Info()
WINDOW_WIDTH = screen_info.current_w
WINDOW_HEIGHT = screen_info.current_h

window = pygame.display.set_mode(
    (WINDOW_WIDTH, WINDOW_HEIGHT), pygame.FULLSCREEN
)

pygame.display.set_caption('Skribell')

path.append("..")

from cckk import cckkCameraX, cckkEdgeAI

task = cckkEdgeAI.cckkMPHandLandmarker(
    task_path="../cckk/MediaPipe/",
    num_hands=1
)

cam = cckkCameraX.cckkCameraX()
cam.read_frame()

drawing_canvas = np.zeros(
    (cam.height, cam.width, 3), dtype=np.uint8
)

canvas_history = []
MAX_HISTORY = 15

prev_x, prev_y = None, None
smooth_x, smooth_y = None, None

SMOOTH_FACTOR = 0.4

current_color = (255, 50, 50)
current_thickness = 6

eraser_active = False
ERASER_SIZE = 50

was_pinching = False
is_stroke_active = False

# -------------------------------
# TOOLBAR SETTINGS
# -------------------------------

UI_WIDTH = int(cam.width * 0.16)
toolbar_x = cam.width - UI_WIDTH

# Make toolbar fit different resolutions
SCALE = min(1.0, cam.height / 700)

TOOLBAR_CONTENT_HEIGHT = max(
    cam.height + 300,
    int(760 * SCALE)
)

scroll_offset = 0
prev_toolbar_scroll_y = None

# Increased scrolling sensitivity
SCROLL_SENSITIVITY = 0.8

# -------------------------------
# BUTTONS
# -------------------------------

def make_rect(y, height=50):
    return (
        toolbar_x + 12,
        int(y * SCALE),
        UI_WIDTH - 30,
        max(30, int(height * SCALE))
    )


color_buttons = [
    {"name": "Blue", "color": (255, 50, 50),
     "rect": make_rect(65)},

    {"name": "Red", "color": (50, 50, 255),
     "rect": make_rect(125)},

    {"name": "Green", "color": (40, 200, 40),
     "rect": make_rect(185)},

    {"name": "Yellow", "color": (0, 215, 255),
     "rect": make_rect(245)},

    {"name": "Black", "color": (20, 20, 20),
     "rect": make_rect(305)},
]

size_buttons = [
    {"label": "S", "size": 4,
     "rect": make_rect(405, 45)},

    {"label": "M", "size": 10,
     "rect": make_rect(460, 45)},

    {"label": "L", "size": 18,
     "rect": make_rect(515, 45)},
]

# ERASER BUTTON
eraser_button = {
    "label": "ERASER",
    "rect": make_rect(580, 55)
}

# UNDO BUTTON
undo_button = {
    "label": "UNDO",
    "rect": make_rect(650, 50)
}


def point_in_rect(px, py, rect):
    rx, ry, rw, rh = rect
    return rx <= px <= rx + rw and ry <= py <= ry + rh


def toolbar_y(y):
    return y - scroll_offset


def save_history():
    canvas_history.append(drawing_canvas.copy())

    if len(canvas_history) > MAX_HISTORY:
        canvas_history.pop(0)


clock = pygame.time.Clock()
run = True

try:

    while run:

        clock.tick(60)

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                run = False

            elif event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:
                    run = False

                elif event.key == pygame.K_SPACE:

                    save_history()

                    drawing_canvas = np.zeros(
                        (cam.height, cam.width, 3),
                        dtype=np.uint8
                    )

                    prev_x, prev_y = None, None
                    smooth_x, smooth_y = None, None

        if cam.read_frame() is None:
            continue

        cam.mirror()

        small_frame = cv2.resize(
            cam.frame_rgb,
            (320, 240)
        )

        current_mode = "No Hand Detected"

        # -------------------------------
        # HAND TRACKING
        # -------------------------------

        if task.run(small_frame):

            task.result.scale_to = [cam.width, cam.height]

            cam.frame_bgr[:] = 255

            if task.result.num_objects() > 0:

                thumb_x, thumb_y = task.result.pos_xy(0, 4)
                index_x, index_y = task.result.pos_xy(0, 8)
                wrist_x, wrist_y = task.result.pos_xy(0, 0)
                mcp_x, mcp_y = task.result.pos_xy(0, 9)

                palm_size = math.hypot(
                    mcp_x - wrist_x,
                    mcp_y - wrist_y
                )

                pinch_dist = math.hypot(
                    index_x - thumb_x,
                    index_y - thumb_y
                )

                is_pinching = (
                    pinch_dist < palm_size * 0.35
                )

                just_pinched = (
                    is_pinching and not was_pinching
                )

                # Cursor position
                if is_pinching:
                    raw_x = int((thumb_x + index_x) / 2)
                    raw_y = int((thumb_y + index_y) / 2)
                else:
                    raw_x, raw_y = index_x, index_y

                # Smooth cursor
                if smooth_x is None or smooth_y is None:

                    smooth_x, smooth_y = raw_x, raw_y

                else:

                    smooth_x = int(
                        smooth_x + SMOOTH_FACTOR *
                        (raw_x - smooth_x)
                    )

                    smooth_y = int(
                        smooth_y + SMOOTH_FACTOR *
                        (raw_y - smooth_y)
                    )

                # -------------------------------
                # TOOLBAR INTERACTION
                # -------------------------------

                if smooth_x >= toolbar_x:

                    current_mode = "Toolbar"

                    prev_x, prev_y = None, None
                    is_stroke_active = False

                    if is_pinching:

                        prev_toolbar_scroll_y = None

                        current_mode = "Toolbar (Selecting)"

                        content_y = smooth_y + scroll_offset

                        if just_pinched:

                            # Select colour
                            for btn in color_buttons:

                                if point_in_rect(
                                    smooth_x,
                                    content_y,
                                    btn["rect"]
                                ):

                                    current_color = btn["color"]
                                    eraser_active = False

                            # Select brush size
                            for btn in size_buttons:

                                if point_in_rect(
                                    smooth_x,
                                    content_y,
                                    btn["rect"]
                                ):

                                    current_thickness = btn["size"]

                            # Select eraser
                            if point_in_rect(
                                smooth_x,
                                content_y,
                                eraser_button["rect"]
                            ):

                                eraser_active = True

                            # Select undo
                            if point_in_rect(
                                smooth_x,
                                content_y,
                                undo_button["rect"]
                            ):

                                if len(canvas_history) > 0:
                                    drawing_canvas = canvas_history.pop()

                    else:

                        current_mode = "Toolbar (Scrolling)"

                        if prev_toolbar_scroll_y is not None:

                            movement = (
                                smooth_y - prev_toolbar_scroll_y
                            )

                            if abs(movement) >= 2:

                                scroll_offset += int(
                                    movement * SCROLL_SENSITIVITY
                                )

                                max_scroll = max(
                                    0,
                                    TOOLBAR_CONTENT_HEIGHT - cam.height
                                )

                                scroll_offset = max(
                                    0,
                                    min(scroll_offset, max_scroll)
                                )

                        prev_toolbar_scroll_y = smooth_y

                # -------------------------------
                # DRAWING AREA
                # -------------------------------

                else:

                    prev_toolbar_scroll_y = None

                    if is_pinching:

                        if eraser_active:

                            current_mode = "Erasing (Pinch)"

                            if not is_stroke_active:
                                save_history()
                                is_stroke_active = True

                            cv2.circle(
                                drawing_canvas,
                                (smooth_x, smooth_y),
                                ERASER_SIZE,
                                (0, 0, 0),
                                -1
                            )

                        else:

                            current_mode = "Drawing (Pinch)"

                            if not is_stroke_active:
                                save_history()
                                is_stroke_active = True

                            if prev_x is not None and prev_y is not None:

                                cv2.line(
                                    drawing_canvas,
                                    (prev_x, prev_y),
                                    (smooth_x, smooth_y),
                                    current_color,
                                    current_thickness
                                )

                        prev_x, prev_y = smooth_x, smooth_y

                    else:

                        current_mode = "Hovering (Release)"

                        prev_x, prev_y = None, None
                        is_stroke_active = False

                was_pinching = is_pinching

            else:

                prev_x, prev_y = None, None
                smooth_x, smooth_y = None, None

                was_pinching = False
                is_stroke_active = False
                prev_toolbar_scroll_y = None

        else:

            cam.frame_bgr[:] = 255

            prev_x, prev_y = None, None
            smooth_x, smooth_y = None, None

            was_pinching = False
            is_stroke_active = False
            prev_toolbar_scroll_y = None

        # -------------------------------
        # DISPLAY DRAWING CANVAS
        # -------------------------------

        stroke_indices = np.any(
            drawing_canvas > 0,
            axis=-1
        )

        cam.frame_bgr[stroke_indices] = (
            drawing_canvas[stroke_indices]
        )

        # -------------------------------
        # RESTORE HAND SKELETON
        # -------------------------------

        for h in range(task.result.num_objects()):

            wf = task.result.wireframe(h)

            cv2.polylines(
                cam.frame_bgr,
                wf,
                isClosed=False,
                color=(0, 0, 0),
                thickness=3
            )

        # -------------------------------
        # TOOLBAR BACKGROUND
        # -------------------------------

        cv2.rectangle(
            cam.frame_bgr,
            (toolbar_x, 0),
            (cam.width, cam.height),
            (176, 224, 230),
            -1
        )

        cv2.line(
            cam.frame_bgr,
            (toolbar_x, 0),
            (toolbar_x, cam.height),
            (180, 180, 180),
            2
        )

        # -------------------------------
        # COLOURS LABEL
        # -------------------------------

        label_y = toolbar_y(int(40 * SCALE))

        if 0 < label_y < cam.height:

            cv2.putText(
                cam.frame_bgr,
                "COLOURS",
                (toolbar_x + 12, label_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55 * SCALE + 0.15,
                (30, 30, 30),
                2,
                cv2.LINE_AA
            )

        # -------------------------------
        # COLOUR BUTTONS
        # -------------------------------

        for btn in color_buttons:

            x, y, w, h = btn["rect"]
            y = toolbar_y(y)

            if y + h < 0 or y > cam.height:
                continue

            cv2.rectangle(
                cam.frame_bgr,
                (x, y),
                (x + w, y + h),
                btn["color"],
                -1
            )

            if current_color == btn["color"] and not eraser_active:

                cv2.rectangle(
                    cam.frame_bgr,
                    (x - 4, y - 4),
                    (x + w + 4, y + h + 4),
                    (0, 0, 0),
                    3
                )

        # -------------------------------
        # BRUSH SIZE LABEL
        # -------------------------------

        label_y = toolbar_y(int(385 * SCALE))

        if 0 < label_y < cam.height:

            cv2.putText(
                cam.frame_bgr,
                "BRUSH SIZE",
                (toolbar_x + 10, label_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45 * SCALE + 0.1,
                (30, 30, 30),
                2,
                cv2.LINE_AA
            )

        # -------------------------------
        # BRUSH SIZE BUTTONS
        # -------------------------------

        for btn in size_buttons:

            x, y, w, h = btn["rect"]
            y = toolbar_y(y)

            if y + h < 0 or y > cam.height:
                continue

            bg_col = (
                (190, 220, 255)
                if current_thickness == btn["size"]
                else (255, 255, 255)
            )

            cv2.rectangle(
                cam.frame_bgr,
                (x, y),
                (x + w, y + h),
                bg_col,
                -1
            )

            cv2.rectangle(
                cam.frame_bgr,
                (x, y),
                (x + w, y + h),
                (100, 100, 100),
                2
            )

            cv2.circle(
                cam.frame_bgr,
                (x + w // 2, y + h // 2),
                max(3, int((btn["size"] // 2 + 2) * SCALE)),
                (40, 40, 40),
                -1
            )

        # -------------------------------
        # ERASER BUTTON
        # -------------------------------

        ex, ey, ew, eh = eraser_button["rect"]
        ey = toolbar_y(ey)

        if not (ey + eh < 0 or ey > cam.height):

            eraser_bg = (
                (160, 190, 255)
                if eraser_active
                else (255, 255, 255)
            )

            cv2.rectangle(
                cam.frame_bgr,
                (ex, ey),
                (ex + ew, ey + eh),
                eraser_bg,
                -1
            )

            cv2.rectangle(
                cam.frame_bgr,
                (ex, ey),
                (ex + ew, ey + eh),
                (40, 40, 40),
                3 if eraser_active else 2
            )

            cv2.putText(
                cam.frame_bgr,
                "ERASER",
                (ex + 8, ey + eh // 2 + 7),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55 * SCALE + 0.1,
                (0, 0, 0),
                2,
                cv2.LINE_AA
            )

        # -------------------------------
        # UNDO BUTTON
        # -------------------------------

        ux, uy, uw, uh = undo_button["rect"]
        uy = toolbar_y(uy)

        if not (uy + uh < 0 or uy > cam.height):

            undo_bg = (
                (255, 255, 255)
                if len(canvas_history) > 0
                else (210, 210, 210)
            )

            cv2.rectangle(
                cam.frame_bgr,
                (ux, uy),
                (ux + uw, uy + uh),
                undo_bg,
                -1
            )

            cv2.rectangle(
                cam.frame_bgr,
                (ux, uy),
                (ux + uw, uy + uh),
                (80, 80, 80),
                2
            )

            cv2.putText(
                cam.frame_bgr,
                "UNDO",
                (ux + 10, uy + uh // 2 + 8),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (30, 30, 30),
                2,
                cv2.LINE_AA
            )

        # -------------------------------
        # SCROLL INDICATOR
        # -------------------------------

        track_x = cam.width - 7
        track_top = 10
        track_bottom = cam.height - 10
        track_height = track_bottom - track_top

        cv2.rectangle(
            cam.frame_bgr,
            (track_x, track_top),
            (cam.width - 3, track_bottom),
            (150, 180, 185),
            -1
        )

        max_scroll = max(
            1,
            TOOLBAR_CONTENT_HEIGHT - cam.height
        )

        thumb_height = max(
            35,
            int(
                track_height * cam.height /
                TOOLBAR_CONTENT_HEIGHT
            )
        )

        thumb_y = track_top + int(
            (track_height - thumb_height) *
            scroll_offset / max_scroll
        )

        cv2.rectangle(
            cam.frame_bgr,
            (track_x, thumb_y),
            (cam.width - 3, thumb_y + thumb_height),
            (70, 100, 110),
            -1
        )

        # -------------------------------
        # CURSOR
        # -------------------------------

        if smooth_x is not None and smooth_y is not None:

            if eraser_active and was_pinching:
                cursor_radius = ERASER_SIZE
                cursor_color = (0, 0, 255)
                cursor_thickness = 2
            else:
                cursor_radius = 12 if was_pinching else 8
                cursor_color = (
                    current_color if was_pinching
                    else (0, 200, 0)
                )
                cursor_thickness = -1

            cv2.circle(
                cam.frame_bgr,
                (smooth_x, smooth_y),
                cursor_radius,
                cursor_color,
                cursor_thickness
            )

        # -------------------------------
        # MODE TEXT
        # -------------------------------

        text_color = (
            (0, 0, 255) if "Erasing" in current_mode
            else (0, 180, 0) if "Hover" in current_mode
            else (128, 128, 128) if "No Hand" in current_mode
            else (255, 0, 0)
        )

        cv2.putText(
            cam.frame_bgr,
            f"Mode: {current_mode}",
            (30, cam.height - 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            text_color,
            2,
            cv2.LINE_AA
        )

        # -------------------------------
        # DISPLAY
        # -------------------------------

        frame_rgb = cv2.cvtColor(
            cam.frame_bgr,
            cv2.COLOR_BGR2RGB
        )

        frame_swapped = cv2.transpose(frame_rgb)

        cam_surface = pygame.surfarray.make_surface(
            frame_swapped
        )

        scaled_surface = pygame.transform.scale(
            cam_surface,
            (WINDOW_WIDTH, WINDOW_HEIGHT)
        )

        window.blit(scaled_surface, (0, 0))

        pygame.display.flip()

finally:

    cam.release()
    cv2.destroyAllWindows()
    task.close()
    pygame.quit()

