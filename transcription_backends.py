"""Dispatch transcription requests without changing the existing default."""


BACKENDS = ("legacy", "muscriptor")


def transcribe_with_backend(
    src, out_dir, name="piano", bpm=None, source="piano", backend="legacy"
):
    if backend == "legacy":
        from transcribe import transcribe

        return transcribe(src, out_dir, name, bpm, source)
    if backend == "muscriptor":
        from muscriptor_backend import transcribe_muscriptor

        return transcribe_muscriptor(src, out_dir)
    raise ValueError("Unknown transcription backend.")
