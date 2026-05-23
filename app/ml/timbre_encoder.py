"""
Timbre encoder 모델 정의.

본 레포의 체크포인트(`best_model_Exp2_Low_LR.pth`)는 다음 구조를 가진다:

- torchvision ResNet18 backbone
- conv1: in_channels=1 (mel-spectrogram 단일 채널 입력)
- fc: Linear(in_features=512, out_features=NUM_CLASSES)

`TimbreEncoder.forward(x)` 는 분류 logits 을 반환하고,
`TimbreEncoder.embed(x)` 는 fc 직전의 512-D pooled feature 를 반환한다.
"""

from __future__ import annotations

import torch
from torch import nn
from torchvision.models import resnet18


class TimbreEncoder(nn.Module):
    """ResNet18 기반 음색 인코더 + 분류 head."""

    def __init__(self, num_classes: int = 3, embedding_dim: int = 512):
        super().__init__()
        backbone = resnet18(weights=None)

        # mel-spectrogram 단일 채널 입력에 맞춰 conv1 교체
        backbone.conv1 = nn.Conv2d(
            in_channels=1,
            out_channels=64,
            kernel_size=7,
            stride=2,
            padding=3,
            bias=False,
        )
        # in_features 가 다른 backbone 변형을 쓸 수도 있으므로 안전하게 교체
        in_features = backbone.fc.in_features
        if in_features != embedding_dim:
            raise ValueError(
                f"backbone fc in_features={in_features} != embedding_dim={embedding_dim}. "
                "EMBEDDING_DIM 환경변수와 backbone 을 함께 변경하세요."
            )
        backbone.fc = nn.Linear(in_features, num_classes)

        self.backbone = backbone
        self.embedding_dim = embedding_dim
        self.num_classes = num_classes

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """입력 spectrogram 텐서 (B, 1, n_mels, T) -> logits (B, num_classes)."""
        return self.backbone(x)

    @torch.inference_mode()
    def embed(self, x: torch.Tensor) -> torch.Tensor:
        """
        Penultimate feature 추출.

        torchvision ResNet 의 forward 와 동일하지만 마지막 fc 만 건너뛴다.
        반환 shape: (B, embedding_dim)
        """
        b = self.backbone
        h = b.conv1(x)
        h = b.bn1(h)
        h = b.relu(h)
        h = b.maxpool(h)
        h = b.layer1(h)
        h = b.layer2(h)
        h = b.layer3(h)
        h = b.layer4(h)
        h = b.avgpool(h)
        return torch.flatten(h, 1)
