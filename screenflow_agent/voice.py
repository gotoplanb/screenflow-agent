"""Speaks narration with a model on this Mac: a stand-in until someone records the real thing."""
import hashlib
import os
import re
import shutil
import subprocess

from . import Problem

DEFAULT = "Samantha"  # every Mac has it


def _command(voice, out):
    if not voice.endswith(".onnx"):
        return ["say", "-v", voice, "-o", out, "--data-format=LEI16@22050"]
    model = os.path.abspath(os.path.expanduser(voice))
    if not os.path.isfile(model):
        raise Problem(f"there's no voice at {model}")
    piper = os.environ.get("SCREENFLOW_AGENT_PIPER") or shutil.which("piper")
    if not piper:
        raise Problem("Piper isn't installed (uv tool install piper-tts), or say where it is in SCREENFLOW_AGENT_PIPER")
    return [os.path.expanduser(piper), "-m", model, "-f", out]


def speak(text, voice, folder):
    """A WAV of the line in folder/voice. The same words in the same voice are only spoken once."""
    text = " ".join(text.split())
    mark = hashlib.sha256(f"{voice}\n{text}".encode()).hexdigest()[:8]
    name = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-")
    path = os.path.join(folder, "voice", f"{name}-{mark}.wav")
    if os.path.isfile(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    part = path[:-4] + ".part.wav"
    try:
        done = subprocess.run(_command(voice, part), input=text, capture_output=True, text=True)
        if done.returncode or not os.path.isfile(part) or os.path.getsize(part) < 1000:
            why = (done.stderr.strip().splitlines() or ["it made no sound"])[-1]
            raise Problem(f"the voice '{voice}' couldn't say that: {why}")
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return path
