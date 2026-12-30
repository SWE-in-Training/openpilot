"""The wheel menu: opened by a distance-button hold, moved with up and down, picked with the distance button, closed
after 4 s idle. Its presses never reach the cruise speed or selfdrived."""
from types import SimpleNamespace as NS

from opendbc.car import structs
from openpilot.sunnypilot.selfdrive.car import wheel_menu as wm
from openpilot.sunnypilot.selfdrive.car.wheel_menu import ITEMS, WheelMenu

BT = structs.CarState.ButtonEvent.Type


class FakeParams:
  def __init__(self, **values):
    self.values = {"WheelMenu": True, **values}

  def get_bool(self, key):
    return bool(self.values.get(key, False))

  def put_bool(self, key, val, block=False):
    self.values[key] = bool(val)


def cs(*events, available=True):
  return NS(buttonEvents=[structs.CarState.ButtonEvent(pressed=p, type=t) for t, p in events],
            cruiseState=NS(available=available))


def menu(**values):
  return WheelMenu(NS(openpilotLongitudinalControl=True), FakeParams(**values))


def step(m, *events, long_ready=True, available=True):
  c = cs(*events, available=available)
  m.update(c, long_ready)
  return [(be.type, be.pressed) for be in c.buttonEvents]


def hold_open(m):
  out = step(m, (BT.gapAdjustCruise, True))
  for _ in range(wm.OPEN_FRAMES):
    out += step(m)
  assert m.open
  out += step(m, (BT.gapAdjustCruise, False))
  assert m.open  # releasing the hold that opened it picks nothing
  return out


def test_a_distance_hold_opens_it_and_reaches_selfdrived_as_nothing():
  m = menu()
  out = hold_open(m)
  assert out == []  # no gap events: no personality step, and selfdrived's own hold never fires
  assert m.index == 0


def test_a_short_distance_press_still_steps_the_follow_distance():
  m = menu()
  out = step(m, (BT.gapAdjustCruise, True))
  for _ in range(10):
    out += step(m)
  out += step(m, (BT.gapAdjustCruise, False))
  assert out == [(BT.gapAdjustCruise, True), (BT.gapAdjustCruise, False)]  # one short press, on release
  assert not m.open


def test_up_and_down_move_it_and_never_reach_the_cruise_speed():
  m = menu()
  hold_open(m)
  assert step(m, (BT.decelCruise, True)) == [] and m.index == 1
  assert step(m, (BT.decelCruise, False)) == []  # the release would have changed the speed
  assert step(m, (BT.accelCruise, True), (BT.accelCruise, False)) == [] and m.index == 0
  assert step(m, (BT.resumeCruise, True)) == [] and m.index == len(ITEMS) - 1  # wraps
  assert step(m, (BT.resumeCruise, False)) == []
  assert step(m, (BT.setCruise, True), (BT.setCruise, False)) == [] and m.index == 0  # set can't engage either


def test_a_speed_button_held_before_it_opened_is_still_let_go():
  m = menu()
  assert step(m, (BT.accelCruise, True)) == [(BT.accelCruise, True)]
  hold_open(m)
  assert step(m, (BT.accelCruise, False)) == [(BT.accelCruise, False)]  # the cruise helper's timer ends


def test_a_distance_press_picks_and_closes():
  m = menu(RainbowMode=False)
  hold_open(m)
  step(m, (BT.decelCruise, True), (BT.decelCruise, False))
  assert ITEMS[m.index].param == "RainbowMode"
  assert step(m, (BT.gapAdjustCruise, True)) == []
  assert step(m, (BT.gapAdjustCruise, False)) == []
  assert not m.open and m.params.values["RainbowMode"] is True
  assert m.picked == 1


def test_the_first_item_is_set_speed_assist():
  m = menu(ExperimentalModeSetSpeed=True)
  hold_open(m)
  step(m, (BT.gapAdjustCruise, True), (BT.gapAdjustCruise, False))
  assert m.params.values["ExperimentalModeSetSpeed"] is False


def test_a_bookmark_pick_is_left_to_the_ui():
  m = menu()
  hold_open(m)
  for _ in range(wm.BOOKMARK):
    step(m, (BT.decelCruise, True), (BT.decelCruise, False))
  step(m, (BT.gapAdjustCruise, True), (BT.gapAdjustCruise, False))
  w = NS()
  m.fill(w)
  assert not w.open and w.picked == wm.BOOKMARK and w.pickedFrames == 0


def test_it_closes_after_4_s_with_nothing_pressed():
  m = menu()
  hold_open(m)
  for _ in range(wm.IDLE_FRAMES - 2):
    step(m)
  assert m.open
  step(m, (BT.decelCruise, True), (BT.decelCruise, False))  # a press starts the 4 s again
  for _ in range(wm.IDLE_FRAMES - 2):
    step(m)
  assert m.open
  step(m)
  step(m)
  assert not m.open


def test_off_or_not_ready_it_changes_nothing():
  for m, ready in ((menu(WheelMenu=False), True), (menu(), False)):
    out = step(m, (BT.gapAdjustCruise, True), long_ready=ready)
    for _ in range(wm.OPEN_FRAMES + 5):
      out += step(m, long_ready=ready)
    out += step(m, (BT.decelCruise, True), (BT.gapAdjustCruise, False), long_ready=ready)
    assert not m.open
    assert out == [(BT.gapAdjustCruise, True), (BT.decelCruise, True), (BT.gapAdjustCruise, False)]


def test_cancel_closes_it_and_still_cancels():
  m = menu()
  hold_open(m)
  assert step(m, (BT.cancel, True)) == [(BT.cancel, True)]
  assert not m.open


def test_it_closes_when_cruise_goes_unavailable():
  m = menu()
  hold_open(m)
  step(m, available=False)
  assert not m.open


def test_a_fault_turns_it_off_and_leaves_the_buttons_alone():
  m = menu()

  def boom(*a, **k):
    raise RuntimeError("bug")
  m.update = boom
  c = cs((BT.decelCruise, True))
  w = NS(open=True)
  m.safe_update(c, w, True)
  assert m.failed and w.open is False
  assert [(be.type, be.pressed) for be in c.buttonEvents] == [(BT.decelCruise, True)]
  m.safe_update(c, w, True)  # and stays out of the way


def capnp_cs(*events, available=True):
  """A CarState as card has it: a capnp message, events inside its own list (as VW's carstate builds them)."""
  from opendbc.car.structs import car
  c = car.CarState.new_message()
  c.buttonEvents = [structs.CarState.ButtonEvent(pressed=p, type=t) for t, p in events]
  c.cruiseState.available = available
  return c


def test_on_a_capnp_car_state_a_closed_menu_passes_every_press_as_it_came():
  # drive 00000051: putting the message's own elements back blanked them; every up/down came out "unknown,
  # released" and the set speed never changed
  m = menu()
  for name in ("accelCruise", "decelCruise", "setCruise", "resumeCruise", "cancel"):
    for pressed in (True, False):
      c = capnp_cs((getattr(BT, name), pressed))
      m.safe_update(c, NS(), True)
      assert [(str(be.type), be.pressed) for be in c.buttonEvents] == [(name, pressed)]


def test_on_a_capnp_car_state_the_menu_still_works():
  m = menu(RainbowMode=False)
  c = capnp_cs((BT.gapAdjustCruise, True))
  m.safe_update(c, NS(), True)
  for _ in range(wm.OPEN_FRAMES):
    m.safe_update(capnp_cs(), NS(), True)
  c = capnp_cs((BT.gapAdjustCruise, False), (BT.decelCruise, True))
  m.safe_update(c, NS(), True)
  assert m.open and m.index == 1 and len(c.buttonEvents) == 0
  c = capnp_cs((BT.decelCruise, False), (BT.gapAdjustCruise, True))
  m.safe_update(c, NS(), True)
  assert len(c.buttonEvents) == 0
  c = capnp_cs((BT.gapAdjustCruise, False))
  m.safe_update(c, NS(), True)
  assert not m.open and m.params.values["RainbowMode"] is True and len(c.buttonEvents) == 0
  c = capnp_cs((BT.gapAdjustCruise, True), (BT.gapAdjustCruise, False))  # a short press, closed: passes as one
  m.safe_update(c, NS(), True)
  assert [(str(be.type), be.pressed) for be in c.buttonEvents] == [("gapAdjustCruise", True), ("gapAdjustCruise", False)]


def test_a_fault_on_a_capnp_car_state_leaves_the_presses_intact():
  m = menu()

  def boom(*a, **k):
    raise RuntimeError("bug")
  m.update = boom
  c = capnp_cs((BT.decelCruise, True))
  m.safe_update(c, NS(), True)
  assert [(str(be.type), be.pressed) for be in c.buttonEvents] == [("decelCruise", True)]
