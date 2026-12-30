"""
Copyright (c) 2026-, Zeph Leggett.

This file is part of zoompilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

The wheel menu over the camera view (sunnypilot/selfdrive/car/wheel_menu.py runs it from the buttons). A
semi-transparent panel, so the road stays in sight through it, and after a pick a short note of what changed.
Drawn on both the comma 3X and the comma four, sized from the view it's given.

It only reads: card has already decided what each press did. The one thing it does is send a picked bookmark,
since the UI owns that message. Anything it can't read draws nothing, and a fault turns it off for this run:
the onroad view must keep drawing.
"""
from collections.abc import Callable

import raylib_nb as rl

from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.sunnypilot.selfdrive.car.wheel_menu import BOOKMARK, ITEMS, PICKED_SHOW_FRAMES
from openpilot.system.ui.lib.application import gui_app, FontWeight
from openpilot.system.ui.lib.text_measure import measure_text_cached
from openpilot.system.ui.widgets import Widget

PANEL = rl.Color(0, 0, 0, 110)        # the road shows through
HIGHLIGHT = rl.Color(255, 255, 255, 70)
TEXT = rl.Color(255, 255, 255, 230)
DIM = rl.Color(255, 255, 255, 150)
STATE_ON = rl.Color(0x2E, 0xB8, 0x5C, 255)   # solid pills: the state reads at a glance (drive feedback)
STATE_OFF = rl.Color(0x5A, 0x5A, 0x5A, 255)
STATE_ON_TEXT = rl.Color(0, 0, 0, 255)
STATE_OFF_TEXT = rl.Color(255, 255, 255, 255)
TEXT_SCALE = 0.13                     # menu text, of the view's height (was 0.05: too small at a glance)
NOTE_SCALE = 0.11                     # the note after a pick (was 0.045)
ROW = 1.45                            # row height, in text sizes
PAD = 0.4                             # panel padding, in text sizes
STATES_EVERY = 15                     # frames between reads of the items' on/off states


def alert_showing() -> bool:
  """An openpilot alert is on screen. The menu is lowest priority: it steps aside for any alert (Set Speed Assist's
  own included) and comes back when it's gone; card keeps running it either way."""
  try:
    return int(ui_state.sm["selfdriveState"].alertSize) != 0
  except Exception:
    return False


def read_wheel_menu():
  """carStateSP.zoompilot.wheelMenu, or None when there's none to read."""
  try:
    return ui_state.sm["carStateSP"].zoompilot.wheelMenu
  except Exception:
    return None


class WheelMenuOverlay(Widget):
  def __init__(self, bookmark_callback: Callable[[], None] | None = None):
    super().__init__()
    self._bookmark_callback = bookmark_callback
    self._font = gui_app.font(FontWeight.SEMI_BOLD)
    self._states: dict[str, bool] = {}
    self._frame = 0
    self._last_picked_frames = 0xFFFF
    self._failed = False

  def set_bookmark_callback(self, callback: Callable[[], None]) -> None:
    self._bookmark_callback = callback

  def _read_states(self) -> None:
    for item in ITEMS:
      if item.param is not None:
        self._states[item.param] = ui_state.params.get_bool(item.param)

  def _update_state(self) -> None:
    if self._failed:
      return
    try:
      wm = read_wheel_menu()
      if wm is None:
        return
      self._frame += 1
      if (wm.open and self._frame % STATES_EVERY == 0) or not self._states:
        self._read_states()
      picked_frames = int(wm.pickedFrames)
      new_pick = wm.picked >= 0 and picked_frames < self._last_picked_frames
      self._last_picked_frames = picked_frames
      if new_pick:
        self._read_states()
        if wm.picked == BOOKMARK and self._bookmark_callback is not None:
          self._bookmark_callback()
    except Exception:
      self._fail()

  def _fail(self) -> None:
    cloudlog.exception("wheel menu overlay failed, off for this run")
    self._failed = True

  def _render(self, rect: rl.Rectangle) -> None:
    if self._failed:
      return
    try:
      wm = read_wheel_menu()
      if wm is None or alert_showing():
        return
      if wm.open:
        self._draw_menu(rect, int(wm.index))
      elif 0 <= wm.picked < len(ITEMS) and wm.pickedFrames < PICKED_SHOW_FRAMES:
        self._draw_note(rect, int(wm.picked))
    except Exception:
      self._fail()

  def _label_state(self, i: int) -> str:
    item = ITEMS[i]
    if item.param is None:
      return ""
    return "on" if self._states.get(item.param, False) else "off"

  def _row_units(self) -> float:
    """The widest row, label + gap + state pill, in text sizes."""
    label = max(measure_text_cached(self._font, item.label, 100).x for item in ITEMS) / 100
    pill = measure_text_cached(self._font, "off", 80).x / 100 + 0.8   # 0.8-size text + its padding
    return label + 0.8 + pill + PAD

  def _menu_size(self, rect: rl.Rectangle) -> float:
    """Text size: TEXT_SCALE of the view's height (2.6x the first version, read at a glance), shrunk only so every
    row fits the view's height and the longest row its width."""
    rows = len(ITEMS)
    size = rect.height * TEXT_SCALE
    size = min(size, rect.height * 0.9 / (ROW * rows + 2 * PAD))
    widest = self._row_units()
    size = min(size, rect.width * 0.92 / (widest + 2 * PAD))
    return max(size, 16)

  def _draw_menu(self, rect: rl.Rectangle, index: int) -> None:
    size = self._menu_size(rect)
    row_h = size * ROW
    pad = size * PAD
    width = min(rect.width * 0.92, size * (self._row_units() + 2 * PAD))
    height = pad * 2 + row_h * len(ITEMS)
    panel = rl.Rectangle(rect.x + (rect.width - width) / 2, rect.y + (rect.height - height) / 2, width, height)
    rl.draw_rectangle_rounded(panel, 0.08, 10, PANEL)
    for i, item in enumerate(ITEMS):
      row = rl.Rectangle(panel.x + pad * 0.5, panel.y + pad + i * row_h, panel.width - pad, row_h)
      if i == index:
        rl.draw_rectangle_rounded(row, 0.25, 8, HIGHLIGHT)
      text_y = row.y + (row_h - size) / 2
      rl.draw_text_ex(self._font, item.label, rl.Vector2(row.x + pad * 0.5, text_y), size, 0, TEXT if i == index else DIM)
      state = self._label_state(i)
      if state:
        self._draw_pill(state, size, row.x + row.width - pad * 0.5, row.y + row_h / 2)

  def _draw_pill(self, state: str, size: float, right: float, mid_y: float) -> None:
    """The state on a solid pill, right-aligned at right and centred on mid_y: green "on", gray "off"."""
    text_size = size * 0.8
    sz = measure_text_cached(self._font, state, int(text_size))
    w_pad, h = text_size * 0.5, size * 1.05
    pill = rl.Rectangle(right - sz.x - 2 * w_pad, mid_y - h / 2, sz.x + 2 * w_pad, h)
    on = state == "on"
    rl.draw_rectangle_rounded(pill, 1.0, 12, STATE_ON if on else STATE_OFF)
    rl.draw_text_ex(self._font, state, rl.Vector2(pill.x + w_pad, mid_y - text_size / 2), text_size, 0,
                    STATE_ON_TEXT if on else STATE_OFF_TEXT)

  def _draw_note(self, rect: rl.Rectangle, picked: int) -> None:
    item = ITEMS[picked]
    text = "Bookmark saved" if picked == BOOKMARK else f"{item.label}: {self._label_state(picked)}"
    size = rect.height * NOTE_SCALE
    size = int(max(min(size, rect.width * 0.92 / max(measure_text_cached(self._font, text, 100).x / 100 + 1.4, 1)), 16))
    sz = measure_text_cached(self._font, text, size)
    pad = size * 0.7
    note = rl.Rectangle(rect.x + (rect.width - sz.x) / 2 - pad, rect.y + rect.height * 0.12, sz.x + 2 * pad, sz.y + pad)
    rl.draw_rectangle_rounded(note, 0.4, 10, PANEL)
    rl.draw_text_ex(self._font, text, rl.Vector2(note.x + pad, note.y + pad / 2), size, 0, TEXT)
