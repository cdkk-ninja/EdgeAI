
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
    num_hands=2
)

cam = cckkCameraX.cckkCameraX()
cam.read_frame()

drawing_canvas = np.zeros(
    (cam.height, cam.width, 3), dtype=np.uint8
)

canvas_history = []
MAX_HISTORY = 15

# Independent tracking for each hand - max two
hand_states = [
    {
        "prev_x": None,
        "prev_y": None,
        "smooth_x": None,
        "smooth_y": None,
        "was_pinching": False,
        "stroke_active": False,
        "prev_toolbar_scroll_y": None,
    }
    for _ in range(2)
]
active_cursors = []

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

UI_WIDTH = int(cam.width * 0.22)
toolbar_x = 0
toolbar_right = UI_WIDTH

# If ye have a small one itll scale not up tho
SCALE = min(1.0, cam.height / 700)

# Overflowin content height allows the toolbar to scroll
TOOLBAR_CONTENT_HEIGHT = int(900 * SCALE)

scroll_offset = 0
prev_toolbar_scroll_y = None
SCROLL_SENSITIVITY = 1.2

# Scrollbar on left now.
SCROLL_TRACK_X = 7
SCROLL_TRACK_WIDTH = 5

# -------------------------------
# TOOLBAR BUTTONS
# -------------------------------

def make_rect(y, height=42):
    return (
        toolbar_x + 24,
        int(y * SCALE),
        max(45, UI_WIDTH - 36),
        max(27, int(height * SCALE))
    )


color_buttons = [
    {"name": "Blue", "color": (255, 50, 50), "rect": make_rect(65)},
    {"name": "Red", "color": (50, 50, 255), "rect": make_rect(115)},
    {"name": "Green", "color": (40, 200, 40), "rect": make_rect(165)},
    {"name": "Yellow", "color": (0, 215, 255), "rect": make_rect(215)},
    {"name": "Black", "color": (20, 20, 20), "rect": make_rect(265)},
]

size_buttons = [
    {"label": "S", "size": 4, "rect": make_rect(355, 42)},
    {"label": "M", "size": 10, "rect": make_rect(405, 42)},
    {"label": "L", "size": 18, "rect": make_rect(455, 42)},
]

eraser_button = {
    "label": "ERASER",
    "rect": make_rect(535, 46)
}

# Independent eraser sizes.
eraser_size_buttons = [
    {"label": "S", "size": 25, "rect": make_rect(610, 42)},
    {"label": "M", "size": 50, "rect": make_rect(660, 42)},
    {"label": "L", "size": 80, "rect": make_rect(710, 42)},
]

undo_button = {
    "label": "UNDO",
    "rect": make_rect(790, 46)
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

                    for state in hand_states:
                        state["prev_x"] = None
                        state["prev_y"] = None
                        state["smooth_x"] = None
                        state["smooth_y"] = None
                        state["stroke_active"] = False

        if cam.read_frame() is None:
            continue

        cam.mirror()

        small_frame = cv2.resize(
            cam.frame_rgb,
            (320, 240)
        )

        current_mode = "No Hand Detected"
        active_cursors = []
        detected_hands = 0

        # -------------------------------
        # TWO-HAND TRACKING
        # -------------------------------

        hand_result_available = task.run(small_frame)

        if hand_result_available:
            task.result.scale_to = [cam.width, cam.height]
            cam.frame_bgr[:] = 255
            detected_hands = min(task.result.num_objects(), 2)

            if detected_hands > 0:
                current_mode = "Hands detected"

            
            # hand over the toolbar control setting hand over the
            # drawing area can draw at the same time.
            for hand_id in range(detected_hands):
                state = hand_states[hand_id]

                thumb_x, thumb_y = task.result.pos_xy(hand_id, 4)
                index_x, index_y = task.result.pos_xy(hand_id, 8)
                wrist_x, wrist_y = task.result.pos_xy(hand_id, 0)
                mcp_x, mcp_y = task.result.pos_xy(hand_id, 9)

                palm_size = max(
                    1.0,
                    math.hypot(mcp_x - wrist_x, mcp_y - wrist_y)
                )
                pinch_dist = math.hypot(
                    index_x - thumb_x,
                    index_y - thumb_y
                )
                is_pinching = pinch_dist < palm_size * 0.35
                just_pinched = (
                    is_pinching and not state["was_pinching"]
                )

                if is_pinching:
                    raw_x = int((thumb_x + index_x) / 2)
                    raw_y = int((thumb_y + index_y) / 2)
                else:
                    raw_x, raw_y = index_x, index_y

                if (
                    state["smooth_x"] is None
                    or state["smooth_y"] is None
                ):
                    state["smooth_x"] = raw_x
                    state["smooth_y"] = raw_y
                else:
                    state["smooth_x"] = int(
                        state["smooth_x"] + SMOOTH_FACTOR *
                        (raw_x - state["smooth_x"])
                    )
                    state["smooth_y"] = int(
                        state["smooth_y"] + SMOOTH_FACTOR *
                        (raw_y - state["smooth_y"])
                    )

                hand_x = state["smooth_x"]
                hand_y = state["smooth_y"]

                active_cursors.append({
                    "x": hand_x,
                    "y": hand_y,
                    "pinching": is_pinching,
                    "hand_id": hand_id,
                })

                # HAND IN TOOLBAR: change settings or scroll.
                if hand_x < toolbar_right:
                    current_mode = "Toolbar"

                    state["prev_x"] = None
                    state["prev_y"] = None
                    state["stroke_active"] = False

                    if is_pinching:
                        state["prev_toolbar_scroll_y"] = None
                        content_y = hand_y + scroll_offset

                        if just_pinched:
                            for btn in color_buttons:
                                if point_in_rect(
                                    hand_x, content_y, btn["rect"]
                                ):
                                    current_color = btn["color"]
                                    eraser_active = False

                            for btn in size_buttons:
                                if point_in_rect(
                                    hand_x, content_y, btn["rect"]
                                ):
                                    current_thickness = btn["size"]

                            if point_in_rect(
                                hand_x, content_y, eraser_button["rect"]
                            ):
                                eraser_active = not eraser_active

                            for btn in eraser_size_buttons:
                                if point_in_rect(
                                    hand_x, content_y, btn["rect"]
                                ):
                                    ERASER_SIZE = btn["size"]

                            if point_in_rect(
                                hand_x, content_y, undo_button["rect"]
                            ):
                                if canvas_history:
                                    drawing_canvas = canvas_history.pop()
                    else:
                        if state["prev_toolbar_scroll_y"] is not None:
                            movement = (
                                hand_y - state["prev_toolbar_scroll_y"]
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
                                    0, min(scroll_offset, max_scroll)
                                )

                        state["prev_toolbar_scroll_y"] = hand_y

                # HAND IN DRAWING AREA: draw or erase independently.
                else:
                    state["prev_toolbar_scroll_y"] = None

                    if is_pinching:
                        if not state["stroke_active"]:
                            save_history()
                            state["stroke_active"] = True

                        if eraser_active:
                            cv2.circle(
                                drawing_canvas,
                                (hand_x, hand_y),
                                ERASER_SIZE,
                                (0, 0, 0),
                                -1
                            )
                        else:

                            if (
                                state["prev_x"] is not None
                                and state["prev_y"] is not None
                            ):
                                cv2.line(
                                    drawing_canvas,
                                    (state["prev_x"], state["prev_y"]),
                                    (hand_x, hand_y),
                                    current_color,
                                    current_thickness
                                )

                        state["prev_x"] = hand_x
                        state["prev_y"] = hand_y
                    else:
                        state["prev_x"] = None
                        state["prev_y"] = None
                        state["stroke_active"] = False

                state["was_pinching"] = is_pinching

            # Reset state for a hand that disappeared .
            for hand_id in range(detected_hands, 2):
                state = hand_states[hand_id]
                state["prev_x"] = None
                state["prev_y"] = None
                state["smooth_x"] = None
                state["smooth_y"] = None
                state["was_pinching"] = False
                state["stroke_active"] = False
                state["prev_toolbar_scroll_y"] = None

        else:
            cam.frame_bgr[:] = 255
            for state in hand_states:
                state["prev_x"] = None
                state["prev_y"] = None
                state["smooth_x"] = None
                state["smooth_y"] = None
                state["was_pinching"] = False
                state["stroke_active"] = False
                state["prev_toolbar_scroll_y"] = None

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

        if hand_result_available:
            for h in range(min(task.result.num_objects(), 2)):

                wf = task.result.wireframe(h)

                cv2.polylines(
                    cam.frame_bgr,
                    wf,
                    isClosed=False,
                    color=(0, 0, 0),
                    thickness=3
                )

        # -------------------------------
        # CLEAN LEFT TOOLBAR
        # -------------------------------

        # Sidebar background
        cv2.rectangle(
            cam.frame_bgr,
            (0, 0),
            (UI_WIDTH, cam.height),
            (235, 240, 242),
            -1
        )

        # Very ingenious divider between toolbar and drawing 👀
        cv2.line(
            cam.frame_bgr,
            (UI_WIDTH - 1, 0),
            (UI_WIDTH - 1, cam.height),
            (165, 175, 180),
            2
        )

        # Section label
        def draw_section_label(label, base_y):
            y = int(base_y * SCALE) - scroll_offset
            if -20 < y < cam.height + 20:
                cv2.putText(
                    cam.frame_bgr,
                    label,
                    (toolbar_x + 24, y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    max(0.38, 0.48 * SCALE),
                    (65, 75, 82),
                    1,
                    cv2.LINE_AA
                )

        # Button drawing
        def draw_text_button(rect, label, active=False, disabled=False):
            x, base_y, w, h = rect
            y = base_y - scroll_offset
            if y + h < 0 or y > cam.height:
                return

            if disabled:
                fill = (215, 220, 222)
                outline = (185, 190, 192)
                text_col = (130, 135, 137)
            elif active:
                fill = (190, 220, 255)
                outline = (65, 115, 165)
                text_col = (25, 45, 65)
            else:
                fill = (255, 255, 255)
                outline = (185, 195, 200)
                text_col = (45, 55, 60)

            cv2.rectangle(
                cam.frame_bgr, (x, y), (x + w, y + h), fill, -1
            )
            cv2.rectangle(
                cam.frame_bgr, (x, y), (x + w, y + h), outline, 2
            )

            font_scale = max(0.35, 0.48 * SCALE)
            text_size = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1
            )[0]
            tx = x + max(5, (w - text_size[0]) // 2)
            ty = y + (h + text_size[1]) // 2 - 2
            cv2.putText(
                cam.frame_bgr, label, (tx, ty),
                cv2.FONT_HERSHEY_SIMPLEX, font_scale,
                text_col, 1, cv2.LINE_AA
            )

        draw_section_label("COLOURS", 43)

        # Colour swatches with a clear outline
        for btn in color_buttons:
            x, base_y, w, h = btn["rect"]
            y = base_y - scroll_offset
            if y + h < 0 or y > cam.height:
                continue

            cv2.rectangle(
                cam.frame_bgr, (x, y), (x + w, y + h),
                btn["color"], -1
            )
            selected = (
                current_color == btn["color"] and not eraser_active
            )
            cv2.rectangle(
                cam.frame_bgr, (x, y), (x + w, y + h),
                (25, 25, 25) if selected else (185, 195, 200),
                3 if selected else 1
            )
            cv2.putText(
                cam.frame_bgr, btn["name"].upper(),
                (x + 7, y + h // 2 + 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                max(0.34, 0.42 * SCALE),
                (255, 255, 255) if btn["name"] == "Black" else (25, 25, 25),
                1, cv2.LINE_AA
            )

        draw_section_label("BRUSH SIZE", 335)

        for btn in size_buttons:
            draw_text_button(
                btn["rect"],
                f'{btn["label"]}   {btn["size"]} px',
                active=(current_thickness == btn["size"])
            )

        draw_section_label("ERASER", 515)

        draw_text_button(
            eraser_button["rect"],
            "ERASER ON" if eraser_active else "ERASER OFF",
            active=eraser_active
        )

        draw_section_label("ERASER SIZE", 590)

        for btn in eraser_size_buttons:
            draw_text_button(
                btn["rect"],
                f'{btn["label"]}   {btn["size"]} px',
                active=(ERASER_SIZE == btn["size"])
            )

        draw_text_button(
            undo_button["rect"],
            "UNDO",
            active=False,
            disabled=(len(canvas_history) == 0)
        )

        # -------------------------------
        # SCROLLBAR
        # -------------------------------

        track_top = 8
        track_bottom = cam.height - 8
        track_height = max(1, track_bottom - track_top)
        track_x = SCROLL_TRACK_X

        cv2.rectangle(
            cam.frame_bgr,
            (track_x, track_top),
            (track_x + SCROLL_TRACK_WIDTH, track_bottom),
            (195, 205, 208),
            -1
        )

        max_scroll = max(1, TOOLBAR_CONTENT_HEIGHT - cam.height)
        thumb_height = max(
            35,
            int(track_height * cam.height / TOOLBAR_CONTENT_HEIGHT)
        )
        thumb_y = track_top + int(
            (track_height - thumb_height) * scroll_offset / max_scroll
        )

        cv2.rectangle(
            cam.frame_bgr,
            (track_x - 1, thumb_y),
            (track_x + SCROLL_TRACK_WIDTH + 1, thumb_y + thumb_height),
            (85, 115, 125),
            -1
        )

        # -------------------------------
        # CURSOR
        # -------------------------------

        for cursor in active_cursors:
            cursor_x = cursor["x"]
            cursor_y = cursor["y"]
            cursor_pinching = cursor["pinching"]

            if eraser_active and cursor_pinching and cursor_x >= toolbar_right:
                cursor_radius = ERASER_SIZE
                cursor_color = (0, 0, 255)
                cursor_thickness = 2
            else:
                cursor_radius = 12 if cursor_pinching else 8
                cursor_color = (
                    current_color if cursor_pinching else (0, 200, 0)
                )
                cursor_thickness = -1

            cv2.circle(
                cam.frame_bgr,
                (cursor_x, cursor_y),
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

