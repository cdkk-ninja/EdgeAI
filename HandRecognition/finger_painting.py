# Add prepare_ai_task_data() to cckkApp ... link to AI task name
# Add type checking to *ai* methods
# Use "full_screen": True
# Convert _last_event_sent to use a timer
# Create a Sprite_TextGrid

import pygame
from sys import path

path.append("..")
import cckk.game.cckkPyGameApp as cckkPyGameApp
import cckk.game.cckkUtils as cckkUtils
import cckk.game.cckkSprite as cckkSprite
import cckk.game.cckkSpriteManager as cckkSpriteManager
import cckk.game.cckkSpriteExtra as cckkSpriteExtra
import cckk.game.cckkGameAI as cckkGameAI
import cckk.cckkEdgeAI as cckkEdgeAI

# --------------------------------------------------


class Manager_Canvas(cckkSpriteManager.SpriteManager):
    def __init__(self, canvas_rect, canvas_style: dict = {}, **sm_config):
        super().__init__("Canvas Manager", **sm_config)
        self._canvas = cckkSpriteExtra.Sprite_Canvas(
            "Canvas", canvas_rect, canvas_style
        )
        self.add(self._canvas)

        self._finger_brush = Sprite_FingerPaintBrush()
        self.add(self._finger_brush)

        self._left_hand = Sprite_HandWireframe(
            name="LeftHand",
            wf_style=cckkUtils.merge_dicts(
                self.size_as_dict(), {"outlinecolour": "blue"}
            ),
        )
        self._right_hand = Sprite_HandWireframe(
            name="RightHand",
            wf_style=cckkUtils.merge_dicts(
                self.size_as_dict(), {"outlinecolour": "red"}
            ),
        )
        self.add(self._left_hand, self._right_hand)

    def event(self, e):
        dealt_with = super().event(e)
        if e.type == cckkUtils.EVENT_GAME_CONTROL:
            # Consumes click and unclick even if not within the canvas
            side = getattr(e, "side", "")
            pos = getattr(e, "pos", None)
            if pos is not None and getattr(e, "pos_01_scale", False):
                pos = self.scale_xy_to_boundary(pos_xy=pos)

            wf = getattr(e, "wireframe", [[]])
            if getattr(e, "pos_01_scale", False):
                wf = self.scale_wireframe_to_boundary(wf)

            if type(pos) is tuple and len(pos) == 2:
                match e.action:
                    case "MouseLeftClick":
                        dealt_with = self._canvas.start_painting(pos)
                    case "MouseUnclick":
                        dealt_with = self._canvas.end_painting()
                    case "MiddleThumbFingerClick":
                        dealt_with = self._canvas.toggle_painting(pos)
                        self._finger_brush.swap_colours()
                    case "MouseMotion":
                        dealt_with = self._canvas.paint(pos)
                    case e.action:
                        if self._finger_brush.rect is not None:
                            dealt_with = self._canvas.paint(pos)
                            self._finger_brush.rect.move_to(pos[0], pos[1])
                    case _:
                        pass

            if e.action == "UpdatePaint" or e.action == "SelectColour":
                colour = getattr(e, "colour", None)
                if colour is not None:
                    self._canvas.paint_colour = colour
                dealt_with = True

            if e.action == "HandMotion":
                match side:
                    case "Left":
                        self._left_hand.setup_wireframe(wireframe=wf, make_visible=True)
                    case "Right":
                        self._right_hand.setup_wireframe(
                            wireframe=wf, make_visible=True
                        )
                    case _:
                        pass

            if e.action == "HandAbsent":
                match side:
                    case "Left":
                        self._left_hand.invisible = True
                    case "Right":
                        self._right_hand.invisible = True
                    case _:
                        pass

        return dealt_with


# --------------------------------------------------


class Manager_PaintControls(cckkSpriteManager.SpriteManager):
    def __init__(
        self, palette_rect: cckkUtils.cckkRect, brushes_rect: cckkUtils.cckkRect
    ):
        super().__init__("Paint Controls Manager")
        palette_colours: list[list[str]] = [
            ["red", "blue"],
            ["green", "yellow"],
            ["orange", "magenta"],
            ["purple", "pink"],
            ["black", "snow"],
        ]

        self._palette = cckkSpriteExtra.Sprite_ColouredGrid(rect=palette_rect, colours=palette_colours)
        self.add(self._palette)

        shape_style = {
            "fillcolour": "black",
            "outlinecolour": None,
            "shape": "Ellipse",
        }
        # Creates 4x2 grid of styles, each with an independent copy of the brush style
        shape_styles: list[list[dict]] = [
            [shape_style.copy() for _ in range(2)] for _ in range(4)
        ]
        brush_max_size = brushes_rect.width / 2
        brush_iter = 1
        for i in range(0, 4):
            for j in range(0, 2):
                shape_styles[i][j]["width"] = brush_max_size * brush_iter / 9
                shape_styles[i][j]["height"] = brush_max_size * brush_iter / 9
                brush_iter += 1

        self._brushes = Sprite_SelectBrush(
            rect=brushes_rect, xcols=2, yrows=4, shape_styles=shape_styles
        )
        self.add(self._brushes)


# --------------------------------------------------


class Sprite_SelectBrush(cckkSprite.SpriteGridSet):
    def __init__(
        self,
        rect: cckkUtils.cckkRect,
        xcols: int,
        yrows: int,
        shape_styles: list[list[dict]] = [[]],
    ):
        super().__init__(name="Brushes", rect=rect, xcols=xcols, yrows=yrows, margin=2)
        for i in range(xcols):
            for j in range(yrows):
                # Create a brush. Its size will be corrected by add_sprite_xy()
                brush = cckkSprite.Sprite_Shape(
                    name=f"Shape[x={i}, y={j}]", rect=rect, style=shape_styles[j][i]
                )
                self.add_sprite_xy(brush, i, j)


# --------------------------------------------------


class Sprite_FingerPaintBrush(cckkSprite.Sprite_Shape):
    def __init__(self, name="FingerBrush"):
        fb_style = {
            "shape": "ellipse",
            "fillcolour": "white",
            "altcolour": "green",
            "outlinecolour": "blue",
            "outlinewidth": 1,
            "width": 10,
            "height": 10,
        }
        super().__init__(name=name, rect=None, style=fb_style)


# --------------------------------------------------


class Sprite_HandWireframe(cckkSprite.Sprite_Shape):
    def __init__(self, name="HandWireframe", wf_style={}):
        default_style = {
            "shape": "Wireframe",
            "outlinecolour": "red",
            "outlinewidth": 3,
        }
        wf_style = cckkUtils.merge_dicts(default_style, wf_style)
        super().__init__(name=name, rect=None, style=wf_style)
        self.invisible = True


# --------------------------------------------------


class HandRecognitionAITask(cckkGameAI.cckkCameraAITask):
    def __init__(self):
        super().__init__()
        self.task = cckkEdgeAI.cckkMPGestureRecognizer(
            task_path="../cckk/MediaPipe/", num_hands=2
        )
        self._last_event_sent: str = ""

    def run_task(self) -> bool:
        absent_hand: dict[str, bool] = {"Right": True, "Left": True}
        if (
            super().run_task()
            and self.task is not None
            and self.task.result is not None
        ):
            for obj in range(self.task.result.num_objects()):
                side = ""
                if (
                    isinstance(self.task.result, cckkEdgeAI.cckkMediaPipeResult)
                    and hasattr(self.task.result, "side")
                    and callable(self.task.result.side)
                ):
                    side = self.task.result.side(obj)
                    absent_hand[side] = False
                else:
                    cckkUtils.logger.error(
                        "Unable to determine side for cckkMPGestureRecognizer"
                    )
                    break

                if side == "Right":
                    pos_index_tip = self.task.result.landmark(obj, 8)
                    if pos_index_tip is not None and side == "Right":
                        ev = cckkUtils.EventManager.gc_event(
                            "IndexFingerTipMotion",
                            pos=(pos_index_tip.x, pos_index_tip.y),
                            pos_01_scale=True,
                        )
                        cckkUtils.EventManager.post(ev)

                    middle_thumb = self.task.result.landmark_vector(obj, 12, obj, 4)
                    if (
                        middle_thumb.length < 0.05
                        and pos_index_tip is not None
                        and self._last_event_sent != "MiddleThumbFingerClick"
                    ):
                        ev = cckkUtils.EventManager.gc_event(
                            "MiddleThumbFingerClick",
                            pos=(pos_index_tip.x, pos_index_tip.y),
                            pos_01_scale=True,
                        )
                        cckkUtils.EventManager.post(ev)
                        self._last_event_sent = "MiddleThumbFingerClick"

                    if (
                        middle_thumb.length > 0.1
                        and pos_index_tip is not None
                        and self._last_event_sent != "MiddleThumbFingerUnclick"
                    ):
                        ev = cckkUtils.EventManager.gc_event(
                            "MiddleThumbFingerUnclick",
                            pos=(pos_index_tip.x, pos_index_tip.y),
                            pos_01_scale=True,
                        )
                        cckkUtils.EventManager.post(ev)
                        self._last_event_sent = "MiddleThumbFingerUnclick"

                # Both hands
                wf = self.task.result.wireframe(obj_idx=obj, scale_to=None)
                wireframe_tuples: list[list[tuple[float, float]]] = [
                    [(float(pt[0]), float(pt[1])) for pt in arr.reshape(-1, 2)]
                    for arr in wf
                ]
                ev = cckkUtils.EventManager.gc_event(
                    "HandMotion",
                    wireframe=wireframe_tuples,
                    side=side,
                    pos_01_scale=True,
                )
                cckkUtils.EventManager.post(ev)

        for side, missing in absent_hand.items():
            if missing:
                ev = cckkUtils.EventManager.gc_event("HandAbsent", side=side)
                cckkUtils.EventManager.post(ev)

        return self._task_success


# --------------------------------------------------


class FingerPainting(cckkPyGameApp.PyGameApp):
    def init(self) -> bool:
        self.add_ai_task(HandRecognitionAITask())

        super().init()
        margin = 10
        pal_sq = 40
        canvas_rect = cckkUtils.cckkRect(self.boundary).size_delta(
            -3 * margin - 2 * pal_sq, -2 * margin
        )
        canvas_rect.left = margin
        canvas_style = {
            "fillcolour": "snow",
            "outlinecolour": "blue",
        }

        palette_rect = cckkUtils.cckkRect(
            self.boundary.right - 2 * pal_sq - margin, margin, 2 * pal_sq, 5 * pal_sq
        )
        brushes_rect = cckkUtils.cckkRect(
            palette_rect.left, palette_rect.bottom + 30, palette_rect.width, pal_sq * 4
        )

        # Palette must be first so that Canvas doesn't consume mouse clicks
        self.add_sprite_mgr(Manager_PaintControls(palette_rect, brushes_rect))
        self.add_sprite_mgr(
            Manager_Canvas(
                canvas_rect, canvas_style, width=self.width, height=self.height
            )
        )

        self.event_mgr.event_map(
            {
                pygame.K_q: "Quit",
                pygame.K_s: "StartGame",
                pygame.K_e: "GameOver",
                pygame.K_UP: "MoveUp",
                pygame.K_DOWN: "MoveDown",
                pygame.K_LEFT: "MoveLeft",
                pygame.K_RIGHT: "MoveRight",
            }
        )
        return True

    def update(self):
        super().update()


# ---------------------------------------------------

app_config = {
    "width": 1000,
    "height": 600,
    # "full_screen": True,
    "background_fill": "burlywood",
    "caption": "Test cckkPyGameApp Canvas",
    "auto_start": True,
}


FingerPainting(app_config).execute()
