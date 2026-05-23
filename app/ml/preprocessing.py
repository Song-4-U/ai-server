"""
오디오 bytes → 모델 입력 텐서 변환 파이프라인.

흐름:
  raw bytes (.webm/.wav/.mp3/...) -> waveform (mono, target SR)
    -> fixed-length crop/pad
    -> log mel-spectrogram
    -> tensor (1, 1, n_mels, T)

⚠ 본 모듈의 하이퍼파라미터(샘플레이트, n_mels 등)는 학습 시와 반드시 일치해야 한다.
   값은 settings (env 변수) 로 관리한다.
"""

from __future__ import annotations

import io
import math

import torch
import torchaudio
import torchaudio.transforms as T

from app.config import Settings
from app.core.errors import AudioDecodeError


def _decode_waveform(audio_bytes: bytes, target_sr: int) -> torch.Tensor:
    """
    바이트 입력을 mono float waveform (shape: [num_samples]) 로 디코딩.

    torchaudio.load 가 backend (soundfile / ffmpeg) 에 의존하므로
    webm 등은 ffmpeg 설치가 필요할 수 있다.
    """
    try:
        waveform, sr = torchaudio.load(io.BytesIO(audio_bytes))
    except Exception as exc:
        raise AudioDecodeError(f"failed to decode audio: {exc}") from exc

    if waveform.numel() == 0:
        raise AudioDecodeError("empty audio")

    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)

    if sr != target_sr:
        waveform = torchaudio.functional.resample(waveform, sr, target_sr)

    return waveform.squeeze(0)


def _fix_length(wave: torch.Tensor, target_len: int) -> torch.Tensor:
    """target_len 보다 짧으면 zero-pad, 길면 가운데 crop."""
    cur = wave.shape[-1]
    if cur == target_len:
        return wave
    if cur < target_len:
        pad = target_len - cur
        return torch.nn.functional.pad(wave, (0, pad))
    start = (cur - target_len) // 2
    return wave[start : start + target_len]


def audio_bytes_to_tensor(audio_bytes: bytes, settings: Settings) -> torch.Tensor:
    """
    bytes -> 모델 입력 텐서 (1, 1, n_mels, T).

    배치 사이즈 1 의 텐서를 반환하므로 그대로 모델에 넣을 수 있다.
    """
    wave = _decode_waveform(audio_bytes, settings.AUDIO_SAMPLE_RATE)

    target_len = int(math.ceil(settings.AUDIO_MAX_DURATION_SEC * settings.AUDIO_SAMPLE_RATE))
    wave = _fix_length(wave, target_len)

    mel = T.MelSpectrogram(
        sample_rate=settings.AUDIO_SAMPLE_RATE,
        n_fft=settings.AUDIO_N_FFT,
        hop_length=settings.AUDIO_HOP_LENGTH,
        n_mels=settings.AUDIO_N_MELS,
    )(wave)
    log_mel = torch.log1p(mel)

    return log_mel.unsqueeze(0).unsqueeze(0)
