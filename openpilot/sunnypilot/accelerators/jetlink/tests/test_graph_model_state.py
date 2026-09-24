"""Exercise the real adapter class without loading comma camera/GPU libraries."""
import ast
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from jetlink.spec import ModelSpec


def adapter_class():
  # Only the class is isolated; __init__ and run are the production methods.
  # Camera, warp and parser are supplied like hardware test doubles.
  source = Path(__file__).parents[1] / 'model_state.py'
  tree = ast.parse(source.read_text())
  cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'JetlinkModelState')
  module = ast.parse('from __future__ import annotations')
  module.body.append(cls)

  class Tensor:
    def __init__(self, value, **kwargs):
      self.value = value

    def realize(self):
      return self

  namespace = {
    'np': np, 'time': time, 'ModelStateBase': object, 'Tensor': Tensor,
    'Device': SimpleNamespace(DEFAULT='CPU'),
    'ModelConstants': SimpleNamespace(DESIRE_LEN=8), 'V2ModelConstants': object,
    'LAT_SMOOTH_SECONDS': 0, 'LONG_SMOOTH_SECONDS': 0, 'get_action_from_model': lambda: None,
    'get_nv12_info': lambda w, h: (w, h, w, w*h*3//2),
    'Parser': lambda: SimpleNamespace(parse_outputs=lambda x: x),
    'warp_cache': Mock(), 'cloudlog': Mock(), 'SEND_RAW_PRED': False, 'SLOW_FRAME': 100,
  }
  exec(compile(module, str(source), 'exec'), namespace)
  return namespace['JetlinkModelState'], namespace


def model_spec(graph):
  shapes = {'traffic_convention': (1, 2), 'action_t': (1, 2)}
  outputs = {'outputs': (1, 8)}
  if graph:
    shapes.update(new_img=(2, 6, 2, 2), desire=(8,), state_img_q=(2, 5, 6, 2, 2),
                  state_desire_q=(132, 1, 8), state_feat_q=(128, 1, 4))
    outputs.update({'next_' + k: v for k, v in shapes.items() if k.startswith('state_')})
  else:
    shapes.update(img=(1, 12, 2, 2), big_img=(1, 12, 2, 2), desire_pulse=(1, 33, 8), features_buffer=(1, 32, 4))
  return ModelSpec('a'*64, 100, 4, shapes, outputs, {'hidden_state': slice(4, 8)}, None)


@pytest.mark.parametrize('graph', [False, True])
def test_camera_names_packing_feedback_and_desire_pulse(graph):
  adapter, deps = adapter_class()
  spec = model_spec(graph)
  client = Mock()
  client.infer_end.return_value = np.arange(8, dtype=np.float32)
  client.last_timings = (0, 0, 0)
  client.t.last_receive = {}
  state = adapter(10, 10, client, spec)
  deps['warp_cache'].load_warp.assert_called_once_with(10, 10, 4, 4)
  assert state.vision_input_names == ['img', 'big_img']
  assert state.packed.size == (12 if graph else 16)
  state.full_frames = {'img': object(), 'big_img': object()}
  deps['warp_cache'].call_warp.return_value = SimpleNamespace(data=lambda: memoryview(np.zeros(spec.warped_shape, np.uint8)))
  inputs = {'desire_pulse': np.eye(8, dtype=np.float32)[1],
            'traffic_convention': np.array([1, 0]), 'action_t': np.zeros(2)}
  transforms = {'img': np.eye(3), 'big_img': np.eye(3)}
  state.run({}, transforms, inputs)
  assert state.npy['desire'][1] == 1
  assert client.infer_begin.call_args.kwargs['reset'] is True
  if graph:
    assert 'prev_feat' not in state.npy
  else:
    np.testing.assert_array_equal(state.npy['prev_feat'], [[4, 5, 6, 7]])
  state.run({}, transforms, inputs)
  assert not state.npy['desire'].any()
  assert client.infer_begin.call_args.kwargs['reset'] is False
