# Cinque V3 Jetlink experiment

Base: upstream `zoompilot/zoompilot` branch `jetson-trt`, commit
`bcb49d740eb7f7181c2c4aba6de5177b03f88ba3`.
Local branch: `cv3`.
Server checkout: `/home/dylan/jetlink-cinque-v3`, branch `cv3`.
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

## Install and select V3

Install **`SWE-in-Training/cv3`** on the comma 4. This resolves to
`https://installer.comma.ai/SWE-in-Training/cv3`, which installs the `cv3`
branch of `SWE-in-Training/openpilot`.

Enable Jetlink in the accelerator settings. On sunnylink, open the device's
Models page, refresh it, choose **Big Models**, and select
**Cinque V3 (Jetlink NVIDIA)** while parked. The device publishes the branch's
catalog URL in `ModelManager_ActiveJson`; both the model manager and sunnylink
read the same fourteen-entry catalog. The existing thirteen models remain.
The big-model catalog refreshes on manager startup so an old branch's cached
catalog cannot hide V3 for an hour. The old cache remains the offline fallback.

No launch override is required. If you previously set `JETLINK_MODEL_REF`, unset
it so the picker controls selection. The override remains a diagnostic option.
V3 is Jetlink-only; its ONNX is provisioned by the accelerator, and the catalog
does not advertise an AMD/native model artifact. The internal model is unchanged.

## NVIDIA PC

Server source and Dockerfile:
<https://github.com/SWE-in-Training/jetlink/tree/cv3>.
The Jetlink submodule URL points to that repository and pins its tested commit.

```sh
git clone -b cv3 https://github.com/SWE-in-Training/jetlink.git
cd jetlink
docker build -f docker/Dockerfile.cv3 -t jetlink:cv3 .
./scripts/install-cv3-desktop.sh
```

Open **Jetlink CV3** on the desktop. The terminal runs the USB inference server;
**Ctrl+C** stops it. It uses `~/jetlink-cv3-cache`. The old desktop icon,
`start-jetlink.sh`, and `jetlink-cache` are unchanged.

## Validation

The server's fresh V3 build, NVIDIA execution, TCP framing, independent CPU
parity, legacy inference and reset checks passed. Server tests: 380 passed /
9 skipped. Client helper/adapter tests: 76 passed plus 2 subtests, with device
services mocked. Two catalog tests passed, and the actual C4 Cap'n Proto parser
and model-manager selection method accepted the catalog and stored the V3 ref
in the big-model slot. Sunnylink frontend source was checked at
`7edbc84f605e36dcf1f761401b3e3065e6b64e11`: it reads the advertised catalog URL
and sends the selected ref using `ModelManager_DownloadRef`.

The reproducible image built locally and served three finite GPU inference
responses. The installed desktop icon launched the USB server; it preloaded
V3 and waited for the comma gadget. Camera warp, a complete C4 build, live
sunnylink rendering, and physical USB communication still require the device
installation and connection. No vehicle test has been claimed.
