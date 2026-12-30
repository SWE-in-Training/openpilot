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


@pytest.mark.parametrize("w,h", SIZES)
@pytest.mark.parametrize("open_", [True, False])
def test_its_text_is_big_inside_the_view_and_never_overlaps(overlay, monkeypatch, w, h, open_):
  # first drive (0000004f): the menu's text needed to be at least twice as large, 3x if it fits
  from openpilot.selfdrive.ui.sunnypilot.tests.helpers import Drawn
  from openpilot.sunnypilot.selfdrive.car.wheel_menu import ITEMS
  o, _, ui_state, mp = overlay
  o._states = {item.param: True for item in ITEMS if item.param}
  mp.setattr(ui_state, "sm", wheel(open_, 2, -1 if open_ else 2, 5), raising=False)
  drawn = Drawn(monkeypatch)
  _draw(o, w, h)
  assert drawn.texts and not o._failed
  for t, x0, y0, x1, y1 in drawn.texts:
    assert 0 <= x0 and x1 <= w and 0 <= y0 and y1 <= h, (t, x0, y0, x1, y1)
  boxes = [b[1:] for b in drawn.texts]
  for i, a in enumerate(boxes):
    for b in boxes[i + 1:]:
      assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], "texts overlap"
  if w >= 2000:  # the comma 3X: at least twice the first version's 5% of the view's height
    tallest = max(y1 - y0 for _, _, y0, _, y1 in drawn.texts) / 0.65  # ink height back to font size
    assert tallest >= 2 * 0.05 * h


def test_it_steps_aside_for_any_alert(overlay, monkeypatch):
  # drive feedback: it clashed with Set Speed Assist's own alert; the menu is lowest priority
  from openpilot.selfdrive.ui.sunnypilot.tests.helpers import Drawn
  o, _, ui_state, mp = overlay
  for open_, picked in ((True, -1), (False, 1)):
    sm = wheel(open_, 1, picked, 5)
    sm["selfdriveState"] = NS(alertSize=1)
    mp.setattr(ui_state, "sm", sm, raising=False)
    drawn = Drawn(monkeypatch)
    _draw(o, 2160, 1080)
    assert drawn.texts == []
    sm["selfdriveState"] = NS(alertSize=0)
    _draw(o, 2160, 1080)
    assert drawn.texts  # back once it's gone
  assert not o._failed


@pytest.mark.parametrize("w,h", SIZES)
def test_the_state_is_on_a_solid_pill_beside_its_label(overlay, monkeypatch, w, h):
  import raylib_nb as rl
  from openpilot.sunnypilot.selfdrive.car.wheel_menu import ITEMS
  o, _, ui_state, mp = overlay
  o._states = {item.param: i % 2 == 0 for i, item in enumerate(ITEMS) if item.param}
  mp.setattr(ui_state, "sm", wheel(True, 0), raising=False)
  pills = []
  rounded = rl.draw_rectangle_rounded

  def record(rect, roundness, segments, color):
    if color.a == 255:
      pills.append((rect.x, rect.y, rect.x + rect.width, rect.y + rect.height))
    rounded(rect, roundness, segments, color)
  mp.setattr(rl, "draw_rectangle_rounded", record)
  _draw(o, w, h)
  assert len(pills) == sum(1 for item in ITEMS if item.param)
  for x0, y0, x1, y1 in pills:
    assert 0 <= x0 and x1 <= w and 0 <= y0 and y1 <= h
