"""Optional MuScriptor adapter; importing this module does not load the model."""
from pathlib import Path


def transcribe_muscriptor(src, out_dir):
    """Write MuScriptor's multi-instrument MIDI and return its result summary."""
    try:
        from muscriptor import TranscriptionModel
        from muscriptor.utils.download import ModelDownloadError
    except ImportError as exc:
        raise ValueError(
            "MuScriptor is optional and is not installed in this Python environment. "
            'Install it with: python -m pip install "muscriptor==0.4.0".'
        ) from exc

    from transcribe import extract_audio

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_path = out_dir / "muscriptor-input.wav"
    try:
        extract_audio(src, audio_path)
        try:
            model = TranscriptionModel.load_model(weights_path="small")
            midi_data, _beat_grid = model.transcribe_and_postprocess(
                audio=audio_path, detect_tempo="best-effort"
            )
        except ModelDownloadError as exc:
            raise ValueError(
                "MuScriptor could not access its model weights. Accept the CC BY-NC 4.0 "
                "model terms at https://huggingface.co/MuScriptor/muscriptor-small, "
                "then authenticate with `uvx hf auth login` "
                "(https://huggingface.co/settings/tokens)."
            ) from exc

        if not isinstance(midi_data, bytes) or not midi_data:
            raise ValueError("MuScriptor returned an empty or invalid MIDI result.")

        (out_dir / "score.mid").write_bytes(midi_data)
    finally:
        audio_path.unlink(missing_ok=True)
    return {"instrument": "multiple instruments", "format": "midi"}
