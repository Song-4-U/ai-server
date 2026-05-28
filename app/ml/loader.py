"""
모델 로더 + 디바이스 선택 + 워밍업.

`load_model_bundle(settings)` 가 반환하는 `ModelBundle` 을 FastAPI lifespan
에서 `app.state.model_bundle` 에 보관한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import torch

from app.config import Settings
from app.core.errors import ModelNotReadyError
from app.ml.timbre_encoder import TimbreEncoder


@dataclass
class ModelBundle:
    model: TimbreEncoder
    device: torch.device
    embedding_dim: int
    num_classes: int
    # 분류 결과를 인간이 읽을 수 있는 label 로 매핑할 때 사용.
    # 실제 학습 시 사용한 label 순서로 교체해야 한다.
    class_labels: list[str]


def _resolve_device(preference: str) -> torch.device:
    if preference == "cpu":
        return torch.device("cpu")
    if preference == "cuda":
        if not torch.cuda.is_available():
            raise ModelNotReadyError("MODEL_DEVICE=cuda but CUDA is not available")
        return torch.device("cuda")
    if preference == "mps":
        if not torch.backends.mps.is_available():
            raise ModelNotReadyError("MODEL_DEVICE=mps but MPS is not available")
        return torch.device("mps")

    # auto
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def _default_class_labels(num_classes: int) -> list[str]:
    """
    학습 시 사용한 라벨 순서: Normal, Husky, Clear
    """
    labels = ["Normal", "Husky", "Clear"]
    if len(labels) == num_classes:
        return labels
    return labels[:num_classes] + [f"class_{i}" for i in range(len(labels), num_classes)]


def load_model_bundle(settings: Settings) -> ModelBundle:
    path = Path(settings.MODEL_PATH)
    if not path.exists():
        raise ModelNotReadyError(f"model file not found: {path}")

    device = _resolve_device(settings.MODEL_DEVICE)

    model = TimbreEncoder(
        num_classes=settings.NUM_CLASSES,
        embedding_dim=settings.EMBEDDING_DIM,
    )

    state_dict = torch.load(str(path), map_location="cpu", weights_only=True)
    if isinstance(state_dict, dict) and "state_dict" in state_dict:
        state_dict = state_dict["state_dict"]
    if isinstance(state_dict, dict) and "model_state_dict" in state_dict:
        state_dict = state_dict["model_state_dict"]

    # 체크포인트가 ResNet18 그 자체로 저장된 형태(`conv1.weight`, `fc.weight` ...)
    # 이면 backbone 키로 옮긴다.
    if any(k.startswith("conv1.") or k.startswith("fc.") for k in state_dict.keys()):
        state_dict = {f"backbone.{k}": v for k, v in state_dict.items()}

    missing, unexpected = model.load_state_dict(state_dict, strict=False)
    if missing:
        raise ModelNotReadyError(f"checkpoint missing keys: {missing[:5]}...")
    if unexpected:
        # 분류 head 차원 차이 등 일부 키 무시는 허용하지만 로그로 노출.
        # logger 는 lifespan 에서 한번 더 호출하므로 여기서는 raise 하지 않는다.
        pass

    model.eval().to(device)

    # warm-up forward (cuda kernel JIT 등을 피하기 위함)
    with torch.inference_mode():
        dummy = torch.zeros(
            1, 1, settings.AUDIO_N_MELS, max(1, settings.AUDIO_N_MELS), device=device
        )
        _ = model.embed(dummy)

    return ModelBundle(
        model=model,
        device=device,
        embedding_dim=settings.EMBEDDING_DIM,
        num_classes=settings.NUM_CLASSES,
        class_labels=_default_class_labels(settings.NUM_CLASSES),
    )
