"""
Copyright (c) 2026-, Zeph Leggett.

This file is part of zoompilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

The wheel menu: a few zoompilot settings and actions picked from the steering wheel, shown semi-transparent over
the camera view so the road stays in sight.

  - Hold the distance button OPEN_FRAMES (0.5 s, the hold that switched Set Speed Assist) and the menu opens.
  - Up and down move through it; a press of the distance button picks the highlighted item.
  - With nothing pressed for IDLE_FRAMES (4 s), or once something is picked, it closes.

Runs in card, before the cruise speed sees the buttons: while the menu is open, presses of the speed buttons (and
their releases) are taken out of carState, so the set speed never moves and a press can't engage. A release of a
press made before the menu opened still goes through, so the cruise helper's hold timers never stick. With the menu
on, the distance button reaches selfdrived only as a short press (press and release in one frame) when it wasn't the
menu's: the follow distance still steps on a short press, and selfdrived's own hold never fires.

Only with openpilot longitudinal: on a car whose own cruise reads the buttons, it would still see the presses.
"""
from dataclasses import dataclass

from opendbc.car import structs
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog

ButtonType = structs.CarState.ButtonEvent.Type

PARAM = "WheelMenu"
OPEN_FRAMES = 50       # card runs at 100 Hz: a 0.5 s hold of the distance button
IDLE_FRAMES = 400      # 4 s with nothing pressed: back to the full road view
PICKED_SHOW_FRAMES = 150  # the UI shows what a pick changed for 1.5 s
PARAMS_FRAMES = 100

UP = (ButtonType.accelCruise, ButtonType.resumeCruise)
DOWN = (ButtonType.decelCruise, ButtonType.setCruise)
SPEED_BUTTONS = UP + DOWN


@dataclass(frozen=True)
class Item:
  key: str
  label: str
  param: str | None = None   # a bool setting the pick switches; None for an action the UI carries out


# In menu order. Set Speed Assist is first: the hold that opens the menu used to switch it.
ITEMS = (
  Item("setSpeedAssist", "Set Speed Assist", "ExperimentalModeSetSpeed"),
  Item("rainbow", "Rainbow mode", "RainbowMode"),
  Item("homeModel", "Model on home screen", "HomeShowActiveModel"),
  Item("bookmark", "Drop a bookmark"),
)
BOOKMARK = next(i for i, item in enumerate(ITEMS) if item.key == "bookmark")


def _event(button_type, pressed: bool):
  return structs.CarState.ButtonEvent(pressed=bool(pressed), type=button_type)


def _copies(events) -> list:
  """Fresh copies of button events. CS is a capnp message in card: putting its own buttonEvents elements back into
  it blanks them (the list is re-made before they're read), and every up/down came out as unknown, released, so the
  set speed never changed (drive 00000051)."""
  return [_event(be.type, be.pressed) for be in events]


class WheelMenu:
  def __init__(self, CP: structs.CarParams, params: Params | None = None):
    self.long = CP.openpilotLongitudinalControl
    self.params = params or Params()
    self.frame = 0
    self.enabled = False
    self._read_params()
    self.open = False
    self.index = 0
    self.idle = 0
    self.gap_held = 0           # frames the distance button has been down, 0 while up
    self.gap_owned = False      # this distance press opened the menu: its release picks nothing
    self.owned: set = set()     # speed buttons pressed while open: their releases are the menu's too
    self.picked = -1
    self.picked_frames = 0
    self.failed = False

  def _read_params(self) -> None:
    self.enabled = self.long and self.params.get_bool(PARAM)

  def safe_update(self, CS, wm_msg, long_ready: bool) -> None:
    """update() and fill() for card: a fault here turns the menu off for the drive and leaves the buttons as the
    car sent them. card is the car's control loop; a menu must never stop it."""
    if self.failed:
      return
    events = _copies(CS.buttonEvents)
    try:
      self.update(CS, long_ready)
      self.fill(wm_msg)
    except Exception:
      cloudlog.exception("wheel menu failed, off for this drive")
      self.failed = True
      CS.buttonEvents = events
      try:
        wm_msg.open = False
      except Exception:
        pass

  def update(self, CS, long_ready: bool = True) -> None:
    """Take the menu's presses out of CS.buttonEvents (in place) and step the menu. long_ready: openpilot
    longitudinal with nothing stock reading the buttons (Mazda's cruise before the radar takeover still does)."""
    self.frame += 1
    if self.frame % PARAMS_FRAMES == 0:
      self._read_params()
    self.picked_frames = min(self.picked_frames + 1, 0xFFFF)
    if not (self.enabled and long_ready):
      if self.open or self.gap_held or self.owned:
        self._close()
        self.gap_held, self.gap_owned, self.owned = 0, False, set()
      return

    events_out = []
    gap_released = False
    for be in CS.buttonEvents:
      if be.type == ButtonType.gapAdjustCruise:
        if be.pressed:
          self.gap_held = max(self.gap_held, 1)
        else:
          gap_released = True
        continue  # the distance button reaches selfdrived only as the short press below
      if be.type in SPEED_BUTTONS:
        if be.pressed and self.open:
          self.owned.add(be.type)
          self._move(-1 if be.type in UP else 1)
          continue
        if not be.pressed and be.type in self.owned:
          self.owned.discard(be.type)
          continue
      if be.type == ButtonType.cancel and be.pressed and self.open:
        self._close()  # and cancel still does what it does
      events_out.append(_event(be.type, be.pressed))

    if self.gap_held and not gap_released:
      self.gap_held += 1
      if not self.open and self.gap_held >= OPEN_FRAMES and CS.cruiseState.available:
        self.open, self.index, self.idle, self.gap_owned = True, 0, 0, True

    if gap_released:
      held = self.gap_held
      self.gap_held = 0
      if self.gap_owned:
        self.gap_owned = False      # the hold that opened it
        self.idle = 0
      elif self.open:
        self._pick()
      elif held < OPEN_FRAMES:
        events_out += [_event(ButtonType.gapAdjustCruise, True), _event(ButtonType.gapAdjustCruise, False)]

    if self.open:
      pressed_now = self.gap_held or self.owned
      self.idle = 0 if pressed_now else self.idle + 1
      if self.idle >= IDLE_FRAMES or not CS.cruiseState.available:
        self._close()

    if events_out != [] or len(CS.buttonEvents):
      CS.buttonEvents = events_out  # fresh copies only (_copies)

  def _move(self, step: int) -> None:
    self.index = (self.index + step) % len(ITEMS)
    self.idle = 0

  def _pick(self) -> None:
    item = ITEMS[self.index]
    if item.param is not None:
      self.params.put_bool(item.param, not self.params.get_bool(item.param))  # written off this thread
    self.picked, self.picked_frames = self.index, 0
    self._close()

  def _close(self) -> None:
    self.open = False
    self.idle = 0

  def fill(self, wm) -> None:
    wm.open = self.open
    wm.index = self.index
    wm.picked = self.picked if self.picked_frames < PICKED_SHOW_FRAMES else -1
    wm.pickedFrames = self.picked_frames
