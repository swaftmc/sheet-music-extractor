import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from transcription_backends import transcribe_with_backend


def muscriptor_modules(model_class, download_error):
    package = types.ModuleType("muscriptor")
    package.__path__ = []
    package.TranscriptionModel = model_class
    utils = types.ModuleType("muscriptor.utils")
    utils.__path__ = []
    download = types.ModuleType("muscriptor.utils.download")
    download.ModelDownloadError = download_error
    return {
        "muscriptor": package,
        "muscriptor.utils": utils,
        "muscriptor.utils.download": download,
    }


class TranscriptionBackendTests(unittest.TestCase):
    def test_default_backend_calls_legacy_transcriber(self):
        transcribe_module = types.ModuleType("transcribe")
        transcribe_module.transcribe = lambda *args: {"legacy": args}
        with patch.dict(
            sys.modules, {"transcribe": transcribe_module, "muscriptor": None}
        ):
            result = transcribe_with_backend("in.wav", "out")
        self.assertEqual(result, {"legacy": ("in.wav", "out", "piano", None, "piano")})

    def test_unknown_backend_is_rejected_without_loading_optional_code(self):
        with patch.dict(sys.modules, {"muscriptor": None, "transcribe": None}):
            with self.assertRaisesRegex(ValueError, "Unknown transcription backend"):
                transcribe_with_backend("in.wav", "out", backend="unsupported")

    def test_muscriptor_writes_midi_using_public_model_api(self):
        calls = {}

        def fake_extract_audio(src, dst):
            calls["extract"] = (src, dst)
            Path(dst).write_bytes(b"wav")

        class FakeModel:
            def transcribe_and_postprocess(self, **kwargs):
                calls["transcribe"] = kwargs
                calls["audio_exists_during_transcription"] = Path(
                    kwargs["audio"]
                ).exists()
                return b"MIDI bytes", None

        class FakeDownloadError(Exception):
            pass

        class FakeTranscriptionModel:
            @staticmethod
            def load_model(**kwargs):
                calls["load"] = kwargs
                return FakeModel()

        modules = muscriptor_modules(FakeTranscriptionModel, FakeDownloadError)
        transcribe_module = types.ModuleType("transcribe")
        transcribe_module.extract_audio = fake_extract_audio
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules, modules):
            with patch.dict(sys.modules, {"transcribe": transcribe_module}):
                result = transcribe_with_backend(
                    "in.wav", temp_dir, backend="muscriptor"
                )
                self.assertEqual(Path(temp_dir, "score.mid").read_bytes(), b"MIDI bytes")
                self.assertTrue(calls["audio_exists_during_transcription"])
                self.assertFalse(Path(temp_dir, "muscriptor-input.wav").exists())
        self.assertEqual(calls["load"], {"weights_path": "small"})
        self.assertEqual(calls["extract"][0], "in.wav")
        self.assertEqual(
            calls["transcribe"]["detect_tempo"], "best-effort"
        )
        self.assertTrue(calls["transcribe"]["audio"].name.endswith(".wav"))
        self.assertEqual(result, {"instrument": "multiple instruments", "format": "midi"})

    def test_missing_optional_package_is_user_readable(self):
        with patch.dict(sys.modules, {"muscriptor": None}):
            with self.assertRaisesRegex(ValueError, "muscriptor==0.4.0"):
                transcribe_with_backend("in.wav", "out", backend="muscriptor")

    def test_existing_audio_helper_import_error_is_not_mislabeled(self):
        class FakeDownloadError(Exception):
            pass

        modules = muscriptor_modules(object, FakeDownloadError)
        with patch.dict(sys.modules, {**modules, "transcribe": None}):
            with self.assertRaises(ImportError) as caught:
                transcribe_with_backend("in.wav", "out", backend="muscriptor")
        self.assertNotIsInstance(caught.exception, ValueError)

    def test_gated_model_error_explains_acceptance_and_auth(self):
        class FakeDownloadError(Exception):
            pass

        class FakeTranscriptionModel:
            @staticmethod
            def load_model(**kwargs):
                raise FakeDownloadError("gated")

        modules = muscriptor_modules(FakeTranscriptionModel, FakeDownloadError)
        transcribe_module = types.ModuleType("transcribe")
        transcribe_module.extract_audio = lambda src, dst: Path(dst).write_bytes(b"wav")
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(
            sys.modules, {**modules, "transcribe": transcribe_module}
        ):
            with self.assertRaisesRegex(ValueError, "CC BY-NC 4.0") as caught:
                transcribe_with_backend("in.wav", temp_dir, backend="muscriptor")
            self.assertFalse(Path(temp_dir, "muscriptor-input.wav").exists())
        self.assertIn("uvx hf auth login", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
