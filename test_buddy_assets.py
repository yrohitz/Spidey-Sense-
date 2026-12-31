"""Tests for the public mascot and local-only animation import."""
from pathlib import Path
import json
import shutil
import tempfile
import unittest
from buddy_assets import BUILTIN, validate_loop, import_local_loop, saved_loop

class BuddyAssetsTests(unittest.TestCase):
    def sample(self,folder):
        folder.mkdir()
        shutil.copyfile(BUILTIN/'frame-001.png',folder/'frame-001.png')
        (folder/'anchors.json').write_text('[120]',encoding='utf8')
        (folder/'head-anchors.json').write_text('[[120,105]]',encoding='utf8')
    def test_original_loop_is_valid(self):
        paths,anchors,heads=validate_loop(BUILTIN)
        self.assertEqual(len(paths),121)
        self.assertEqual(len(anchors),121)
        self.assertEqual(len(heads),121)
    def test_import_only_copies_required_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source';storage=root/'storage'
            self.sample(source)
            (source/'private-notes.txt').write_text('fixture',encoding='utf8')
            name=import_local_loop(source,storage)
            copied=saved_loop(storage,name)
            self.assertIsNotNone(copied)
            self.assertEqual({p.name for p in copied.iterdir()},{'frame-001.png','anchors.json','head-anchors.json'})
            self.assertEqual((copied/'frame-001.png').read_bytes(),(source/'frame-001.png').read_bytes())
            self.assertEqual(len(validate_loop(copied)[0]),1)
            self.assertIsNone(saved_loop(storage,'../source'))
    def test_bad_anchors_and_dimensions_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'source';self.sample(folder)
            (folder/'head-anchors.json').write_text('[[900,0]]',encoding='utf8')
            with self.assertRaises(ValueError):validate_loop(folder)
            (folder/'head-anchors.json').write_text('[[120,105]]',encoding='utf8')
            data=bytearray((folder/'frame-001.png').read_bytes());data[16:20]=b'\0\0\0\x01'
            (folder/'frame-001.png').write_bytes(data)
            with self.assertRaises(ValueError):validate_loop(folder)
    def test_missing_or_nonconsecutive_frames_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'source';self.sample(folder)
            (folder/'frame-001.png').rename(folder/'frame-002.png')
            with self.assertRaises(ValueError):validate_loop(folder)

if __name__=='__main__':unittest.main()
