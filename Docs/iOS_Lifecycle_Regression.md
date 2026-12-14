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

Review the nil CAMetalDrawable path in MVKPresentableSwapchainImage separately:
the presented-handler callback may not be delivered for a missing drawable.
A fix must preserve signaling, image availability, and present-result semantics,
including the intentional headless case. This patch does not change that path.
Likewise, acquire/present timeout semantics and surface-layer lifetime races
remain separate audit items.

Suggested matrix: iPhone with A-series SoC (including A15 if available), a second
iOS version/device if available, iOS Simulator (not a substitute for real Metal
hardware), and macOS for the display-mode guard. Mark each scenario pass/fail/
unsupported/not run with evidence. No performance improvement is claimed until
baseline and patched hardware results are compared.
