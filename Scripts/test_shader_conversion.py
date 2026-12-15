#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the built MoltenVKShaderConverterTool against shader fixtures.

Usage: python3 Scripts/test_shader_conversion.py /path/to/MoltenVKShaderConverter
Requires glslangValidator (Vulkan SDK) on PATH and a native converter build.
"""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

TOOL = None
GLSLANG = None

SHADERS = {
    "vert": """#version 450
layout(location=0) in vec3 position;
void main() { gl_Position = vec4(position, 1.0); }
""",
    "frag": """#version 450
layout(location=0) out vec4 color;
void main() { color = vec4(0.2, 0.4, 0.6, 1.0); }
""",
    "comp": """#version 450
layout(local_size_x=8) in;
layout(set=0, binding=0) buffer Data { uint values[]; } data;
void main() { data.values[gl_GlobalInvocationID.x] += 1u; }
""",
}


class ShaderRegression(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def convert(self, source, output, logging=False):
        command = [str(TOOL), "-si", str(source), "-mo", str(output),
                   "-mp", "ios", "-mv", "2.4"]
        if logging:
            command.append("-l")
        return subprocess.run(command, capture_output=True, text=True,
                              errors="replace", timeout=60)

    def test_valid_shaders(self):
        for stage, source in SHADERS.items():
            with self.subTest(stage=stage):
                glsl = self.root / ("fixture." + stage)
                spv = self.root / (stage + ".spv")
                msl = self.root / (stage + ".metal")
                glsl.write_text(source, encoding="utf-8")
                subprocess.run([GLSLANG, "-V", "-S", stage, "-o", str(spv),
                                str(glsl)], check=True, capture_output=True,
                               timeout=60)
                result = self.convert(spv, msl)
                self.assertEqual(result.returncode, 0,
                                 result.stdout + result.stderr)
                self.assertTrue(msl.is_file())
                self.assertTrue(msl.read_text(encoding="utf-8").strip())

    def test_malformed_shaders(self):
        # Header-only and invalid instruction streams pass the file-size guard
        # and exercise compiler exception handling in exception-enabled builds.
        header = struct.pack("<5I", 0x07230203, 0x00010000, 0, 1, 0)
        cases = {
            "empty": b"",
            "truncated": header[:12],
            "misaligned": header + b"\x00",
            "header_only": header,
            "invalid_opcode": header + struct.pack("<I", 0x0001FFFF),
        }
        for name, payload in cases.items():
            for logging in (False, True):
                with self.subTest(name=name, logging=logging):
                    spv = self.root / (name + ".spv")
                    msl = self.root / (name + str(logging) + ".metal")
                    spv.write_bytes(payload)
                    result = self.convert(spv, msl, logging)
                    self.assertGreater(result.returncode, 0,
                                       result.stdout + result.stderr)
                    self.assertFalse(msl.exists())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("converter", type=Path)
    args = parser.parse_args()
    TOOL = args.converter.resolve()
    GLSLANG = shutil.which("glslangValidator")
    if not TOOL.is_file():
        parser.error("built converter executable not found")
    if not GLSLANG:
        parser.error("glslangValidator not found on PATH")
    unittest.main(argv=[__file__], verbosity=2)
