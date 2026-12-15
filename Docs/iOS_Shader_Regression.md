<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# iOS shader translation and GPU validation (fork 0.4.0)

This is a validation plan, not measured performance or a completed native test run.
Keep the upstream MoltenVK version and binary cache format unchanged.

## Build and shader conversion

On macOS, with Xcode and dependencies required by the upstream README, build
the native converter using the upstream Xcode project or packaging scheme.
Run the iOS device and simulator builds with:

    bash Scripts/build_ios_experimental.sh both

Run the regression harness against the built macOS converter executable
with glslangValidator from the Vulkan SDK on PATH:

    python3 Scripts/test_shader_conversion.py /path/to/MoltenVKShaderConverter

The harness covers valid vertex, fragment and compute shaders, and empty,
truncated, non-word-aligned, header-only and invalid-opcode SPIR-V files
with diagnostic logging off/on. It expects malformed input to fail normally
without producing an MSL file. Run malformed cases with SPIRV-Cross exceptions
enabled; assertion-only builds may intentionally abort. The converter CLI's
exit code alone does not prove that the Metal validation compiler accepted the
generated source; inspect the compilation messages and test the actual runtime.

## Native runtime regressions

* Create shader modules with a valid header and valid code; verify normal
  graphics/compute pipeline creation. For malformed inputs, use controlled
  internal tests rather than treating invalid Vulkan API usage as supported.
* Test direct MSL source with a bounded non-null-terminated payload, a truncated
  MSL header, invalid UTF-8, and a compiled library with an invalid payload.
  Direct MSL loading is an internal/nonstandard path, not a new supported API.
* With macro-based specialization, create distinct variants in a source
  pipeline cache, merge into a destination cache, destroy the source cache,
  and recreate the same pipelines using the destination. Repeat in reverse
  teardown order; run Address Sanitizer where supported. Copies deliberately
  rebuild their owned macro variants lazily rather than sharing raw pointers.
* Verify that a missing shader library, including a compile-required cache miss,
  does not set APPLICATION_PIPELINE_CACHE_HIT. A successful lookup should still
  report the existing cache feedback. Cache serialization is unchanged.
* Exercise successful and failed Metal library compilation. Ensure empty or
  invalid UTF-8 source and nil library without NSError generate diagnostics.

## Metal buffer allocator audit

MVKMTLBufferAllocationPool already pools fixed-size regions, applies device
buffer alignment through MVKMTLBufferAllocator, and marks idle buffers volatile.
The source audit identified that newBufferWithLength can return nil but callers
currently expect a non-null allocation object. Correct failure propagation
requires reviewing allocation consumers, not simply changing the return value.
Pool sizing, purgeability, residency and allocation failure semantics are
unchanged in this patch. Do not tune them without workload measurements.

## Apple GPU measurement matrix

Compare baseline and patched commits on the same physical device (A15 and a
second supported device if available), iOS version, render resolution, shader
set and thermal conditions. Simulator results are useful for build and basic
correctness checks, not physical GPU throughput. Use the Cube demo and a
representative Vulkan engine workload with permission to use its assets.

Record cold pipeline creation with an empty cache and warm pipeline creation
with a reused compatible cache. Capture shader translation, library compilation,
cache lookup, GPU execution and frame interval statistics with MoltenVK's
existing performance tracking. Measure CPU allocations with Instruments and
GPU resources with Metal tools separately. Apple unified memory means those
figures must not simply be added to estimate total physical usage.
Record median and percentile frame times from per-frame captures, not from
the cumulative averages in the existing log parser.

Do not claim FPS gains, reduced memory consumption or broader device
compatibility until comparable hardware measurements and Vulkan correctness
tests are available. No Apple-specific shader fast-math or cache key policy
changes are made here.
