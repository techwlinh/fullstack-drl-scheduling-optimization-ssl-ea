import torch
import torch.nn as nn


class Normalizer(nn.Module):

    def __init__(self, input_dim: int):
        super(Normalizer, self).__init__()
        self.mean = nn.Parameter(torch.zeros((input_dim,), dtype=torch.float))
        self.std = nn.Parameter(torch.zeros((input_dim,), dtype=torch.float))

    def forward(self, x) -> torch.Tensor:
        return (x - self.mean) / (self.std + 1e-3)
