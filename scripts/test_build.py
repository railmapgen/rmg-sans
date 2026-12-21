"""Regression checks for RMG Sans derivation, calibration, and TTF/WOFF2 output."""

from io import BytesIO
import json
from pathlib import Path
import sys
import unittest

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as rmg_sans  # noqa: E402


class RmgSansCalibrationTests(unittest.TestCase):
    def test_all_four_faces_pass_geometry_spacing_gpos_and_ofl_checks(self):
        metadata = json.loads(rmg_sans.CONFIG_PATH.read_text(encoding="utf-8"))
        family = metadata["family"]
        calibration = metadata["calibration"]

        self.assertEqual(family, "RMG Sans")
        self.assertEqual(len(metadata["faces"]), 4)
        self.assertEqual(len(rmg_sans.GROTESQUE_ADV_400), 99)
        self.assertEqual(len(rmg_sans.GROTESQUE_ADV_700), 99)

        for face_spec in metadata["faces"]:
            source_bytes = (rmg_sans.SOURCE_FONT_DIR / face_spec["file"]).read_bytes()
            original = TTFont(BytesIO(source_bytes), recalcTimestamp=False)
            original_cmap = set(original.getBestCmap() or {})
            original_uvs = rmg_sans.variation_sequences(original)
            original.close()

            ttf_bytes, woff2_bytes = rmg_sans.encode_face(
                source_bytes, family, calibration, face_spec
            )
            rmg_sans.verify_font_bytes(
                ttf_bytes,
                "ttf",
                original_cmap,
                original_uvs,
                family,
                calibration,
                face_spec,
            )
            rmg_sans.verify_font_bytes(
                woff2_bytes,
                "woff2",
                original_cmap,
                original_uvs,
                family,
                calibration,
                face_spec,
            )

            for fmt, font_bytes in (("ttf", ttf_bytes), ("woff2", woff2_bytes)):
                font = TTFont(BytesIO(font_bytes), recalcTimestamp=False)
                self.assertEqual(font["OS/2"].achVendID, "RMG ", f"{face_spec['outputStem']} {fmt}")
                name_table = font["name"]
                self.assertFalse(
                    any(record.platformID == 1 for record in name_table.names),
                    f"{face_spec['outputStem']} {fmt} should not have platformID=1 records",
                )
                self.assertFalse(
                    any(record.nameID == 12 for record in name_table.names),
                    f"{face_spec['outputStem']} {fmt} should not have nameID=12 records",
                )
                for nid, expected_val in (
                    (7, rmg_sans.RMG_SANS_TRADEMARK),
                    (8, rmg_sans.RMG_SANS_MANUFACTURER),
                    (9, rmg_sans.RMG_SANS_DESIGNER),
                    (10, rmg_sans.RMG_SANS_DESCRIPTION),
                    (11, rmg_sans.RMG_SANS_URL),
                    (13, rmg_sans.RMG_SANS_LICENSE),
                    (14, rmg_sans.RMG_SANS_LICENSE_URL),
                ):
                    record = name_table.getName(nid, 3, 1, 0x409)
                    self.assertIsNotNone(record, f"{face_spec['outputStem']} {fmt} missing nameID={nid}")
                    self.assertEqual(record.toUnicode(), expected_val)
                font.close()


if __name__ == "__main__":
    unittest.main()
