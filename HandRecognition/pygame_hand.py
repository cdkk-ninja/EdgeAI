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


class Manager_Hands(cckkSpriteManager.SpriteManager):
    def __init__(self, **sm_config):
        super().__init__("Hands Manager", **sm_config)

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
        self._left_lm = Sprite_HandLandmarks(rect=cckkUtils.cckkRect(220, 200, 400, 600), xcols=2, yrows=12)
        self._right_lm = Sprite_HandLandmarks(rect=cckkUtils.cckkRect(1300, 200, 400, 600), xcols=2, yrows=12)
        self.add(self._left_lm, self._right_lm, self._left_hand, self._right_hand)

    def event(self, e):
        dealt_with = super().event(e)
        if e.type == cckkUtils.EVENT_GAME_CONTROL:
            # Consumes click and unclick even if not within the canvas
            side = getattr(e, "side", "")
            pos = getattr(e, "pos", None)
            if pos is not None and getattr(e, "pos_01_scale", False):
                pos = self.scale_xy_to_boundary(pos_xy=pos)

            wf = getattr(e, "wireframe", [[]])
            all_lm = getattr(e, "all_lm_xy", [])
            if getattr(e, "pos_01_scale", False):
                wf = self.scale_wireframe_to_boundary(wf)
                all_lm = self.scale_xy_list_to_boundary(all_lm)

            if e.action == "HandMotion":
                text_list = [f"{lm_x}, {lm_y}" for lm_x, lm_y in all_lm]
                match side:
                    case "Left":
                        self._left_hand.setup_wireframe(wireframe=wf, make_visible=True)
                        self._left_lm.set_text_list(text_list=text_list, by_column=True)
                    case "Right":
                        self._right_hand.setup_wireframe(
                            wireframe=wf, make_visible=True
                        )
                        self._right_lm.set_text_list(text_list=text_list, by_column=True)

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


class Sprite_HandWireframe(cckkSprite.Sprite_Shape):
    def __init__(self, name="HandWireframe", wf_style={}):
        default_style = {
            "shape": "Wireframe",
            "outlinecolour": "green",
            "outlinewidth": 3,
        }
        wf_style = cckkUtils.merge_dicts(default_style, wf_style)
        super().__init__(name=name, rect=None, style=wf_style)
        self.invisible = True


# --------------------------------------------------
class Sprite_HandLandmarks(cckkSpriteExtra.Sprite_TextBoxGrid):
    def __init__(
        self,
        rect: cckkUtils.cckkRect,
        xcols: int,
        yrows: int,
    ):
        name_texts: list[list[str]] = [[""] * xcols for _ in range(yrows)]
        super().__init__(
            name="Landmarks",
            name_texts=name_texts,
            rect=rect,
            style={},
            margin=0,
        )


# --------------------------------------------------


class MyAITask(cckkGameAI.cckkCameraAITask):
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
                    all_lm_xy=self.task.result.pos_xy_all(obj_idx=obj),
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


class MyGame(cckkPyGameApp.PyGameApp):
    def init(self) -> bool:
        self.add_ai_task(MyAITask())
        super().init()
        self.add_sprite_mgr(Manager_Hands(width=self.width, height=self.height))
        self.event_mgr.event_map({pygame.K_q: "Quit"})
        return True


# ---------------------------------------------------

app_config = {
    "full_screen": True,
    "background_fill": "burlywood",
    "caption": "Hands cckkPyGameApp",
    "auto_start": True,
}

MyGame(app_config).execute()
