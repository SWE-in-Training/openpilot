# Cinque V3 Jetlink experiment

Base: upstream `zoompilot/zoompilot` branch `jetson-trt`, commit
`bcb49d740eb7f7181c2c4aba6de5177b03f88ba3`.
Local branch: `cinque-v3-jetson-trt`.
Server checkout: `/home/dylan/jetlink-cinque-v3`, branch `cinque-v3-nvidia`.
The `jetlink_repo` gitlink pins the server/client package used by this integration.

The [server integration notes](../jetlink_repo/docs/cinque-v3.md) contain the
upstream commit map, artifact identities, TensorRT build details and GPU results.
The two key upstream changes are `64f9b47b6` (history moved into ONNX) and
`c6d13eb72` (merged Cinque V3). The intervening AMD/tinygrad precompiled runtime
migration is not merged into this branch.

Changes are limited to the Jetlink client, its dependency, and tests/documentation:

* V3 uses the official, hash-pinned ONNX; other models use existing LFS resolution.
* Warp dimensions come from the negotiated model contract. Physical camera names
  remain `img` and `big_img` even when ONNX uses `new_img` and `state_img_q`.
* V3 sends desire, traffic convention and action timing; history stays on the
  inference server. Legacy models keep their previous-feature feedback.
* The internal model, controls, vehicle integrations and fallback stay unchanged.

## Selecting V3

The external sunnypilot model-manager catalog does not yet list V3. This branch
adds it to Jetlink's local catalog and makes it the fallback/default for Jetlink,
while honoring any persisted model selection. To explicitly test V3 without
rewriting the stored selection, set this in the comma's launch environment so
both jetlinkd and modeld inherit it:

```sh
export JETLINK_MODEL_REF=c6d13eb723e0f6eee47ea7d56e47a700fba21380
```

Unset `JETLINK_MODEL_REF` to return to normal model-manager selection. The
internal-GPU model is independent of this override. An unlisted ref follows
existing behavior: log the missing selection and use the Jetlink default.

## Validation and installation status

The server's V3 build, NVIDIA execution, TCP framing, independent CPU parity,
legacy inference and reset checks passed. The changed comma-side adapter and
catalog/download paths were tested with device services mocked; no camera/GPU
warp or on-vehicle build was exercised. Server tests: 380 passed / 9 skipped.
Client tests: 76 passed plus 2 subtests. Changed files passed Ruff.

Both integration branches and the submodule commit are local and unpushed.
Before a remote device can clone this branch, publish the Jetlink commit in a
repository accessible to that device and update `.gitmodules` to that repository
if it differs from zoompilot/jetlink. Do not point a remote installation at an
unpublished submodule commit. The local clone is already populated and usable.

The separately tagged local NVIDIA image is `jetlink:cinque-v3-nvidia`; its
localhost smoke test loaded V3 and served three finite 18,452-value responses.
The temporary test container was stopped. The isolated ready-to-run cache is
`/home/dylan/jetlink-cinque-v3/validation/server-cache`. The original
`/home/dylan/jetlink-cache`, startup script and running services were not changed.
