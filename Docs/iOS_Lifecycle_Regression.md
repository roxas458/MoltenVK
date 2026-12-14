<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# iOS swapchain lifecycle regression checklist

Status: proposed manual tests; device results have not been collected.
These scenarios cover the fork's image ownership and presentation completion changes.
Run against the same app, SDK, device and settings on the unmodified baseline
and the patched build. Record commit, OS version, device, logs and reproduction steps.

## 1. Background and foreground

Use an on-screen Vulkan sample with VK_EXT_metal_surface and ordinary swapchain
recreation. Pause submission when the app becomes inactive, as required by the
app's lifecycle. Resume when active. Repeat with a frame in flight, with the
device locked/unlocked, and after an orientation or drawable-size change.
Expected: no crash, invalid resource access or indefinite wait; normal rendering
resumes, or the app receives a recoverable surface/swapchain result and recreates
the affected objects. Do not submit GPU work while the app is in the background.

## 2. Completion and teardown

Exercise VK_KHR_present_wait2 on supported devices, with present IDs and
completion fences where supported. Recreate the swapchain while completion
callbacks are pending, respecting Vulkan object lifetime and synchronization
requirements. Also test ordinary queue/device idle teardown. Use Address
Sanitizer where supported, and Metal API validation in a separate diagnostic run.
Expected: no use-after-free, double release, missed completion for successful
presents, or lock-order hang. Compare reported results with the baseline.

## 3. Headless texture ownership

Where VK_EXT_headless_surface is supported, repeatedly create and destroy a
headless swapchain and wait for outstanding GPU work before teardown.
Use Instruments Allocations and Metal System Trace. Compare retained Metal
texture counts after warm-up and after each batch, allowing for driver caching.
Expected: no persistent growth attributable to the headless texture's extra
ownership reference. This scenario tests ownership, not headless presentation
timing semantics.

## 4. Refresh rate

Where VK_GOOGLE_display_timing is advertised, query
vkGetRefreshCycleDurationGOOGLE on supported on-screen and headless swapchains.
Test after orientation changes, reconnecting an external display on supported
hardware, and macOS display transitions. Expected: a positive refresh duration
and no null display-mode access. A 60 Hz fallback is an estimate, not a measured
display rate.

## 5. Capture and remaining investigation

Enable MVK_CONFIG_PERFORMANCE_TRACKING=1,
MVK_CONFIG_ACTIVITY_PERFORMANCE_LOGGING_STYLE=0,
MVK_CONFIG_PERFORMANCE_LOGGING_FRAME_COUNT=120 and MVK_CONFIG_LOG_LEVEL=3
in the test application's environment before instance creation.
Export a text console log and use Scripts/mvk_ios_perf.py to extract supported
performance reports. Capture Vulkan results, Metal errors, memory and resume
latency separately. Report GPU timing and process memory as different measures.

## 6. Missing drawable or command buffer (0.3.0 fork changes)

Use a debug build and controlled fault injection in a local test build (do not
ship fault injection). Exercise each failure independently, with and without
present fences and with more than one swapchain image:

- On-screen drawable unavailable: force getCAMetalDrawable to return nil with a
  recorded error. Verify that no presented handler is registered and that the
  selected acquisition signaler is untracked on command buffer completion.
  Verify no false display timing record and no success notification for the
  failed present ID. Recreate the swapchain as appropriate for the result.
- Headless drawable intentionally nil: verify that the command buffer completion
  releases the image reference and signaler and notifies the present ID on
  successful execution. No physical display timing should be synthesized.
- Nil command buffer: force the queue's present command buffer allocation to
  fail. Verify no additional image/fence retain and no callback registration.
  Verify error propagation and valid teardown of the acquired image. This patch
  does not implement retry or recovery of an acquired image in that failure case.
- Normal drawable: run the existing Cube demo and compare frame pacing and
  image/fence behavior to the baseline. Verify the watermark still works when
  enabled. The ordinary scheduled/presented callback sequence is unchanged.
- GPU command buffer error: collect the Metal error domain, code, description
  and encoder status if available. Device-loss policy is unchanged. Check
  that headless errors do not advance the completed present ID.
- Repeat background/foreground with app-controlled pausing. Use Instruments
  Allocations for CPU allocations, Metal resource views for GPU allocations,
  and compare after warm-up over repeated cycles.

Unresolved: normal drawable callbacks that are never delivered after a GPU
failure, asynchronous per-swapchain result reporting, finite acquire/present
timeout semantics, and concurrent surface-layer ownership. No claim is made
that all lifecycle hangs or memory leaks have been resolved.

Suggested matrix: iPhone with A-series SoC (including A15 if available), a second
iOS version/device if available, iOS Simulator (not a substitute for real Metal
hardware), and macOS for the display-mode guard. Mark each scenario pass/fail/
unsupported/not run with evidence. No performance improvement is claimed until
baseline and patched hardware results are compared.
