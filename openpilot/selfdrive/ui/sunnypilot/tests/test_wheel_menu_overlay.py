"""
Copyright (c) 2026-, Zeph Leggett.

This file is part of zoompilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

The wheel menu over the camera view: it draws open, after a pick and closed at the comma 3X's and the comma four's
sizes, sends a picked bookmark once, and never takes the onroad view down: no carStateSP, a broken one, or a fault
while drawing all draw nothing. Both onroad views build with it.
"""
import os
os.environ["BIG"] = "1"
os.environ.setdefault("SCALE", "0.5")
from types import SimpleNamespace as NS

import pytest

SIZES = [(2160, 1080), (536, 240)]  # comma 3X, comma four


class SM(dict):
  pass


def wheel(open_=False, index=0, picked=-1, picked_frames=0xFFFF):
  return SM(carStateSP=NS(zoompilot=NS(wheelMenu=NS(open=open_, index=index, picked=picked, pickedFrames=picked_frames))))


@pytest.fixture
def overlay(params, monkeypatch):
  from openpilot.selfdrive.ui.sunnypilot.onroad.wheel_menu import WheelMenuOverlay
  from openpilot.selfdrive.ui.ui_state import ui_state
  monkeypatch.setattr(ui_state, "sm", wheel(), raising=False)
  sent = []
  return WheelMenuOverlay(lambda: sent.append(1)), sent, ui_state, monkeypatch


def _draw(o, w, h):
  from openpilot.selfdrive.ui.sunnypilot.tests.helpers import render
  render(o, w, h)


@pytest.mark.parametrize("w,h", SIZES)
def test_it_draws_open_picked_and_closed(overlay, w, h):
  from openpilot.sunnypilot.selfdrive.car.wheel_menu import ITEMS
  o, _, ui_state, mp = overlay
  for i in range(len(ITEMS)):
    mp.setattr(ui_state, "sm", wheel(True, i), raising=False)
    _draw(o, w, h)
  for i in range(len(ITEMS)):
    mp.setattr(ui_state, "sm", wheel(False, 0, i, 10), raising=False)
    _draw(o, w, h)
  mp.setattr(ui_state, "sm", wheel(), raising=False)
  _draw(o, w, h)
  assert not o._failed


def test_a_picked_bookmark_is_sent_once(overlay):
  from openpilot.sunnypilot.selfdrive.car.wheel_menu import BOOKMARK
  o, sent, ui_state, mp = overlay
  for frames in (0, 1, 2, 3):
    mp.setattr(ui_state, "sm", wheel(False, 0, BOOKMARK, frames), raising=False)
    _draw(o, 800, 400)
  assert sent == [1]
  mp.setattr(ui_state, "sm", wheel(False, 0, BOOKMARK, 0), raising=False)  # picked again
  _draw(o, 800, 400)
  assert sent == [1, 1]


@pytest.mark.parametrize("sm", [SM(), SM(carStateSP=None), SM(carStateSP=NS(zoompilot=NS()))])
def test_nothing_to_read_draws_nothing(overlay, sm):
  o, _, ui_state, mp = overlay
  mp.setattr(ui_state, "sm", sm, raising=False)
  _draw(o, 800, 400)
  assert not o._failed


def test_a_fault_while_drawing_turns_it_off_not_the_view(overlay):
  o, _, ui_state, mp = overlay
  mp.setattr(ui_state, "sm", wheel(True, 0), raising=False)

  def boom(*a, **k):
    raise RuntimeError("bug")
  mp.setattr(o, "_draw_menu", boom)
  _draw(o, 800, 400)  # raises nothing
  assert o._failed
  _draw(o, 800, 400)


def test_both_onroad_views_build_with_it(params, monkeypatch):
  import raylib_nb as rl
  from openpilot.system.ui.lib.application import gui_app
  # image assets are LFS objects a fresh checkout may lack: stand in a blank image of the asked size
  monkeypatch.setattr(type(gui_app), "_load_image_from_path",
                      lambda self, path, width=None, height=None, *a, **k: rl.gen_image_color(int(width or 8), int(height or 8), rl.BLANK))
  from openpilot.selfdrive.ui.mici.onroad.augmented_road_view import AugmentedRoadView as Mici
  from openpilot.selfdrive.ui.onroad.augmented_road_view import AugmentedRoadView as Tizi
  from openpilot.selfdrive.ui.sunnypilot.tests.helpers import render
  for view in (Tizi(), Mici(bookmark_callback=lambda: None)):
    render(view, 800, 400)  # offroad: the view's own path, with the menu built in
  assert Tizi().wheel_menu is not None
