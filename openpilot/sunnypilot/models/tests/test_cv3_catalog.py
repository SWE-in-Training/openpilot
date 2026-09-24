"""The published sunnylink catalog preserves old models and resolves the V3 ref."""
import ast
import json
from pathlib import Path

from jetlink.models import CINQUE_V3_REF

ROOT = Path(__file__).parents[1]


def test_published_catalog_has_unique_selectable_v3():
  catalog = json.loads((ROOT / 'catalogs/chestnut_cv3.json').read_text())
  refs = [b['ref'] for b in catalog['bundles']]
  assert len(refs) == len(set(refs))
  v3, = [b for b in catalog['bundles'] if b['ref'] == CINQUE_V3_REF]
  assert v3['display_name'] == 'Cinque V3 (Jetlink NVIDIA)'
  assert v3['short_name'] == 'CV3'
  assert int(v3['minimum_selector_version']) == 19
  assert v3['is_big'] and v3['is_20hz']
  assert v3['models'] == []  # Jetlink provisions the pinned ONNX independently.
  assert '68b5f8e48602f4f88041efd7de6c99e97fda454e' in refs  # Cinque Terre
  assert '37bfa1413edcdc2e8844984b83727c33f81d8f46' in refs  # Cinque v2


def test_sunnylink_and_device_use_the_same_public_catalog():
  tree = ast.parse((ROOT / 'fetcher.py').read_text())
  fetcher = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'ModelFetcher')
  urls = {n.targets[0].id: ast.literal_eval(n.value) for n in fetcher.body
          if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
          and n.targets[0].id in ('MODEL_URL', 'MODEL_URL_CHESTNUT')}
  assert urls['MODEL_URL_CHESTNUT'] == (
    'https://raw.githubusercontent.com/SWE-in-Training/openpilot/cv3/'
    + 'openpilot/sunnypilot/models/catalogs/chestnut_cv3.json')
  assert 'sunnypilot/sunnypilot-models' in urls['MODEL_URL']
